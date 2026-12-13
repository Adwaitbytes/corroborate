"""Baseline arms implementing `bench.types.Retriever`.

Retrievers search with `question.question` only. `review_id` is read solely to pick the
cross-fit configuration of the question's fold; only the oracle reads `relevant_study_ids`.
No retriever reads `answer`.
"""

import time
from collections.abc import Callable, Mapping
from itertools import zip_longest

from bench.corpus import Corpus
from bench.dataset import Question, fold_of
from bench.packing import pack_greedy
from bench.ranking import (
    HybridConfig,
    PairScorer,
    RerankConfig,
    Scorer,
    hybrid_ranking,
    rerank_ranking,
    top_indices,
)
from bench.types import Chunk, Evidence, Retrieval


def _timed(build: Callable[[], tuple[Evidence, ...]]) -> Retrieval:
    started = time.perf_counter()
    evidence = build()
    return Retrieval(evidence=evidence, latency_ms=(time.perf_counter() - started) * 1000.0)


def _pack_indices(
    corpus: Corpus, ranked: list[tuple[int, float]], budget_tokens: int
) -> tuple[Evidence, ...]:
    return pack_greedy(((corpus.chunks[i], score) for i, score in ranked), budget_tokens)


class ClosedBookRetriever:
    name = "closed_book"

    def retrieve(self, question: Question, budget_tokens: int) -> Retrieval:
        return _timed(lambda: ())


class _SingleScorerRetriever:
    def __init__(self, corpus: Corpus, scorer: Scorer) -> None:
        self._corpus = corpus
        self._scorer = scorer

    def retrieve(self, question: Question, budget_tokens: int) -> Retrieval:
        def build() -> tuple[Evidence, ...]:
            scores = self._scorer.scores(question.question)
            ranked = [(i, float(scores[i])) for i in top_indices(scores, len(scores))]
            return _pack_indices(self._corpus, ranked, budget_tokens)

        return _timed(build)


class BM25Retriever(_SingleScorerRetriever):
    name = "bm25"


class DenseRetriever(_SingleScorerRetriever):
    name = "dense"


class HybridRetriever:
    name = "hybrid"

    def __init__(
        self, corpus: Corpus, bm25: Scorer, dense: Scorer, configs: Mapping[int, HybridConfig]
    ) -> None:
        self._corpus = corpus
        self._bm25 = bm25
        self._dense = dense
        self._configs = configs

    def retrieve(self, question: Question, budget_tokens: int) -> Retrieval:
        config = self._configs[fold_of(question.review_id)]

        def build() -> tuple[Evidence, ...]:
            query = question.question
            ranked = hybrid_ranking(self._bm25.scores(query), self._dense.scores(query), config)
            return _pack_indices(self._corpus, ranked, budget_tokens)

        return _timed(build)


class RerankRetriever:
    name = "hybrid_rerank"

    def __init__(
        self,
        corpus: Corpus,
        bm25: Scorer,
        dense: Scorer,
        reranker: PairScorer,
        configs: Mapping[int, RerankConfig],
    ) -> None:
        self._corpus = corpus
        self._bm25 = bm25
        self._dense = dense
        self._reranker = reranker
        self._configs = configs

    def retrieve(self, question: Question, budget_tokens: int) -> Retrieval:
        config = self._configs[fold_of(question.review_id)]

        def build() -> tuple[Evidence, ...]:
            query = question.question
            fused = hybrid_ranking(
                self._bm25.scores(query), self._dense.scores(query), config.hybrid
            )
            candidates = [i for i, _ in fused[: config.rerank_depth]]
            ranked = rerank_ranking(query, candidates, self._corpus.chunks, self._reranker)
            return _pack_indices(self._corpus, ranked, budget_tokens)

        return _timed(build)


class OracleRetriever:
    """The paper's setting: the question's own relevant studies, as the ceiling arm."""

    name = "oracle"

    def __init__(self, corpus: Corpus) -> None:
        self._corpus = corpus

    def retrieve(self, question: Question, budget_tokens: int) -> Retrieval:
        def build() -> tuple[Evidence, ...]:
            # Round-robin over studies so a long first study cannot crowd out the others.
            per_study = [self._corpus.chunks_of(sid) for sid in question.relevant_study_ids]
            interleaved: list[Chunk] = [
                chunk for layer in zip_longest(*per_study) for chunk in layer if chunk is not None
            ]
            return pack_greedy(((chunk, 1.0) for chunk in interleaved), budget_tokens)

        return _timed(build)
