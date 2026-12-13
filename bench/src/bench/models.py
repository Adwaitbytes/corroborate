"""Local neural models (embedder, cross-encoder) behind the TextEncoder and PairScorer protocols.

sentence-transformers leaves some overload parameters untyped, so its three encode/predict calls
carry a scoped reportUnknownMemberType ignore; their results are pinned to NumPy types here.
"""

from collections.abc import Sequence

import numpy as np
import torch
from numpy.typing import NDArray
from sentence_transformers import CrossEncoder, SentenceTransformer

EMBEDDER_MODEL = "Qwen/Qwen3-Embedding-0.6B"
RERANKER_MODEL = "BAAI/bge-reranker-v2-m3"


def best_device() -> str:
    if torch.backends.mps.is_available():
        return "mps"
    return "cuda" if torch.cuda.is_available() else "cpu"


class SentenceTransformerEncoder:
    def __init__(self, model_name: str = EMBEDDER_MODEL, *, batch_size: int = 8) -> None:
        self.name = model_name
        self._model = SentenceTransformer(model_name, device=best_device())
        self._batch_size = batch_size

    def encode_queries(self, texts: Sequence[str]) -> NDArray[np.floating]:
        # Qwen3-Embedding expects its instruction prompt on queries only.
        return self._model.encode_query(  # pyright: ignore[reportUnknownMemberType]
            list(texts),
            batch_size=self._batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
        )

    def encode_documents(self, texts: Sequence[str]) -> NDArray[np.floating]:
        return self._model.encode_document(  # pyright: ignore[reportUnknownMemberType]
            list(texts),
            batch_size=self._batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=True,
        )


class CrossEncoderScorer:
    def __init__(self, model_name: str = RERANKER_MODEL, *, batch_size: int = 16) -> None:
        self.name = model_name
        self._model = CrossEncoder(model_name, device=best_device(), max_length=1024)
        self._batch_size = batch_size

    def score(self, query: str, documents: Sequence[str]) -> list[float]:
        if not documents:
            return []
        scores = self._model.predict(  # pyright: ignore[reportUnknownMemberType]
            [(query, d) for d in documents], batch_size=self._batch_size, convert_to_numpy=True
        )
        return [float(s) for s in np.asarray(scores, dtype=np.float64)]
