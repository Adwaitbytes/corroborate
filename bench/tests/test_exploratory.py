import json

import pytest

from bench.dataset import Answer, Question
from bench.exploratory import build_exploratory, render_markdown, summary_json
from bench.records import PredictionRecord
from bench.types import Prediction
from tests.helpers import make_question

GOLD: list[Answer] = ["lower", "higher", "no difference", "lower", "higher", "lower"]
QUESTIONS: dict[str, Question] = {
    f"q{i}": make_question(f"q{i}", answer=g, relevant=("s1",), review_id=f"r{i // 2}")
    for i, g in enumerate(GOLD)
}


def runs(arm: str, correct_upto: int, latency: float) -> dict[int, list[PredictionRecord]]:
    def record(i: int, run: int) -> PredictionRecord:
        qid = f"q{i}"
        label: Answer = GOLD[i] if i < correct_upto else "insufficient data"
        prediction = Prediction(
            question_id=qid,
            arm=arm,
            run=run,
            label=label,
            cited_study_ids=("s1",),
            rationale="",
            input_tokens=10,
            output_tokens=5,
            cost_usd=0.001,
            latency_ms=1000.0,
            parse_ok=True,
            retrieved_study_ids=("s1",),
        )
        return PredictionRecord(
            prediction=prediction,
            retrieval_latency_ms=latency + i,
            reader_cached=False,
            latency_source="live",
        )

    return {run: [record(i, run) for i in range(len(GOLD))] for run in (1, 2, 3)}


def test_exploratory_summary_compares_against_both_arms_without_holm() -> None:
    arm_runs = {
        "native": runs("native", 3, 10.0),
        "base": runs("base", 5, 100.0),
        "graph": runs("graph", 4, 50.0),
    }
    summary = build_exploratory(
        arm_runs, QUESTIONS, arm="native", compared=("base", "graph"), resamples=200
    )
    assert [r.arm for r in summary.rows] == ["native", "base", "graph"]
    native = summary.rows[0]
    assert native.accuracy_runs == [0.5, 0.5, 0.5]
    assert native.retrieval_p50_ms == 12.5
    assert native.reader_cost_usd == pytest.approx(0.018)
    by_other = {c.baseline: c for c in summary.comparisons}
    assert set(by_other) == {"base", "graph"}
    assert by_other["base"].delta == pytest.approx(-2 / 6)
    assert by_other["base"].mcnemar_b == 0 and by_other["base"].mcnemar_c == 2
    assert all(c.p_holm is None for c in summary.comparisons)
    markdown = render_markdown(summary)
    assert "post-hoc, exploratory" in markdown.lower()
    assert "| `native` vs `base` | 6 |" in markdown
    assert json.loads(summary_json(summary))["arm"] == "native"
