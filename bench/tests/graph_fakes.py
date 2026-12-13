"""Test doubles shared by the graph tests."""

import hashlib

import numpy as np

from bench.graph.embed import Matrix
from bench.graph.retriever import tokens


class BagOfWords:
    """Deterministic stand-in for the embedding model: hashed 5-letter word stems, L2-normalised."""

    def __init__(self, _model: str = "") -> None:
        pass

    def encode(self, texts: list[str]) -> Matrix:
        out = np.zeros((len(texts), 64), dtype=np.float32)
        for row, text in enumerate(texts):
            for word in tokens(text) or frozenset({text}):
                out[row, int(hashlib.md5(word[:5].encode()).hexdigest(), 16) % 64] += (
                    1.0
                )
        norms = np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
        return (out / norms).astype(np.float32)
