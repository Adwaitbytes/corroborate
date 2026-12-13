"""Text embeddings with a persistent per-text cache, so graph builds and query-time matching agree and replay fast."""

import hashlib
import sqlite3
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

EMBED_MODEL = "Qwen/Qwen3-Embedding-0.6B"
Matrix = NDArray[np.float32]


class Embedder(Protocol):
    def encode(self, texts: list[str]) -> Matrix:
        """Rows are L2-normalised so a dot product is cosine similarity."""
        ...


class QwenEmbedder:
    def __init__(self, model_name: str = EMBED_MODEL) -> None:
        # Imported lazily: torch start-up costs seconds and tests use fakes.
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name)

    def encode(self, texts: list[str]) -> Matrix:
        vectors = self._model.encode(
            texts, batch_size=64, normalize_embeddings=True, convert_to_numpy=True
        )
        return np.asarray(vectors, dtype=np.float32)


class CachedEmbedder:
    """Content-addressed cache keyed by (model, text); only misses reach the wrapped model."""

    def __init__(
        self,
        path: Path,
        make_inner: Callable[[str], Embedder] = QwenEmbedder,
        *,
        model: str = EMBED_MODEL,
    ) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS vectors (key TEXT PRIMARY KEY, vector BLOB)"
        )
        self._db.commit()
        self._model_name = model
        self._make_inner = make_inner
        self._inner: Embedder | None = None
        self._lock = threading.Lock()

    def _key(self, text: str) -> str:
        return hashlib.sha256(f"{self._model_name}\0{text}".encode()).hexdigest()

    def encode(self, texts: list[str]) -> Matrix:
        if not texts:
            return np.zeros((0, 0), dtype=np.float32)
        with self._lock:
            keys = [self._key(t) for t in texts]
            found: dict[str, Matrix] = {}
            for start in range(0, len(keys), 500):
                batch = keys[start : start + 500]
                marks = ",".join("?" * len(batch))
                for key, blob in self._db.execute(
                    f"SELECT key, vector FROM vectors WHERE key IN ({marks})", batch
                ):
                    found[key] = np.frombuffer(blob, dtype=np.float32)
            missing = sorted(
                {t for t, k in zip(texts, keys, strict=True) if k not in found}
            )
            if missing:
                if self._inner is None:
                    self._inner = self._make_inner(self._model_name)
                vectors = self._inner.encode(missing)
                rows = [
                    (self._key(t), v.astype(np.float32).tobytes())
                    for t, v in zip(missing, vectors, strict=True)
                ]
                self._db.executemany(
                    "INSERT OR REPLACE INTO vectors VALUES (?, ?)", rows
                )
                self._db.commit()
                for text, vector in zip(missing, vectors, strict=True):
                    found[self._key(text)] = vector.astype(np.float32)
            return np.stack([found[k] for k in keys])
