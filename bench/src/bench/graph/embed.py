"""Text embeddings with a persistent per-text cache, so graph builds and query-time matching agree and replay fast."""

import hashlib
import os
import sqlite3
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

EMBED_MODEL = "Qwen/Qwen3-Embedding-0.6B"
# Set before torch loads: the benchmark shares a laptop with HydraDB, so cap BLAS threads and tokenizer forks.
os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
# Small batches keep peak memory low on a laptop that also runs HydraDB in Docker.
# Qwen3-Embedding takes an instruction on queries only; shared so graph and HippoRAG reuse cached vectors.
QUERY_INSTRUCTION = (
    "Instruct: Given a clinical question, retrieve passages and facts that answer it\nQuery:"
)
EMBED_BATCH = 32
# Misses are encoded and committed in slices, so an interrupted run keeps what it already paid for.
PERSIST_EVERY = 256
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
        vectors = self._model.encode(  # pyright: ignore[reportUnknownMemberType]
            texts,
            batch_size=EMBED_BATCH,
            normalize_embeddings=True,
            convert_to_numpy=True,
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
        self._db.execute("CREATE TABLE IF NOT EXISTS vectors (key TEXT PRIMARY KEY, vector BLOB)")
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
            missing = sorted({t for t, k in zip(texts, keys, strict=True) if k not in found})
            for start in range(0, len(missing), PERSIST_EVERY):
                if self._inner is None:
                    self._inner = self._make_inner(self._model_name)
                part = missing[start : start + PERSIST_EVERY]
                vectors = self._inner.encode(part)
                rows = [
                    (self._key(t), v.astype(np.float32).tobytes())
                    for t, v in zip(part, vectors, strict=True)
                ]
                self._db.executemany("INSERT OR REPLACE INTO vectors VALUES (?, ?)", rows)
                self._db.commit()
                for text, vector in zip(part, vectors, strict=True):
                    found[self._key(text)] = vector.astype(np.float32)
            return np.stack([found[k] for k in keys])

    def release(self) -> None:
        """Drop the model (cached vectors stay usable) so its memory returns to the OS between pipeline steps."""
        if self._inner is None:
            return
        self._inner = None
        import gc

        import torch

        gc.collect()
        if torch.backends.mps.is_available():
            torch.mps.empty_cache()
