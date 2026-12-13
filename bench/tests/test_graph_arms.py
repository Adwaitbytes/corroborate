import json
from dataclasses import asdict, replace
from pathlib import Path

import pytest

from bench.dataset import NUM_FOLDS, Question, fold_of
from bench.graph.arms import (
    TUNING_FILE,
    VARIANTS,
    FoldedGraphRetriever,
    consensus_config,
    load_fold_configs,
)
from bench.graph.retriever import GraphConfig, HydraGraphRetriever, arm_name, config_from_json
from bench.run import ARMS, GRAPH_ARMS
from tests.test_graph_retriever import QUESTION
from tests.test_graph_retriever import retriever as retriever  # pytest fixture


def test_every_graph_arm_is_registered_and_named_as_its_key() -> None:
    assert set(GRAPH_ARMS) == set(VARIANTS)
    assert {*GRAPH_ARMS, "hipporag2"} <= set(ARMS)
    for arm, (_, flags) in VARIANTS.items():
        store = "memory" if arm.endswith("_memory") else "hydradb"
        assert arm_name(replace(GraphConfig(), **flags), store) == arm


def test_config_round_trips_and_rejects_bad_values() -> None:
    config = GraphConfig(treatment_threshold=0.65, max_matches=16, traversal=False)
    assert config_from_json(asdict(config)) == config
    assert config_from_json({**asdict(config), "outcome_threshold": 1}).outcome_threshold == 1.0
    with pytest.raises(ValueError, match="unknown"):
        config_from_json({**asdict(config), "answer_hint": 1})
    with pytest.raises(ValueError, match="bool"):
        config_from_json({**asdict(config), "traversal": 0})
    with pytest.raises(ValueError, match="number"):
        config_from_json({**asdict(config), "max_matches": True})


def _write_tuning(tmp_path: Path, by_fold: dict[int, GraphConfig]) -> None:
    sweep = {
        str(f): asdict(replace(c, aggregation=False, abstention=False)) for f, c in by_fold.items()
    }
    (tmp_path / TUNING_FILE).write_text(json.dumps({"hydragraph": sweep}))


def test_fold_configs_restore_notes_and_consensus_is_the_majority(tmp_path: Path) -> None:
    common = GraphConfig(treatment_threshold=0.65)
    by_fold = {f: common for f in range(NUM_FOLDS)} | {0: GraphConfig(treatment_threshold=0.8)}
    _write_tuning(tmp_path, by_fold)
    loaded = load_fold_configs(tmp_path, "hydragraph")
    assert all(c.aggregation and c.abstention for c in loaded.values())
    assert loaded[0].treatment_threshold == 0.8
    assert consensus_config(loaded) == common
    with pytest.raises(FileNotFoundError):
        load_fold_configs(tmp_path / "missing", "hydragraph")


def test_each_question_uses_its_own_fold_config(retriever: HydraGraphRetriever) -> None:
    # Two review ids in different folds; only one fold's thresholds can match anything (scores never exceed 1).
    reviews = {fold_of(f"r{i}"): f"r{i}" for i in range(50)}
    loose, strict = sorted(reviews)[:2]
    configs = {
        f: GraphConfig(treatment_threshold=1.01, outcome_threshold=1.01) for f in range(NUM_FOLDS)
    }
    configs[loose] = GraphConfig(treatment_threshold=0.5)
    folded = FoldedGraphRetriever(retriever, configs, "hydragraph_memory")

    def ask(review: str) -> set[str]:
        question = Question(
            "q", QUESTION, "no difference", ("111",), review, 2020, "low", False, "x"
        )
        return {
            e.chunk.study_id for e in folded.retrieve(question, 6000).evidence if len(e.path) == 5
        }

    assert "111" in ask(reviews[loose])
    assert "111" not in ask(reviews[strict])
