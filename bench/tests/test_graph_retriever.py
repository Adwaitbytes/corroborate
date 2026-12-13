import hashlib
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from bench.chunking import chunk_study
from bench.dataset import Question, Study
from bench.graph.build import (
    SAME_AS,
    TREATMENT,
    build_graph,
    finding_name,
    link_synonyms,
    normalize_name,
)
from bench.graph.embed import CachedEmbedder, Matrix
from bench.graph.model import ChunkExtraction, Direction, Finding
from bench.graph.retriever import (
    GraphConfig,
    HydraGraphRetriever,
    lexical_similarity,
    tokens,
)
from bench.graph.store import load_graph, open_graph
from bench.types import Chunk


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


STUDIES = {
    "111": Study(
        "111",
        "Drains trial",
        "2007-05-01",
        "Drains versus no drains. No difference in lymphocyst formation.",
    ),
    "222": Study(
        "222",
        "Later trial",
        "2015-01-01",
        "Drainage reduced lymphocyst formation significantly in women.",
    ),
    "333": Study(
        "333",
        "Other topic",
        "2010-01-01",
        "Aspirin lowered stroke compared with placebo.",
    ),
}


def _finding(
    fid: str,
    a: str,
    b: str,
    outcome: str,
    direction: Direction,
    sig: bool | None,
    quote: str,
) -> Finding:
    study = fid.split(":")[0]
    return Finding(
        fid,
        study,
        fid.split("#")[0],
        a,
        b,
        outcome,
        "",
        direction,
        sig,
        "",
        None,
        quote,
    )


FINDINGS = [
    _finding(
        "111:0#0",
        "drains",
        "no drains",
        "lymphocyst formation",
        "no difference",
        False,
        "No difference",
    ),
    # Reported the other way round: the comparator of the question is this finding's intervention.
    _finding(
        "222:0#0",
        "no drainage",
        "drainage",
        "lymphocyst formation",
        "higher",
        True,
        "Drainage reduced",
    ),
    _finding(
        "333:0#0",
        "aspirin",
        "placebo",
        "stroke",
        "lower",
        True,
        "Aspirin lowered stroke",
    ),
]


def _extractions() -> list[ChunkExtraction]:
    return [
        ChunkExtraction(f.chunk_id, f.study_id, (f,), (), (), 0, True, 0, 0)
        for f in FINDINGS
    ]


@pytest.fixture
def retriever(tmp_path: Path) -> Iterator[HydraGraphRetriever]:
    embedder = CachedEmbedder(tmp_path / "e.sqlite", BagOfWords)
    facts = build_graph(STUDIES, _extractions(), embedder)
    graph = open_graph("memory", namespace="test")
    load_graph(graph, facts)
    chunks = {c.chunk_id: c for s in STUDIES.values() for c in chunk_study(s)}
    yield HydraGraphRetriever(
        graph, chunks, embedder, GraphConfig(treatment_threshold=0.5), store="memory"
    )
    graph.close()


def _question(text: str) -> Question:
    return Question(
        "q1", text, "no difference", ("111",), "r1", 2020, "low", False, "x"
    )


QUESTION = "Is lymphocyst formation higher, lower, or the same when comparing drainage to no drainage?"


def test_finding_names_survive_id_slugging() -> None:
    assert finding_name(FINDINGS[0]) == "111 c0 f0"


def test_negation_mismatch_is_penalised(retriever: HydraGraphRetriever) -> None:
    (top, *_) = retriever.match("drainage", TREATMENT)
    assert not top.name.startswith("no ")


def test_normalize_and_lexical_similarity() -> None:
    assert normalize_name("  Placebo (P-P). ") == "placebo (p-p"
    assert lexical_similarity(tokens("the rate of stroke"), tokens("stroke")) == 1.0


def test_synonym_links_respect_threshold() -> None:
    edges = link_synonyms(
        TREATMENT,
        ["drains", "drains", "drainage", "no drainage", "aspirin"],
        BagOfWords(),
    )
    assert all(e.cosine >= 0.8 for e in edges)
    assert not any("aspirin" in (e.a, e.b) for e in edges)


def test_intersection_finds_both_studies_and_orients_directions(
    retriever: HydraGraphRetriever,
) -> None:
    result = retriever.retrieve(_question(QUESTION), 6000)
    studies = [e.chunk.study_id for e in result.evidence]
    assert studies[:2] == ["111", "222"] or studies[:2] == ["222", "111"]
    assert "333" not in studies[:2]
    aggregate = result.notes[0]
    assert aggregate.startswith("Graph aggregate: 2 studies")
    # Study 222 said "no drainage is higher", which oriented to the question is "drainage is lower".
    assert "1 lower (significant)" in aggregate and "1 no difference" in aggregate
    assert result.evidence[0].path[0].startswith("Intervention:")
    assert not any(n.startswith("Abstention") for n in result.notes)


def test_as_of_hides_later_studies(retriever: HydraGraphRetriever) -> None:
    result = retriever.retrieve(_question(QUESTION), 6000, as_of="2010-01-01")
    assert "222" not in {e.chunk.study_id for e in result.evidence}
    assert "published by 2010-01-01" in result.notes[0]


def test_abstention_note_when_nothing_matches(retriever: HydraGraphRetriever) -> None:
    q = _question(
        "Is hair growth higher, lower, or the same when comparing minoxidil to sham?"
    )
    result = retriever.retrieve(q, 6000)
    assert any(n.startswith("Abstention check:") for n in result.notes)
    off = retriever.with_config(replace(retriever.config, abstention=False)).retrieve(
        q, 6000
    )
    assert not any(n.startswith("Abstention") for n in off.notes)


def test_budget_is_respected(retriever: HydraGraphRetriever) -> None:
    result = retriever.retrieve(_question(QUESTION), 12)
    assert sum(e.chunk.n_tokens for e in result.evidence) <= 12


def test_ablation_names_and_aggregation_off(retriever: HydraGraphRetriever) -> None:
    off = retriever.with_config(
        replace(retriever.config, aggregation=False, traversal=False)
    )
    assert off.name == "hydragraph[traversal_off,aggregation_off,store=memory]"
    assert retriever.name == "hydragraph[store=memory]"
    assert not any(
        n.startswith("Graph aggregate")
        for n in off.retrieve(_question(QUESTION), 6000).notes
    )


def test_synonym_edges_are_loaded(retriever: HydraGraphRetriever) -> None:
    drains = retriever.match("drains", TREATMENT)[0].entity_id
    result = retriever._graph.neighbors(drains, types=[SAME_AS])
    assert all(r.type == SAME_AS for r in result.relations)


def test_chunk_type_is_shared(retriever: HydraGraphRetriever) -> None:
    result = retriever.retrieve(_question(QUESTION), 6000)
    assert all(isinstance(e.chunk, Chunk) for e in result.evidence)
    assert normalize_name("Drains") == "drains"
