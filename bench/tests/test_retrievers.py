from collections.abc import Sequence

import numpy as np

from bench.corpus import build_corpus
from bench.dataset import fold_of
from bench.ranking import FloatArray, HybridConfig, RerankConfig
from bench.retrievers import (
    BM25Retriever,
    ClosedBookRetriever,
    DenseRetriever,
    HybridRetriever,
    OracleRetriever,
    RerankRetriever,
)
from bench.types import Retriever
from tests.helpers import make_question, make_study

STUDIES = {
    "s1": make_study("s1", "aspirin pain " * 300),  # 600 words -> chunks s1:0 (400), s1:1 (250)
    "s2": make_study("s2", "statin cholesterol " * 50),
    "s3": make_study("s3", "aspirin bleeding " * 50),
}
CORPUS = build_corpus(STUDIES)
IDS = [c.chunk_id for c in CORPUS.chunks]  # ["s1:0", "s1:1", "s2:0", "s3:0"]


class FixedScorer:
    def __init__(self, values: Sequence[float]) -> None:
        self.values = np.asarray(values, dtype=np.float64)
        self.queries: list[str] = []

    def scores(self, query: str) -> FloatArray:
        self.queries.append(query)
        return self.values


class LengthReverseScorer:
    name = "reverse"

    def score(self, query: str, documents: Sequence[str]) -> list[float]:
        return [-float(len(d)) for d in documents]


def all_folds(config: HybridConfig) -> dict[int, HybridConfig]:
    return dict.fromkeys(range(5), config)


def chunk_ids(retriever: Retriever, budget: int = 6000) -> list[str]:
    return [e.chunk.chunk_id for e in retriever.retrieve(make_question(), budget).evidence]


def test_closed_book_returns_no_evidence() -> None:
    result = ClosedBookRetriever().retrieve(make_question(), 6000)
    assert result.evidence == () and result.latency_ms >= 0.0


def test_bm25_ranks_by_score_and_respects_budget() -> None:
    retriever = BM25Retriever(CORPUS, FixedScorer([0.1, 0.2, 0.9, 0.5]))
    assert chunk_ids(retriever, budget=500) == ["s2:0", "s3:0", "s1:1"]


def test_dense_ranks_by_score() -> None:
    assert chunk_ids(DenseRetriever(CORPUS, FixedScorer([0.4, 0.3, 0.2, 0.1]))) == IDS


def test_hybrid_uses_the_config_of_the_question_fold() -> None:
    bm25 = FixedScorer([0.0, 0.0, 1.0, 0.0])
    dense = FixedScorer([1.0, 0.0, 0.0, 0.0])
    fold = fold_of("r1")
    configs = all_folds(HybridConfig(dense_weight=0.5, depth=1))
    configs[fold] = HybridConfig(dense_weight=1.0, depth=1)
    assert chunk_ids(HybridRetriever(CORPUS, bm25, dense, configs)) == ["s1:0"]


def test_rerank_reorders_hybrid_candidates_within_depth() -> None:
    bm25 = FixedScorer([4.0, 3.0, 2.0, 1.0])
    dense = FixedScorer([4.0, 3.0, 2.0, 1.0])
    config = RerankConfig(HybridConfig(dense_weight=0.5, depth=4), rerank_depth=2)
    retriever = RerankRetriever(
        CORPUS, bm25, dense, LengthReverseScorer(), dict.fromkeys(range(5), config)
    )
    # Top-2 hybrid candidates are s1:0 (400 words) and s1:1 (250 words); shorter wins.
    assert chunk_ids(retriever)[:2] == ["s1:1", "s1:0"]
    assert len(chunk_ids(retriever)) == 2


def test_retrievers_only_see_the_question_text() -> None:
    bm25 = FixedScorer([1.0, 0.0, 0.0, 0.0])
    BM25Retriever(CORPUS, bm25).retrieve(make_question(text="only this"), 6000)
    assert bm25.queries == ["only this"]


def test_oracle_round_robins_relevant_studies_within_budget() -> None:
    question = make_question(relevant=("s1", "s3"))
    result = OracleRetriever(CORPUS).retrieve(question, 600)
    assert [e.chunk.chunk_id for e in result.evidence] == ["s1:0", "s3:0"]


def test_retriever_names_are_arm_names() -> None:
    scorer = FixedScorer([0.0] * 4)
    names = {
        ClosedBookRetriever().name,
        BM25Retriever(CORPUS, scorer).name,
        DenseRetriever(CORPUS, scorer).name,
        HybridRetriever(CORPUS, scorer, scorer, all_folds(HybridConfig(0.5, 2))).name,
        OracleRetriever(CORPUS).name,
    }
    assert names == {"closed_book", "bm25", "dense", "hybrid", "oracle"}
