"""Bulk-loads the extracted findings into HydraDB through SelfGraph, and builds retrievers over either store.

Run: `python -m bench.graph.load` (needs `make hydra-up` and results/graph/findings.jsonl).
"""

import argparse
import json
import sys
from dataclasses import asdict

from bench.chunking import chunk_study
from bench.dataset import MedEvidence, load_medevidence
from bench.graph.build import GraphFacts, build_graph
from bench.graph.embed import CachedEmbedder
from bench.graph.model import read_extractions
from bench.graph.paths import EMBED_CACHE_DIR, FINDINGS_JSONL, RESULTS_DIR, dataset_path
from bench.graph.retriever import GraphConfig, HydraGraphRetriever
from bench.graph.store import NAMESPACE, StoreKind, load_graph, open_graph
from bench.types import Chunk

EMBED_CACHE = EMBED_CACHE_DIR / "qwen3-0.6b.sqlite"


def corpus() -> tuple[MedEvidence, dict[str, Chunk]]:
    data = load_medevidence(dataset_path())
    chunks = {c.chunk_id: c for s in data.studies.values() for c in chunk_study(s)}
    return data, chunks


def build_facts(data: MedEvidence, embedder: CachedEmbedder) -> GraphFacts:
    return build_graph(data.studies, read_extractions(FINDINGS_JSONL), embedder)


def make_retriever(
    store: StoreKind = "hydradb",
    config: GraphConfig | None = None,
    *,
    namespace: str = NAMESPACE,
) -> HydraGraphRetriever:
    """HydraDB reads the loaded namespace; "memory" loads the same facts into an in-process store first."""
    data, chunks = corpus()
    embedder = CachedEmbedder(EMBED_CACHE)
    graph = open_graph(store, namespace=namespace)
    if store == "memory":
        load_graph(graph, build_facts(data, embedder))
    embedder.release()
    return HydraGraphRetriever(graph, chunks, embedder, config, store=store)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", choices=("hydradb", "memory"), default="hydradb")
    parser.add_argument("--namespace", default=NAMESPACE)
    args = parser.parse_args()
    data, _ = corpus()
    embedder = CachedEmbedder(EMBED_CACHE)
    facts = build_facts(data, embedder)
    embedder.release()
    print(
        f"{len(facts.studies)} studies, {len(facts.findings)} findings, {len(facts.synonyms)} synonym edges",
        file=sys.stderr,
    )
    graph = open_graph(args.store, namespace=args.namespace)
    try:
        stats = load_graph(graph, facts, verbose=True)
    finally:
        graph.close()
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    payload = asdict(stats) | {"store": args.store, "namespace": args.namespace}
    (RESULTS_DIR / f"load_stats_{args.store}.json").write_text(
        json.dumps(payload, indent=2) + "\n"
    )
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
