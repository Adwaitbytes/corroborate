"""Small in-memory fixtures shared by the harness tests."""

from bench.dataset import Answer, Question, Study
from bench.types import Chunk


def make_question(
    question_id: str = "q1",
    *,
    text: str = "Is pain higher, lower, or the same when comparing drug A to placebo?",
    answer: Answer = "lower",
    relevant: tuple[str, ...] = ("s1",),
    review_id: str = "r1",
) -> Question:
    return Question(
        question_id=question_id,
        question=text,
        answer=answer,
        relevant_study_ids=relevant,
        review_id=review_id,
        review_year=2020,
        evidence_certainty="moderate",
        fulltext_required=False,
        specialty="pain",
    )


def make_study(study_id: str, content: str, *, title: str = "", date: str = "2010-01-01") -> Study:
    return Study(study_id=study_id, title=title or f"Trial {study_id}", date=date, content=content)


def make_chunk(chunk_id: str, study_id: str, words: int, *, text: str = "") -> Chunk:
    return Chunk(
        chunk_id=chunk_id,
        study_id=study_id,
        study_title=f"Trial {study_id}",
        study_date="2010-01-01",
        text=text or " ".join(["w"] * words),
        n_tokens=words,
    )
