"""Runner arms for the graph system: hydragraph, its preregistered ablations, and HippoRAG 2.

Thresholds come from results/tuning/hydragraph.json, written by `python -m bench.graph.recall`: per variant and
fold, the grid point with the best study recall on the other four folds. Each question is retrieved with the
configuration of its own fold, so no question is answered by thresholds tuned on it.
"""

import json
from collections import Counter
from dataclasses import replace
from pathlib import Path

from bench.dataset import Question, fold_of
from bench.graph.hipporag import HippoRAG2Retriever
from bench.graph.retriever import (
    GraphConfig,
    HydraGraphRetriever,
    arm_name,
    config_from_json,
)
from bench.graph.store import StoreKind
from bench.types import Retrieval

TUNING_FILE = "hydragraph.json"
# Ablation arm -> (tuned variant whose thresholds it uses, flags switched off).
VARIANTS: dict[str, tuple[str, dict[str, bool]]] = {
    "hydragraph": ("hydragraph", {}),
    "hydragraph_traversal_off": ("hydragraph_traversal_off", {"traversal": False}),
    "hydragraph_vector_seed_off": ("hydragraph_vector_seed_off", {"vector_seed": False}),
    "hydragraph_aggregation_off": ("hydragraph", {"aggregation": False}),
    "hydragraph_abstention_off": ("hydragraph", {"abstention": False}),
    "hydragraph_memory": ("hydragraph", {}),
}


def load_fold_configs(tuning_dir: Path, variant: str) -> dict[int, GraphConfig]:
    """Tuning sweeps ran with notes off (they never change evidence); scored arms turn them back on."""
    path = tuning_dir / TUNING_FILE
    if not path.is_file():
        raise FileNotFoundError(f"{path} missing; run `python -m bench.graph.recall` first")
    raw: dict[str, dict[str, dict[str, object]]] = json.loads(path.read_text())
    folds = raw[variant]
    return {
        int(fold): replace(config_from_json(cfg), aggregation=True, abstention=True)
        for fold, cfg in folds.items()
    }


def consensus_config(configs: dict[int, GraphConfig]) -> GraphConfig:
    """For questions outside the benchmark (the product), the setting most folds chose."""
    return Counter(configs.values()).most_common(1)[0][0]


class FoldedGraphRetriever:
    def __init__(
        self, base: HydraGraphRetriever, configs: dict[int, GraphConfig], name: str
    ) -> None:
        self._by_fold = {fold: base.with_config(config) for fold, config in configs.items()}
        self.name = name

    def retrieve(
        self, question: Question, budget_tokens: int, *, as_of: str | None = None
    ) -> Retrieval:
        return self._by_fold[fold_of(question.review_id)].retrieve(
            question, budget_tokens, as_of=as_of
        )


def build_graph_arm(arm: str, tuning_dir: Path) -> FoldedGraphRetriever:
    # Imported here: building a store loads selfgraph, torch and the embedding cache.
    from bench.graph.load import make_retriever

    variant, flags = VARIANTS[arm]
    store: StoreKind = "memory" if arm.endswith("_memory") else "hydradb"
    configs = {f: replace(c, **flags) for f, c in load_fold_configs(tuning_dir, variant).items()}
    base = make_retriever(store, consensus_config(configs))
    name = arm_name(next(iter(configs.values())), store)
    if name != arm:
        raise AssertionError(f"arm {arm} would record predictions as {name}")
    return FoldedGraphRetriever(base, configs, name)


def build_hipporag_arm() -> HippoRAG2Retriever:
    from bench.graph.embed import CachedEmbedder
    from bench.graph.load import EMBED_CACHE, corpus
    from bench.graph.model import read_extractions
    from bench.graph.paths import FINDINGS_JSONL

    _, chunks = corpus()
    embedder = CachedEmbedder(EMBED_CACHE)
    return HippoRAG2Retriever(chunks, read_extractions(FINDINGS_JSONL), embedder)
