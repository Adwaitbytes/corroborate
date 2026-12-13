from bench.dataset import Question, fold_of
from bench.graph.recall import crossfit, study_recall
from bench.graph.retriever import GraphConfig
from bench.types import Chunk, Evidence


def _ev(study: str) -> Evidence:
    return Evidence(Chunk(f"{study}:0", study, "", "", "x", 1), 1.0)


def test_study_recall_counts_distinct_relevant_studies() -> None:
    assert study_recall([_ev("a"), _ev("a"), _ev("c")], ["a", "b"]) == 0.5
    assert study_recall([], []) == 1.0


def _q(qid: str, review: str) -> Question:
    return Question(qid, "", "higher", ("s",), review, 2020, "", False, "")


def test_crossfit_never_scores_a_fold_with_a_config_chosen_on_it() -> None:
    reviews = [f"r{i}" for i in range(40)]
    questions = [_q(f"q{i}", r) for i, r in enumerate(reviews)]
    good, bad = (
        GraphConfig(treatment_threshold=0.6),
        GraphConfig(treatment_threshold=0.8),
    )
    # "bad" is perfect on fold 0 only; "good" is perfect everywhere except fold 0.
    grid = {
        good: {
            q.question_id: 0.0 if fold_of(q.review_id) == 0 else 1.0 for q in questions
        },
        bad: {
            q.question_id: 1.0 if fold_of(q.review_id) == 0 else 0.0 for q in questions
        },
    }
    chosen, held_out = crossfit(questions, grid)
    assert chosen[0] == good
    assert all(
        held_out[q.question_id] == 0.0 for q in questions if fold_of(q.review_id) == 0
    )
