import pytest

from bench.dataset import Answer
from bench.metrics import (
    citation_scores,
    label_precision_recall,
    macro_f1,
    percentile,
    run_metrics,
)
from bench.types import Prediction
from tests.helpers import make_question


def pred(
    qid: str, label: Answer, *, cited: tuple[str, ...] = (), retrieved: tuple[str, ...] = ()
) -> Prediction:
    return Prediction(
        question_id=qid,
        arm="a",
        run=0,
        label=label,
        cited_study_ids=cited,
        rationale="",
        input_tokens=10,
        output_tokens=2,
        cost_usd=0.01,
        latency_ms=100.0,
        parse_ok=True,
        retrieved_study_ids=retrieved,
    )


def test_macro_f1_perfect_and_partial() -> None:
    gold: list[Answer] = ["higher", "lower", "lower"]
    assert macro_f1(gold, gold) == pytest.approx(1.0)
    # higher: P=1/2 R=1 F=2/3; lower: P=1 R=1/2 F=2/3.
    assert macro_f1(gold, ["higher", "higher", "lower"]) == pytest.approx(2 / 3)


def test_label_precision_recall_handles_absent_label() -> None:
    gold: list[Answer] = ["insufficient data", "lower", "lower"]
    predicted: list[Answer] = ["insufficient data", "insufficient data", "lower"]
    assert label_precision_recall(gold, predicted, "insufficient data") == (
        pytest.approx(0.5),
        pytest.approx(1.0),
    )
    assert label_precision_recall(["lower"], ["lower"], "insufficient data") == (None, None)


def test_citation_scores_average_over_questions() -> None:
    relevant = {"q1": ("s1", "s2"), "q2": ("s3",)}
    predictions = [pred("q1", "lower", cited=("s1", "x")), pred("q2", "lower")]
    precision, recall = citation_scores(predictions, relevant)
    assert precision == pytest.approx(0.5)  # only q1 cited anything
    assert recall == pytest.approx((0.5 + 0.0) / 2)


def test_percentile_uses_linear_interpolation() -> None:
    assert percentile([1.0, 2.0, 3.0, 4.0], 50) == pytest.approx(2.5)


def test_run_metrics_reads_gold_only_from_questions() -> None:
    questions = {
        "q1": make_question("q1", answer="lower", relevant=("s1",)),
        "q2": make_question("q2", answer="higher", relevant=("s2", "s3")),
    }
    predictions = [
        pred("q1", "lower", cited=("s1",), retrieved=("s1", "s9")),
        pred("q2", "lower", retrieved=("s2",)),
    ]
    metrics = run_metrics(predictions, questions)
    assert metrics.accuracy == pytest.approx(0.5)
    assert metrics.study_recall == pytest.approx((1.0 + 0.5) / 2)
    assert metrics.cost_per_question == pytest.approx(0.01)
    assert metrics.parse_rate == pytest.approx(1.0)
    assert metrics.n == 2


def test_run_metrics_rejects_unknown_questions() -> None:
    with pytest.raises(KeyError):
        run_metrics([pred("nope", "lower")], {"q1": make_question("q1")})
