"""Lazily built shared pieces (dataset, corpus, indexes, models) for the CLIs."""

from functools import cached_property
from pathlib import Path

from bench.config import CACHE_DIR, DATA_PATH
from bench.corpus import Corpus, build_corpus
from bench.dataset import MedEvidence, load_medevidence
from bench.ranking import (
    BM25Index,
    CachedPairScorer,
    DenseIndex,
    PairScorer,
    load_or_build_doc_embeddings,
    load_or_build_query_embeddings,
)


class Workbench:
    def __init__(self, data_path: Path = DATA_PATH, cache_dir: Path = CACHE_DIR) -> None:
        self._data_path = data_path
        self._cache_dir = cache_dir

    @cached_property
    def benchmark(self) -> MedEvidence:
        return load_medevidence(self._data_path)

    @cached_property
    def corpus(self) -> Corpus:
        return build_corpus(self.benchmark.studies)

    @cached_property
    def bm25(self) -> BM25Index:
        return BM25Index([c.text for c in self.corpus.chunks])

    @cached_property
    def dense(self) -> DenseIndex:
        # Imported here so arms that need no neural model never load torch.
        from bench.models import SentenceTransformerEncoder

        encoder = SentenceTransformerEncoder()
        documents = load_or_build_doc_embeddings(self.corpus.chunks, encoder, self._cache_dir)
        queries = load_or_build_query_embeddings(
            [q.question for q in self.benchmark.questions], encoder, self._cache_dir
        )
        # Both caches are on disk now; the model reloads only for queries outside the benchmark.
        encoder.release()
        return DenseIndex(documents, queries, SentenceTransformerEncoder)

    @cached_property
    def reranker(self) -> PairScorer:
        """Uncached, so scored runs measure real reranking latency."""
        from bench.models import CrossEncoderScorer

        scorer = CrossEncoderScorer()
        scorer.warm_up()
        return scorer

    @cached_property
    def cached_reranker(self) -> CachedPairScorer:
        """For tuning, which scores each (question, passage) pair under many configurations."""
        return CachedPairScorer(self.reranker, self._cache_dir / "rerank_scores.sqlite")
