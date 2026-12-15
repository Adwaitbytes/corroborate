"""Post-hoc, exploratory arm `hydradb_native`: HydraDB's own retrieval API at its documented defaults.

Added after the preregistered analysis; not part of H1-H3 (PREREGISTRATION.md, deviation 7). HydraDB has no
vector or full-text index of its own, so its retrieval API is SelfGraph's: this arm calls SelfGraph `search` on a
default-configured graph over the local HydraDB node, with no graph walk, tuning or embedder of ours. Each shared
chunk is ingested as one source with `insert.text` (no entity extraction); passage hits map back to that chunk.

Ingest: `python -m bench.graph.native` (needs `make hydra-up`; resumable).
"""

import sys
import time
from collections.abc import Iterable, Iterator, Sequence

from selfgraph import HydraDBStore, SyncSelfGraph
from selfgraph.models import SearchHit

from bench.corpus import Corpus
from bench.dataset import Question
from bench.graph.store import hydra_token, hydra_uri
from bench.packing import pack_greedy
from bench.types import Chunk, Retrieval

ARM = "hydradb_native"
NAMESPACE = "medevidence-native-v2"
# Passages are stored and searched without extraction, so skipping it changes no passage hit. Default regex
# extraction made each insert re-resolve against every stored entity (0.2 to 10 s per chunk on HydraDB), too slow.
NO_FACTS: dict[str, list[object]] = {"entities": [], "relations": []}
_SOURCE_PREFIX = "chunk:"
# Ranks every passage, as every other arm ranks the whole corpus before packing the same budget.
SEARCH_K = 100_000


def source_id_of(chunk_id: str) -> str:
    return _SOURCE_PREFIX + chunk_id


def chunk_id_of(source_id: str) -> str:
    if not source_id.startswith(_SOURCE_PREFIX):
        raise ValueError(f"not a chunk source id: {source_id!r}")
    return source_id.removeprefix(_SOURCE_PREFIX)


def open_native_graph() -> SyncSelfGraph:
    """Every SelfGraph setting at its default; only the store and namespace are ours."""
    graph = SyncSelfGraph(
        HydraDBStore(hydra_uri(), auth=("neo4j", hydra_token())), namespace=NAMESPACE
    )
    graph.initialize()
    return graph


def ingest_chunks(graph: SyncSelfGraph, chunks: Iterable[Chunk], *, verbose: bool = False) -> int:
    """Insert each chunk not already stored; returns how many were inserted."""
    inserted = 0
    started = time.perf_counter()
    for chunk in chunks:
        source_id = source_id_of(chunk.chunk_id)
        if graph.sources.get(source_id) is not None:
            continue
        graph.insert.text(chunk.text, source_id=source_id, facts=NO_FACTS)
        inserted += 1
        if verbose and inserted % 25 == 0:
            rate = inserted / (time.perf_counter() - started)
            print(f"  {inserted} chunks inserted ({rate:.2f}/s)", file=sys.stderr)
    return inserted


def _ranked_chunks(
    hits: Sequence[SearchHit], by_id: dict[str, Chunk]
) -> Iterator[tuple[Chunk, float]]:
    for hit in hits:
        if hit.passage is not None:
            yield by_id[chunk_id_of(hit.passage.source_id)], hit.score


class HydraNativeRetriever:
    name = ARM

    def __init__(self, graph: SyncSelfGraph, corpus: Corpus) -> None:
        self._graph = graph
        self._by_id = {c.chunk_id: c for c in corpus.chunks}

    def retrieve(self, question: Question, budget_tokens: int) -> Retrieval:
        started = time.perf_counter()
        result = self._graph.search(question.question, kinds=["passage"], k=SEARCH_K)
        # pack_greedy keeps the first hit of each chunk, so a chunk ranks by its best passage.
        evidence = pack_greedy(_ranked_chunks(result.hits, self._by_id), budget_tokens)
        return Retrieval(evidence=evidence, latency_ms=(time.perf_counter() - started) * 1000.0)


def main() -> int:
    from bench.components import Workbench

    chunks = Workbench().corpus.chunks
    graph = open_native_graph()
    try:
        started = time.perf_counter()
        inserted = ingest_chunks(graph, chunks, verbose=True)
    finally:
        graph.close()
    print(
        f"{inserted} of {len(chunks)} chunks inserted into {NAMESPACE} "
        f"in {time.perf_counter() - started:.0f} s",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
