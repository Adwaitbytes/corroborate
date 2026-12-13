"""MedEvidence loader pinned to one revision, with checksum verification and fixed folds."""

import ast
import csv
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

HF_DATASET = "clcp/med-evidence"
HF_REVISION = "844757da1b09818b84fed23207c6764fbb08cc11"
FILE_SHA256 = "14d6d784d6b7bb9ddfc13fded85d09be6b7e029007e648285e9ead8ea647b705"
NUM_FOLDS = 5
# Changing this salt would reshuffle folds; it is frozen by the preregistration.
FOLD_SALT = "medevidence-prereg-2026-12-14"

Answer = Literal[
    "higher", "lower", "no difference", "uncertain effect", "insufficient data"
]
ANSWERS: tuple[Answer, ...] = (
    "higher",
    "lower",
    "no difference",
    "uncertain effect",
    "insufficient data",
)


class ChecksumMismatch(ValueError):
    pass


@dataclass(frozen=True)
class Study:
    study_id: str
    title: str
    date: str
    content: str


@dataclass(frozen=True)
class Question:
    question_id: str
    question: str
    answer: Answer
    relevant_study_ids: tuple[str, ...]
    review_id: str
    review_year: int
    evidence_certainty: str
    fulltext_required: bool
    specialty: str


@dataclass(frozen=True)
class MedEvidence:
    questions: tuple[Question, ...]
    studies: dict[str, Study]


def fold_of(review_id: str) -> int:
    digest = hashlib.sha256(f"{FOLD_SALT}:{review_id}".encode()).digest()
    return int.from_bytes(digest[:8], "big") % NUM_FOLDS


def _parse_answer(raw: str) -> Answer:
    if raw not in ANSWERS:
        raise ValueError(f"unknown answer label: {raw!r}")
    return cast(Answer, raw)


def load_medevidence(path: Path, *, expected_sha256: str = FILE_SHA256) -> MedEvidence:
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected_sha256:
        raise ChecksumMismatch(
            f"{path} has sha256 {actual}, expected {expected_sha256}"
        )
    csv.field_size_limit(1 << 30)
    questions: list[Question] = []
    studies: dict[str, Study] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            # The file stores Python literals, so literal_eval (never eval) parses them safely.
            sources = cast(dict[str, dict[str, str]], ast.literal_eval(row["sources"]))
            relevant = cast(list[str], ast.literal_eval(row["relevant_sources"]))
            for study_id, source in sources.items():
                studies.setdefault(
                    study_id,
                    Study(
                        study_id=study_id,
                        title=source.get("title", ""),
                        date=source.get("date", ""),
                        content=source["content"],
                    ),
                )
            questions.append(
                Question(
                    question_id=row["question_id"],
                    question=row["question"],
                    answer=_parse_answer(row["answer"]),
                    relevant_study_ids=tuple(relevant),
                    review_id=row["original_review"],
                    review_year=int(row["review_year"]),
                    evidence_certainty=row["evidence_certainty"],
                    fulltext_required=row["fulltext_required"] == "yes",
                    specialty=row["medical_specialty"],
                )
            )
    return MedEvidence(questions=tuple(questions), studies=studies)
