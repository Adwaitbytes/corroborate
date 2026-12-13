from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path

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
from bench.graph.embed import CachedEmbedder
from bench.graph.model import ChunkExtraction, Direction, Finding
from bench.graph.retriever import (
    DENSE_FILL_WEIGHT,
    GraphConfig,
    HydraGraphRetriever,
    lexical_similarity,
    tokens,
)
from bench.graph.store import load_graph, open_graph
from bench.types import Chunk
from tests.graph_fakes import BagOfWords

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
    return [ChunkExtraction(f.chunk_id, f.study_id, (f,), (), (), 0, True, 0, 0) for f in FINDINGS]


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
    return Question("q1", text, "no difference", ("111",), "r1", 2020, "low", False, "x")


QUESTION = (
    "Is lymphocyst formation higher, lower, or the same when comparing drainage to no drainage?"
)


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
    paths = {e.chunk.study_id: e.path for e in result.evidence}
    assert paths["111"] == (
        "intervention:drains",
        "comparator:no drains",
        "outcome:lymphocyst formation",
        "study:111 (2007)",
        "finding:no difference",
    )
    # Study 222 reported the arms the other way round; the path is oriented to the question.
    assert paths["222"][:2] == ("intervention:drainage", "comparator:no drainage")
    assert paths["222"][-1] == "finding:lower (significant)"
    assert not any(n.startswith("Abstention") for n in result.notes)


def test_as_of_hides_later_studies(retriever: HydraGraphRetriever) -> None:
    result = retriever.retrieve(_question(QUESTION), 6000, as_of="2010-01-01")
    assert "222" not in {e.chunk.study_id for e in result.evidence}
    assert "published by 2010-01-01" in result.notes[0]


def test_abstention_note_when_nothing_matches(retriever: HydraGraphRetriever) -> None:
    q = _question("Is hair growth higher, lower, or the same when comparing minoxidil to sham?")
    result = retriever.retrieve(q, 6000)
    (note,) = [n for n in result.notes if n.startswith("Abstention check:")]
    assert "missing terms: hair growth, minoxidil, sham" in note
    # Every term is in the graph, but no finding compares the arms on this outcome.
    swapped = _question(
        "Is lymphocyst formation higher, lower, or the same when comparing aspirin to placebo?"
    )
    (partial,) = [n for n in retriever.retrieve(swapped, 6000).notes if n.startswith("Abstention")]
    assert "missing terms: none" in partial
    off = retriever.with_config(replace(retriever.config, abstention=False)).retrieve(q, 6000)
    assert not any(n.startswith("Abstention") for n in off.notes)


def test_vector_seed_fills_spare_budget_below_graph_hits(retriever: HydraGraphRetriever) -> None:
    graph_and_fill = retriever.retrieve(_question(QUESTION), 6000).evidence
    graph_scores = [e.score for e in graph_and_fill if len(e.path) == 5]
    fill_scores = [e.score for e in graph_and_fill if len(e.path) == 1]
    assert graph_scores and max(fill_scores, default=0.0) < min(graph_scores)

    unmatched = _question(
        "Is hair growth higher, lower, or the same when comparing minoxidil to sham?"
    )
    filled = retriever.retrieve(unmatched, 6000).evidence
    assert {e.chunk.study_id for e in filled} == {"111", "222", "333"}
    assert {e.path for e in filled if e.chunk.study_id == "333"} == {("study:333 (2010)",)}
    before_2012 = retriever.retrieve(unmatched, 6000, as_of="2012-01-01").evidence
    assert {e.chunk.study_id for e in before_2012} == {"111", "333"}
    off = retriever.with_config(replace(retriever.config, vector_seed=False))
    assert off.retrieve(unmatched, 6000).evidence == ()


def test_graph_contributes_only_the_chunks_its_findings_came_from(tmp_path: Path) -> None:
    filler = " ".join(f"word{i}" for i in range(900))
    studies = {
        **STUDIES,
        "444": Study(
            "444", "Long trial", "2012-01-01", f"Drains raised lymphocyst formation. {filler}"
        ),
    }
    partial = _finding(
        "444:0#0", "drains", "compression", "lymphocyst formation", "higher", True, "Drains raised"
    )
    extractions = [
        *_extractions(),
        ChunkExtraction(partial.chunk_id, "444", (partial,), (), (), 0, True, 0, 0),
    ]
    embedder = CachedEmbedder(tmp_path / "e.sqlite", BagOfWords)
    graph = open_graph("memory", namespace="test-long")
    load_graph(graph, build_graph(studies, extractions, embedder))
    chunks = {c.chunk_id: c for s in studies.values() for c in chunk_study(s)}
    assert sum(c.study_id == "444" for c in chunks.values()) > 1
    retriever = HydraGraphRetriever(
        graph, chunks, embedder, GraphConfig(treatment_threshold=0.5), store="memory"
    )
    evidence = retriever.retrieve(_question(QUESTION), 6000).evidence
    long_trial = [e for e in evidence if e.chunk.study_id == "444"]
    assert [len(e.path) for e in long_trial if e.score > DENSE_FILL_WEIGHT] == [5]
    graph.close()


def test_max_studies_caps_graph_studies_and_leaves_the_rest_to_dense_fill(
    retriever: HydraGraphRetriever,
) -> None:
    capped = retriever.with_config(replace(retriever.config, max_studies=1))
    evidence = capped.retrieve(_question(QUESTION), 6000).evidence
    assert len({e.chunk.study_id for e in evidence if len(e.path) == 5}) == 1
    assert {e.chunk.study_id for e in evidence} == {"111", "222", "333"}


def test_budget_is_respected(retriever: HydraGraphRetriever) -> None:
    result = retriever.retrieve(_question(QUESTION), 12)
    assert sum(e.chunk.n_tokens for e in result.evidence) <= 12


def test_ablation_names_and_aggregation_off(retriever: HydraGraphRetriever) -> None:
    off = retriever.with_config(replace(retriever.config, aggregation=False, traversal=False))
    assert off.name == "hydragraph_traversal_off_aggregation_off_memory"
    assert retriever.name == "hydragraph_memory"
    assert not any(
        n.startswith("Graph aggregate") for n in off.retrieve(_question(QUESTION), 6000).notes
    )


def test_synonym_edges_are_loaded(retriever: HydraGraphRetriever) -> None:
    drains = retriever.match("drains", TREATMENT)[0].entity_id
    result = retriever.graph.neighbors(drains, types=[SAME_AS])
    assert all(r.type == SAME_AS for r in result.relations)


def test_chunk_type_is_shared(retriever: HydraGraphRetriever) -> None:
    result = retriever.retrieve(_question(QUESTION), 6000)
    assert all(isinstance(e.chunk, Chunk) for e in result.evidence)
    assert normalize_name("Drains") == "drains"
