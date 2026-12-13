from pathlib import Path

import pytest

from bench.dataset import Question, fold_of
from bench.ranking import HybridConfig, RerankConfig
from bench.tuning import (
    FoldChoice,
    cross_fit,
    load_hybrid_configs,
    load_rerank_configs,
    study_recall,
    write_choices,
)
from bench.types import Evidence
from tests.helpers import make_chunk, make_question

# Review ids chosen so the questions land in different folds.
REVIEWS = [f"rev{i}" for i in range(40)]


def questions_by_fold() -> dict[int, str]:
    found: dict[int, str] = {}
    for review in REVIEWS:
        found.setdefault(fold_of(review), review)
    assert len(found) == 5
    return found


def test_study_recall_counts_distinct_relevant_studies() -> None:
    evidence = tuple(
        Evidence(chunk=make_chunk(f"{sid}:{i}", sid, 5), score=1.0)
        for sid, i in [("a", 0), ("a", 1), ("x", 0)]
    )
    assert study_recall(evidence, ("a", "b")) == pytest.approx(0.5)
    assert study_recall((), ("a",)) == 0.0


def test_cross_fit_never_scores_the_held_out_fold() -> None:
    reviews = questions_by_fold()
    questions = [make_question(f"q{f}", review_id=r) for f, r in reviews.items()]
    seen: dict[int, set[str]] = {}

    def evaluate(config: int, question: Question) -> float:
        seen.setdefault(config, set()).add(question.question_id)
        return 1.0

    choices = cross_fit(questions, lambda fold: [fold * 10], evaluate)
    for fold, choice in choices.items():
        assert f"q{fold}" not in seen[fold * 10]
        assert choice.n_train == 4


def test_cross_fit_picks_best_mean_and_breaks_ties_by_grid_order() -> None:
    reviews = questions_by_fold()
    questions = [make_question(f"q{f}", review_id=r) for f, r in reviews.items()]
    recall = {("good", q.question_id): 0.9 for q in questions} | {
        ("bad", q.question_id): 0.1 for q in questions
    }
    choices = cross_fit(
        questions, lambda fold: ["bad", "good"], lambda c, q: recall[(c, q.question_id)]
    )
    assert {c.config for c in choices.values()} == {"good"}
    tied = cross_fit(questions, lambda fold: ["first", "second"], lambda c, q: 0.5)
    assert {c.config for c in tied.values()} == {"first"}


def test_config_files_round_trip(tmp_path: Path) -> None:
    hybrid = {f: FoldChoice(HybridConfig(0.25 * (f % 3 + 1), 50), 0.7, 100) for f in range(5)}
    write_choices(tmp_path / "hybrid.json", "hybrid", hybrid)
    assert load_hybrid_configs(tmp_path / "hybrid.json") == {f: c.config for f, c in hybrid.items()}
    rerank = {f: FoldChoice(RerankConfig(HybridConfig(0.5, 20), 50), 0.8, 90) for f in range(5)}
    write_choices(tmp_path / "rerank.json", "hybrid_rerank", rerank)
    assert load_rerank_configs(tmp_path / "rerank.json") == {f: c.config for f, c in rerank.items()}


def test_loading_rejects_missing_folds(tmp_path: Path) -> None:
    write_choices(tmp_path / "h.json", "hybrid", {0: FoldChoice(HybridConfig(0.5, 50), 0.7, 10)})
    with pytest.raises(ValueError):
        load_hybrid_configs(tmp_path / "h.json")
