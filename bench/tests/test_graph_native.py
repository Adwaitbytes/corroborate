import pytest
from selfgraph import SQLiteStore, SyncSelfGraph

from bench.corpus import build_corpus
from bench.graph.native import (
    ARM,
    HydraNativeRetriever,
    chunk_id_of,
    ingest_chunks,
    source_id_of,
)
from tests.helpers import make_question, make_study

STUDIES = {
    "s1": make_study("s1", "aspirin pain relief headache " * 150),  # 600 words -> s1:0, s1:1
    "s2": make_study("s2", "statin cholesterol lowering lipid " * 25),
    "s3": make_study("s3", "aspirin bleeding gastric risk " * 25),
}
CORPUS = build_corpus(STUDIES)


@pytest.fixture
def graph() -> SyncSelfGraph:
    store = SyncSelfGraph(SQLiteStore(":memory:"), namespace="native-test")
    store.initialize()
    ingest_chunks(store, CORPUS.chunks)
    return store


def test_source_ids_round_trip() -> None:
    assert source_id_of("10480774:3") == "chunk:10480774:3"
    assert chunk_id_of("chunk:10480774:3") == "10480774:3"
    with pytest.raises(ValueError):
        chunk_id_of("study:10480774")


def test_ingest_is_resumable(graph: SyncSelfGraph) -> None:
    assert ingest_chunks(graph, CORPUS.chunks) == 0


def test_retrieve_maps_passages_back_to_shared_chunks(graph: SyncSelfGraph) -> None:
    retriever = HydraNativeRetriever(graph, CORPUS)
    assert retriever.name == ARM == "hydradb_native"
    retrieval = retriever.retrieve(make_question(text="statin cholesterol"), budget_tokens=6000)
    ids = [e.chunk.chunk_id for e in retrieval.evidence]
    assert ids[0] == "s2:0"
    assert len(ids) == len(set(ids))
    # Evidence is the shared chunk itself, not SelfGraph's sub-passage.
    by_id = {c.chunk_id: c for c in CORPUS.chunks}
    assert all(e.chunk == by_id[e.chunk.chunk_id] for e in retrieval.evidence)
    assert retrieval.latency_ms > 0
    # Chunks sharing no query term are never returned, as with BM25.
    assert "s3:0" not in ids


def test_retrieve_respects_budget(graph: SyncSelfGraph) -> None:
    retriever = HydraNativeRetriever(graph, CORPUS)
    retrieval = retriever.retrieve(make_question(text="aspirin"), budget_tokens=450)
    assert sum(e.chunk.n_tokens for e in retrieval.evidence) <= 450
    assert retrieval.evidence
