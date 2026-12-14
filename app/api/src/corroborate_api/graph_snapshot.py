"""Start-up snapshot for the HydraDB graph retriever.

`HydraGraphRetriever` lists every treatment, outcome and study entity in the graph when it is built:
about 190 paged queries, 21 s of a 24 s cold start on a Vercel instance. In the deployed image the
graph is read-only and was loaded by the same build step that records this snapshot, so the lists
cannot drift from the graph. Every instance then reads them from one file instead of the graph.

The snapshot holds exactly what the retriever would have listed (entity ids, names, cached name
vectors and study dates), so retrieval is unchanged; `/api/parity` replays the benchmark through the
deployed retriever and shows it. The file is a NumPy archive read with `allow_pickle=False`.

    python -m corroborate_api.graph_snapshot <path>   # at build time, with HydraDB running
"""

import argparse
import os
import sys
import zipfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from bench.config import TUNING_DIR
from bench.graph.arms import consensus_config, load_fold_configs
from bench.graph.build import OUTCOME, TREATMENT
from bench.graph.embed import CachedEmbedder, Embedder, Matrix
from bench.graph.load import EMBED_CACHE, corpus
from bench.graph.retriever import (
    GraphConfig,
    HydraGraphRetriever,
    _Vocab,  # pyright: ignore[reportPrivateUsage] -- the retriever's own start-up type, rebuilt as-is
    tokens,
)
from bench.graph.retriever import build_retriever as build_listing_retriever
from bench.graph.store import open_graph
from bench.types import Chunk
from selfgraph import SyncSelfGraph

SNAPSHOT_ENV = "CORROBORATE_GRAPH_SNAPSHOT"
TERM_KINDS = (TREATMENT, OUTCOME)


@dataclass(frozen=True)
class TermList:
    """Every entity of one kind, in graph order, with its name vector."""

    ids: tuple[str, ...]
    names: tuple[str, ...]
    vectors: Matrix


@dataclass(frozen=True)
class GraphSnapshot:
    terms: Mapping[str, TermList]
    study_dates: Mapping[str, str]


def save_snapshot(snapshot: GraphSnapshot, path: Path) -> None:
    arrays: dict[str, np.ndarray] = {
        "study_names": np.array(list(snapshot.study_dates), dtype=np.str_),
        "study_dates": np.array(list(snapshot.study_dates.values()), dtype=np.str_),
    }
    for kind, terms in snapshot.terms.items():
        arrays[f"{kind}.ids"] = np.array(terms.ids, dtype=np.str_)
        arrays[f"{kind}.names"] = np.array(terms.names, dtype=np.str_)
        arrays[f"{kind}.vectors"] = terms.vectors.astype(np.float32, copy=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".partial")
    # The .npz layout (one .npy member per array), written member by member so nothing can pickle.
    with zipfile.ZipFile(partial, "w") as archive:
        for name, array in arrays.items():
            with archive.open(f"{name}.npy", "w") as member:
                np.save(member, array, allow_pickle=False)
    partial.replace(path)


def _strings(array: np.ndarray) -> tuple[str, ...]:
    return tuple(str(value) for value in array.tolist())


def load_snapshot(path: Path) -> GraphSnapshot:
    with np.load(path, allow_pickle=False) as archive:
        kinds = sorted({key.split(".", 1)[0] for key in archive.files if "." in key})
        terms = {
            kind: TermList(
                ids=_strings(archive[f"{kind}.ids"]),
                names=_strings(archive[f"{kind}.names"]),
                vectors=archive[f"{kind}.vectors"].astype(np.float32, copy=False),
            )
            for kind in kinds
        }
        dates = dict(
            zip(_strings(archive["study_names"]), _strings(archive["study_dates"]), strict=True)
        )
    return GraphSnapshot(terms=terms, study_dates=dates)


class SnapshotGraphRetriever(HydraGraphRetriever):
    """`HydraGraphRetriever` whose start-up listings come from a snapshot instead of the graph."""

    def __init__(
        self,
        snapshot: GraphSnapshot,
        graph: SyncSelfGraph,
        chunks: Mapping[str, Chunk],
        embedder: Embedder,
        config: GraphConfig | None = None,
    ) -> None:
        missing = [kind for kind in TERM_KINDS if kind not in snapshot.terms]
        if missing:
            raise ValueError(f"graph snapshot has no {', '.join(missing)} terms")
        self._snapshot = snapshot
        super().__init__(graph, chunks, embedder, config, store="hydradb")

    def _load_vocab(self, kind: str) -> _Vocab:
        terms = self._snapshot.terms[kind]
        return _Vocab(
            list(terms.ids), list(terms.names), [tokens(n) for n in terms.names], terms.vectors
        )

    def _load_study_dates(self) -> dict[str, str]:
        return dict(self._snapshot.study_dates)

    @staticmethod
    def capture(retriever: HydraGraphRetriever) -> GraphSnapshot:
        """What `retriever` listed at start-up, in the form `SnapshotGraphRetriever` starts from."""
        terms = {
            kind: TermList(
                ids=tuple(vocab.ids),
                names=tuple(vocab.names),
                vectors=np.asarray(vocab.vectors, dtype=np.float32),
            )
            for kind, vocab in retriever._vocab.items()
        }
        return GraphSnapshot(terms=terms, study_dates=dict(retriever._study_dates))


def build_retriever() -> HydraGraphRetriever:
    """The benchmark's `build_retriever`, started from the snapshot when one is set.

    Mirrors `bench.graph.retriever.build_retriever` and `bench.graph.load.make_retriever` except for
    where the start-up listings come from. Without `CORROBORATE_GRAPH_SNAPSHOT` it is that factory.
    """
    snapshot_path = os.environ.get(SNAPSHOT_ENV)
    if not snapshot_path:
        return build_listing_retriever()
    try:
        config = consensus_config(load_fold_configs(TUNING_DIR, "hydragraph"))
    except FileNotFoundError:
        config = GraphConfig()
    snapshot = load_snapshot(Path(snapshot_path))
    _, chunks = corpus()
    embedder = CachedEmbedder(EMBED_CACHE)
    graph = open_graph("hydradb")
    embedder.release()
    return SnapshotGraphRetriever(snapshot, graph, chunks, embedder, config)


def main() -> int:
    parser = argparse.ArgumentParser(description="Record the graph retriever's start-up listings.")
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    snapshot = SnapshotGraphRetriever.capture(build_listing_retriever())
    save_snapshot(snapshot, args.path)
    counts = {kind: len(terms.ids) for kind, terms in snapshot.terms.items()}
    print(
        f"graph snapshot: {counts}, {len(snapshot.study_dates)} studies -> {args.path}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
