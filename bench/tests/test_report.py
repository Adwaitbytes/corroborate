import json
from pathlib import Path

import pytest

from bench.dataset import Answer, Question
from bench.records import PredictionRecord, write_records
from bench.report import build_summary, load_arm_runs, render_markdown, summary_json
from bench.types import Prediction
from tests.helpers import make_question

GOLD: list[Answer] = ["lower", "higher", "no difference", "lower", "higher", "lower"]
QUESTIONS: dict[str, Question] = {
    f"q{i}": make_question(f"q{i}", answer=g, relevant=("s1",), review_id=f"r{i // 2}")
    for i, g in enumerate(GOLD)
}


def record(
    qid: str, arm: str, run: int, label: Answer, *, source: str = "live"
) -> PredictionRecord:
    prediction = Prediction(
        question_id=qid,
        arm=arm,
        run=run,
        label=label,
        cited_study_ids=("s1",),
        rationale="",
        input_tokens=1000,
        output_tokens=100,
        cost_usd=0.003,
        latency_ms=1000.0 + run,
        parse_ok=True,
        retrieved_study_ids=("s1",),
    )
    return PredictionRecord(
        prediction=prediction,
        retrieval_latency_ms=5.0,
        reader_cached=source != "live",
        latency_source="live" if source == "live" else "missing",
    )


def write_arm(
    results: Path, arm: str, correct_upto: int, runs: int = 2, source: str = "live"
) -> None:
    for run in range(runs):
        records = [
            record(
                qid, arm, run, q.answer if i < correct_upto else "insufficient data", source=source
            )
            for i, (qid, q) in enumerate(QUESTIONS.items())
        ]
        write_records(results / arm / f"run{run}.jsonl", records)


def test_summary_has_metrics_and_holm_adjusted_comparisons(tmp_path: Path) -> None:
    write_arm(tmp_path, "hybrid_rerank", correct_upto=3)
    write_arm(tmp_path, "bm25", correct_upto=2)
    write_arm(tmp_path, "oracle", correct_upto=6, source="cached")
    summary = build_summary(
        load_arm_runs(tmp_path),
        QUESTIONS,
        baseline="hybrid_rerank",
        primary="hydra_selfgraph",
        resamples=500,
    )
    arms = summary.arms
    assert arms["hybrid_rerank"].accuracy.mean == pytest.approx(0.5)
    assert arms["hybrid_rerank"].accuracy.sd == pytest.approx(0.0)
    assert arms["oracle"].latency_ms.n == 0
    assert arms["bm25"].latency_ms.p50 == pytest.approx(1000.5)
    comparisons = {c.arm: c for c in summary.comparisons if c.subset == "all"}
    assert set(comparisons) == {"bm25", "oracle"}
    oracle = comparisons["oracle"]
    assert oracle.delta == pytest.approx(0.5)
    assert oracle.family == "secondary"
    assert oracle.p_holm is not None and oracle.p_holm >= oracle.p_value
    assert json.loads(summary_json(summary))["baseline"] == "hybrid_rerank"
    markdown = render_markdown(summary)
    assert "| hybrid_rerank |" in markdown and "McNemar" in markdown


def test_load_arm_runs_skips_non_arm_directories(tmp_path: Path) -> None:
    write_arm(tmp_path, "bm25", correct_upto=1, runs=1)
    (tmp_path / "tuning").mkdir()
    (tmp_path / "tuning" / "hybrid.json").write_text("{}")
    assert list(load_arm_runs(tmp_path)) == ["bm25"]


def test_load_arm_runs_leaves_out_the_exploratory_arm(tmp_path: Path) -> None:
    write_arm(tmp_path, "bm25", correct_upto=1, runs=1)
    write_arm(tmp_path, "hydradb_native", correct_upto=1, runs=1)
    assert list(load_arm_runs(tmp_path)) == ["bm25"]
