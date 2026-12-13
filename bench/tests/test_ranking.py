from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pytest

from bench.ranking import (
    BM25Index,
    CachedPairScorer,
    DenseIndex,
    HybridConfig,
    hybrid_ranking,
    load_or_build_doc_embeddings,
    load_or_build_query_embeddings,
    rrf_fuse,
    top_indices,
)
from tests.helpers import make_chunk


class FakeEncoder:
    name = "fake-encoder"

    def __init__(self) -> None:
        self.document_calls = 0
        self.query_calls = 0

    def encode_queries(self, texts: Sequence[str]) -> np.ndarray:
        self.query_calls += 1
        return np.asarray([[1.0, 0.0] if "pain" in t else [0.0, 1.0] for t in texts])

    def encode_documents(self, texts: Sequence[str]) -> np.ndarray:
        self.document_calls += 1
        return np.asarray([[1.0, 0.0] if "pain" in t else [0.0, 1.0] for t in texts])


class CountingScorer:
    name = "fake-reranker"

    def __init__(self) -> None:
        self.pairs = 0

    def score(self, query: str, documents: Sequence[str]) -> list[float]:
        self.pairs += len(documents)
        return [float(len(d)) for d in documents]


def test_top_indices_breaks_ties_by_corpus_order() -> None:
    assert top_indices(np.asarray([0.5, 0.9, 0.5, 0.1]), 3) == [1, 0, 2]


def test_bm25_prefers_documents_sharing_query_terms() -> None:
    index = BM25Index(["aspirin reduces pain", "statins lower cholesterol", "unrelated words here"])
    scores = index.scores("does aspirin help pain")
    assert int(np.argmax(scores)) == 0
    assert scores[2] == 0.0


def test_bm25_query_with_no_known_terms_scores_zero() -> None:
    index = BM25Index(["aspirin reduces pain", "statins lower cholesterol"])
    assert index.scores("the of and").tolist() == [0.0, 0.0]


def test_dense_index_scores_by_inner_product() -> None:
    docs = np.asarray([[0.0, 1.0], [1.0, 0.0]])
    index = DenseIndex(docs, {}, FakeEncoder)
    assert index.scores("pain question").tolist() == [0.0, 1.0]


def test_dense_index_uses_precomputed_queries_without_loading_the_encoder() -> None:
    loads: list[int] = []

    def load() -> FakeEncoder:
        loads.append(1)
        return FakeEncoder()

    docs = np.asarray([[0.0, 1.0], [1.0, 0.0]])
    index = DenseIndex(docs, {"known": np.asarray([0.0, 1.0])}, load)
    assert index.scores("known").tolist() == [1.0, 0.0]
    assert loads == []
    index.scores("pain claim")
    index.scores("another pain claim")
    assert loads == [1]


def test_query_embeddings_are_cached_on_disk(tmp_path: Path) -> None:
    encoder = FakeEncoder()
    first = load_or_build_query_embeddings(["pain q", "other q"], encoder, tmp_path)
    replay = FakeEncoder()
    second = load_or_build_query_embeddings(["pain q", "other q"], replay, tmp_path)
    assert replay.query_calls == 0
    assert set(first) == {"pain q", "other q"}
    assert all(np.array_equal(first[k], second[k]) for k in first)


def test_doc_embeddings_are_cached_on_disk(tmp_path: Path) -> None:
    chunks = [make_chunk("a:0", "a", 2, text="pain text"), make_chunk("b:0", "b", 2, text="other")]
    encoder = FakeEncoder()
    first = load_or_build_doc_embeddings(chunks, encoder, tmp_path)
    second = load_or_build_doc_embeddings(chunks, encoder, tmp_path)
    assert encoder.document_calls == 1
    assert np.array_equal(first, second)


def test_rrf_fuses_weighted_reciprocal_ranks() -> None:
    fused = rrf_fuse([([0, 1], 1.0), ([1, 2], 1.0)], k=60)
    assert [i for i, _ in fused] == [1, 0, 2]
    assert fused[0][1] == pytest.approx(1 / 62 + 1 / 61)


def test_hybrid_dense_weight_one_follows_dense_order() -> None:
    bm25 = np.asarray([3.0, 2.0, 1.0])
    dense = np.asarray([0.1, 0.2, 0.3])
    ranked = hybrid_ranking(bm25, dense, HybridConfig(dense_weight=1.0, depth=3))
    assert [i for i, _ in ranked] == [2, 1, 0]


def test_hybrid_depth_limits_candidates() -> None:
    bm25 = np.asarray([3.0, 2.0, 1.0, 0.0])
    dense = np.asarray([3.0, 2.0, 1.0, 0.0])
    ranked = hybrid_ranking(bm25, dense, HybridConfig(dense_weight=0.5, depth=2))
    assert [i for i, _ in ranked] == [0, 1]


def test_cached_pair_scorer_only_scores_new_pairs(tmp_path: Path) -> None:
    inner = CountingScorer()
    scorer = CachedPairScorer(inner, tmp_path / "rerank.sqlite")
    assert scorer.score("q", ["a", "bb"]) == [1.0, 2.0]
    assert scorer.score("q", ["bb", "ccc"]) == [2.0, 3.0]
    assert inner.pairs == 3
