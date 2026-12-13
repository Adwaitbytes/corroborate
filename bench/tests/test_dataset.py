import csv
import hashlib
from pathlib import Path

import pytest

from bench.dataset import ChecksumMismatch, fold_of, load_medevidence

FIELDS = [
    "question_id",
    "question",
    "answer",
    "evidence_certainty",
    "fulltext_required",
    "relevant_sources",
    "original_review",
    "review_year",
    "sources",
    "source_concordance",
    "medical_specialty",
]


def write_fixture(path: Path) -> str:
    sources = (
        "{'111': {'article_id': '111', 'content': 'Trial text.', "
        "'title': 'A trial', 'date': '2007-05-01'}}"
    )
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerow(
            {
                "question_id": "0",
                "question": "Is X higher, lower, or the same when comparing A to B?",
                "answer": "no difference",
                "evidence_certainty": "high",
                "fulltext_required": "no",
                "relevant_sources": "['111']",
                "original_review": "999",
                "review_year": "2017",
                "sources": sources,
                "source_concordance": "1.0",
                "medical_specialty": "Surgery",
            }
        )
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_loads_questions_and_deduplicated_studies(tmp_path: Path) -> None:
    path = tmp_path / "medEvidence.csv"
    digest = write_fixture(path)
    data = load_medevidence(path, expected_sha256=digest)
    assert len(data.questions) == 1
    question = data.questions[0]
    assert question.answer == "no difference"
    assert question.relevant_study_ids == ("111",)
    assert question.review_year == 2017
    assert data.studies["111"].date == "2007-05-01"


def test_rejects_file_with_wrong_checksum(tmp_path: Path) -> None:
    path = tmp_path / "medEvidence.csv"
    write_fixture(path)
    with pytest.raises(ChecksumMismatch):
        load_medevidence(path, expected_sha256="0" * 64)


def test_fold_assignment_is_stable_and_grouped_by_review() -> None:
    assert fold_of("28660687") == fold_of("28660687")
    assert all(0 <= fold_of(str(review)) < 5 for review in range(200))
    folds = {fold_of(str(review)) for review in range(200)}
    assert folds == {0, 1, 2, 3, 4}
