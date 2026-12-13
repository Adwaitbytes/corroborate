"""Scoring of predictions against gold labels. The only module besides the report that reads
`Question.answer`."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from bench.dataset import ANSWERS, Answer, Question
from bench.types import Prediction


@dataclass(frozen=True)
class RunMetrics:
    n: int
    accuracy: float
    macro_f1: float
    insufficient_precision: float | None
    insufficient_recall: float | None
    citation_precision: float | None
    citation_recall: float
    study_recall: float
    parse_rate: float
    cost_per_question: float
    input_tokens_per_question: float
    output_tokens_per_question: float


def label_precision_recall(
    gold: Sequence[Answer], predicted: Sequence[Answer], label: Answer
) -> tuple[float | None, float | None]:
    tp = sum(1 for g, p in zip(gold, predicted, strict=True) if g == p == label)
    n_pred = sum(1 for p in predicted if p == label)
    n_gold = sum(1 for g in gold if g == label)
    return (tp / n_pred if n_pred else None, tp / n_gold if n_gold else None)


def macro_f1(gold: Sequence[Answer], predicted: Sequence[Answer]) -> float:
    """Mean F1 over labels that occur in gold or predictions."""
    scores: list[float] = []
    for label in ANSWERS:
        if label not in gold and label not in predicted:
            continue
        precision, recall = label_precision_recall(gold, predicted, label)
        p, r = precision or 0.0, recall or 0.0
        scores.append(2 * p * r / (p + r) if p + r else 0.0)
    return sum(scores) / len(scores)


def citation_scores(
    predictions: Sequence[Prediction], relevant: Mapping[str, Sequence[str]]
) -> tuple[float | None, float]:
    """Precision is averaged over predictions that cite something; recall over all predictions."""
    precisions: list[float] = []
    recalls: list[float] = []
    for p in predictions:
        gold = set(relevant[p.question_id])
        cited = set(p.cited_study_ids)
        if cited:
            precisions.append(len(cited & gold) / len(cited))
        recalls.append(len(cited & gold) / len(gold))
    precision = sum(precisions) / len(precisions) if precisions else None
    return precision, sum(recalls) / len(recalls)


def percentile(values: Sequence[float], q: float) -> float:
    return float(np.percentile(np.asarray(values, dtype=float), q))


def run_metrics(predictions: Sequence[Prediction], questions: Mapping[str, Question]) -> RunMetrics:
    if not predictions:
        raise ValueError("no predictions to score")
    gold: list[Answer] = [questions[p.question_id].answer for p in predictions]
    predicted: list[Answer] = [p.label for p in predictions]
    relevant = {p.question_id: questions[p.question_id].relevant_study_ids for p in predictions}
    insufficient_p, insufficient_r = label_precision_recall(gold, predicted, "insufficient data")
    citation_p, citation_r = citation_scores(predictions, relevant)
    n = len(predictions)
    study_recall = sum(
        len(set(p.retrieved_study_ids) & set(relevant[p.question_id]))
        / len(set(relevant[p.question_id]))
        for p in predictions
    )
    return RunMetrics(
        n=n,
        accuracy=sum(g == p for g, p in zip(gold, predicted, strict=True)) / n,
        macro_f1=macro_f1(gold, predicted),
        insufficient_precision=insufficient_p,
        insufficient_recall=insufficient_r,
        citation_precision=citation_p,
        citation_recall=citation_r,
        study_recall=study_recall / n,
        parse_rate=sum(p.parse_ok for p in predictions) / n,
        cost_per_question=sum(p.cost_usd for p in predictions) / n,
        input_tokens_per_question=sum(p.input_tokens for p in predictions) / n,
        output_tokens_per_question=sum(p.output_tokens for p in predictions) / n,
    )
