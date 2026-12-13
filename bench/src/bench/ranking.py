"""Scoring primitives behind the baseline retrievers: BM25, dense, RRF fusion and reranking."""

import hashlib
import json
import sqlite3
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

# bm25s ships without type stubs; its untyped calls are confined to BM25Index below.
import bm25s  # pyright: ignore[reportMissingTypeStubs]
import numpy as np
from numpy.typing import NDArray

from bench.types import Chunk

FloatArray = NDArray[np.float64]

# Frozen in docs/PLAN.md.
BM25_K1 = 1.2
BM25_B = 0.75
RRF_K = 60


class TextEncoder(Protocol):
    name: str

    def encode_queries(self, texts: Sequence[str]) -> NDArray[np.floating]: ...

    def encode_documents(self, texts: Sequence[str]) -> NDArray[np.floating]: ...


class PairScorer(Protocol):
    name: str

    def score(self, query: str, documents: Sequence[str]) -> list[float]: ...


class Scorer(Protocol):
    def scores(self, query: str) -> FloatArray: ...


def top_indices(scores: FloatArray, depth: int) -> list[int]:
    """Highest scores first; ties keep corpus order so rankings are deterministic."""
    order = np.lexsort((np.arange(len(scores)), -scores))
    return [int(i) for i in order[:depth]]


def _tokenize(texts: list[str]) -> list[list[str]]:
    tokens: list[list[str]] = bm25s.tokenize(  # pyright: ignore[reportAssignmentType, reportUnknownMemberType]
        texts, stopwords="en", return_ids=False, show_progress=False
    )
    return tokens


class BM25Index:
    def __init__(self, texts: Sequence[str]) -> None:
        self._size = len(texts)
        self._model = bm25s.BM25(k1=BM25_K1, b=BM25_B)
        self._model.index(_tokenize(list(texts)), show_progress=False)  # pyright: ignore[reportUnknownMemberType]

    def scores(self, query: str) -> FloatArray:
        tokens = _tokenize([query])[0]
        if not tokens:
            return np.zeros(self._size)
        raw: NDArray[np.floating] = self._model.get_scores(tokens)  # pyright: ignore[reportUnknownMemberType]
        return np.asarray(raw, dtype=np.float64)


class DenseIndex:
    """Scores against precomputed query vectors; the encoder is loaded only for unseen queries
    (free-text claims), which keeps the embedder out of memory during benchmark runs."""

    def __init__(
        self,
        doc_embeddings: NDArray[np.floating],
        query_vectors: Mapping[str, NDArray[np.floating]],
        load_encoder: Callable[[], TextEncoder],
    ) -> None:
        self._docs = np.asarray(doc_embeddings, dtype=np.float64)
        self._queries = {q: np.asarray(v, dtype=np.float64) for q, v in query_vectors.items()}
        self._load_encoder = load_encoder
        self._encoder: TextEncoder | None = None

    def scores(self, query: str) -> FloatArray:
        vector = self._queries.get(query)
        if vector is None:
            if self._encoder is None:
                self._encoder = self._load_encoder()
            vector = np.asarray(self._encoder.encode_queries([query])[0], dtype=np.float64)
            self._queries[query] = vector
        return self._docs @ vector


def load_or_build_doc_embeddings(
    chunks: Sequence[Chunk], encoder: TextEncoder, cache_dir: Path
) -> NDArray[np.floating]:
    """Embeddings are keyed by encoder name and exact chunk contents, so stale caches never load."""
    digest = hashlib.sha256(encoder.name.encode())
    for chunk in chunks:
        digest.update(json.dumps([chunk.chunk_id, chunk.text]).encode())
    path = cache_dir / f"doc_embeddings_{digest.hexdigest()[:16]}.npy"
    if path.exists():
        return np.load(path)
    embeddings = encoder.encode_documents([c.text for c in chunks])
    cache_dir.mkdir(parents=True, exist_ok=True)
    np.save(path, embeddings)
    return embeddings


def load_or_build_query_embeddings(
    queries: Sequence[str], encoder: TextEncoder, cache_dir: Path
) -> dict[str, NDArray[np.floating]]:
    digest = hashlib.sha256(encoder.name.encode())
    for query in queries:
        digest.update(json.dumps(query).encode())
    path = cache_dir / f"query_embeddings_{digest.hexdigest()[:16]}.npy"
    if path.exists():
        embeddings = np.load(path)
    else:
        embeddings = encoder.encode_queries(list(queries))
        cache_dir.mkdir(parents=True, exist_ok=True)
        np.save(path, embeddings)
    return {q: embeddings[i] for i, q in enumerate(queries)}


def rrf_fuse(
    rankings: Sequence[tuple[Sequence[int], float]], *, k: int = RRF_K
) -> list[tuple[int, float]]:
    fused: dict[int, float] = {}
    for ranking, weight in rankings:
        for rank, index in enumerate(ranking, start=1):
            fused[index] = fused.get(index, 0.0) + weight / (k + rank)
    return sorted(fused.items(), key=lambda item: (-item[1], item[0]))


@dataclass(frozen=True)
class HybridConfig:
    dense_weight: float
    depth: int


@dataclass(frozen=True)
class RerankConfig:
    hybrid: HybridConfig
    rerank_depth: int


def hybrid_ranking(
    bm25: FloatArray, dense: FloatArray, config: HybridConfig
) -> list[tuple[int, float]]:
    rankings: list[tuple[Sequence[int], float]] = []
    if config.dense_weight < 1.0:
        rankings.append((top_indices(bm25, config.depth), 1.0 - config.dense_weight))
    if config.dense_weight > 0.0:
        rankings.append((top_indices(dense, config.depth), config.dense_weight))
    return rrf_fuse(rankings)


def rerank_ranking(
    query: str,
    candidates: Sequence[int],
    chunks: Sequence[Chunk],
    scorer: PairScorer,
) -> list[tuple[int, float]]:
    scores = scorer.score(query, [chunks[i].text for i in candidates])
    paired = list(zip(candidates, scores, strict=True))
    return sorted(paired, key=lambda item: (-item[1], item[0]))


class CachedPairScorer:
    """Cross-encoder scores are deterministic, so they are cached per (model, query, passage)."""

    def __init__(self, inner: PairScorer, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.name = inner.name
        self._inner = inner
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute("CREATE TABLE IF NOT EXISTS scores (key TEXT PRIMARY KEY, score REAL)")
        self._db.commit()

    def _key(self, query: str, document: str) -> str:
        return hashlib.sha256(json.dumps([self.name, query, document]).encode()).hexdigest()

    def score(self, query: str, documents: Sequence[str]) -> list[float]:
        keys = [self._key(query, d) for d in documents]
        known: dict[str, float] = {}
        for key in set(keys):
            row: tuple[float] | None = self._db.execute(
                "SELECT score FROM scores WHERE key = ?", (key,)
            ).fetchone()
            if row is not None:
                known[key] = row[0]
        missing = [i for i, key in enumerate(keys) if key not in known]
        if missing:
            fresh = self._inner.score(query, [documents[i] for i in missing])
            for i, value in zip(missing, fresh, strict=True):
                known[keys[i]] = value
            self._db.executemany(
                "INSERT OR REPLACE INTO scores VALUES (?, ?)",
                [(keys[i], known[keys[i]]) for i in missing],
            )
            self._db.commit()
        return [known[key] for key in keys]
