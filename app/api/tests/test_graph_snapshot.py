from collections.abc import Mapping
from pathlib import Path

import numpy as np
import pytest
from bench.graph.build import OUTCOME, TREATMENT
from bench.graph.retriever import HydraGraphRetriever
from bench.types import Chunk

from corroborate_api.graph_snapshot import (
    GraphSnapshot,
    SnapshotGraphRetriever,
    TermList,
    load_snapshot,
    save_snapshot,
)


def _snapshot() -> GraphSnapshot:
    return GraphSnapshot(
        terms={
            TREATMENT: TermList(
                ids=("t1", "t2"),
                names=("chromoscopy", "conventional endoscopy"),
                vectors=np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32),
            ),
            OUTCOME: TermList(ids=(), names=(), vectors=np.zeros((0, 1), dtype=np.float32)),
        },
        study_dates={"16767577": "2006-06-13", "19139000": ""},
    )


class _NoGraph:
    """Stands in for the graph client; any start-up listing would fail the test."""

    @property
    def entities(self) -> object:
        raise AssertionError("the snapshot retriever must not list entities at start-up")


class _NoEmbedder:
    def encode(self, texts: list[str]) -> np.ndarray:
        raise AssertionError(f"unexpected encode of {len(texts)} texts at start-up")


def _assert_same(actual: GraphSnapshot, expected: GraphSnapshot) -> None:
    assert set(actual.terms) == set(expected.terms)
    for kind, terms in expected.terms.items():
        assert actual.terms[kind].ids == terms.ids
        assert actual.terms[kind].names == terms.names
        assert actual.terms[kind].vectors.dtype == np.float32
        np.testing.assert_array_equal(actual.terms[kind].vectors, terms.vectors)
    assert dict(actual.study_dates) == dict(expected.study_dates)


def test_snapshot_round_trips_through_a_file(tmp_path: Path) -> None:
    path = tmp_path / "graph-startup.npz"
    save_snapshot(_snapshot(), path)
    _assert_same(load_snapshot(path), _snapshot())


def test_snapshot_file_holds_no_pickled_objects(tmp_path: Path) -> None:
    path = tmp_path / "graph-startup.npz"
    save_snapshot(_snapshot(), path)
    with np.load(path, allow_pickle=False) as archive:
        assert all(archive[key].dtype != object for key in archive.files)


def test_retriever_starts_from_the_snapshot_without_querying_the_graph() -> None:
    chunks: Mapping[str, Chunk] = {}
    retriever = SnapshotGraphRetriever(
        _snapshot(),
        _NoGraph(),  # pyright: ignore[reportArgumentType] -- a graph that fails if it is used
        chunks,
        _NoEmbedder(),
    )
    assert isinstance(retriever, HydraGraphRetriever)
    assert retriever.name == "hydragraph"
    _assert_same(SnapshotGraphRetriever.capture(retriever), _snapshot())


def test_retriever_rejects_a_snapshot_missing_a_term_kind() -> None:
    broken = GraphSnapshot(terms={TREATMENT: _snapshot().terms[TREATMENT]}, study_dates={})
    with pytest.raises(ValueError, match="Outcome"):
        SnapshotGraphRetriever(
            broken,
            _NoGraph(),  # pyright: ignore[reportArgumentType] -- a graph that fails if it is used
            {},
            _NoEmbedder(),
        )
