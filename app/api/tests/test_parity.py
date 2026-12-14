import json
import time
from dataclasses import dataclass
from pathlib import Path

import pytest
from bench.dataset import Question
from bench.types import Retrieval
from fastapi.testclient import TestClient

from corroborate_api.main import create_app
from corroborate_api.parity import ParityRunner, load_baseline
from corroborate_api.settings import Settings
from corroborate_api.wiring import Services
from tests.fakes import FakeReader, FakeRetriever, sample_evidence


def question(qid: str) -> Question:
    return Question(
        question_id=qid,
        question=f"question {qid}",
        answer="lower",
        relevant_study_ids=("S1",),
        review_id="R1",
        review_year=2020,
        evidence_certainty="low",
        fulltext_required=False,
        specialty="surgery",
    )


def write_baseline(path: Path, rows: list[dict[str, object]]) -> Path:
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


def test_parity_counts_matches_and_mismatches(tmp_path: Path) -> None:
    baseline = write_baseline(
        tmp_path / "run1.jsonl",
        [
            {"question_id": "q1", "label": "lower", "retrieved_study_ids": ["S2", "S1"]},
            {"question_id": "q2", "label": "higher", "retrieved_study_ids": ["S1", "S2"]},
            {"question_id": "q3", "label": "lower", "retrieved_study_ids": ["S9"]},
        ],
    )
    runner = ParityRunner(
        [question("q1"), question("q2"), question("q3"), question("q4")],
        baseline,
        FakeRetriever(sample_evidence()),
        FakeReader(label="lower"),
    )
    runner.start()
    runner.join(timeout=5)
    report = runner.report()
    assert report.status == "done"
    assert (report.total, report.completed) == (4, 4)
    assert report.retrieval_matches == 2
    assert report.verdict_matches == 2
    assert report.both_match == 1
    assert report.missing_from_baseline == 1
    assert [m.question_id for m in report.mismatches] == ["q2", "q3"]


def test_parity_records_failure_for_unreadable_baseline(tmp_path: Path) -> None:
    baseline = write_baseline(tmp_path / "bad.jsonl", [{"question_id": "q1", "label": "maybe"}])
    with pytest.raises(ValueError):
        load_baseline(baseline)
    runner = ParityRunner(
        [question("q1")], baseline, FakeRetriever(sample_evidence()), FakeReader()
    )
    runner.start()
    runner.join(timeout=5)
    assert runner.report().status == "failed"
    assert runner.report().failure == "ValueError"


def test_parity_endpoint_starts_once_and_reports(tmp_path: Path, settings: Settings) -> None:
    baseline = write_baseline(
        tmp_path / "run1.jsonl",
        [{"question_id": "q1", "label": "lower", "retrieved_study_ids": ["S1", "S2"]}],
    )
    runner = ParityRunner(
        [question("q1")], baseline, FakeRetriever(sample_evidence()), FakeReader()
    )
    c = TestClient(create_app(settings, Services(None, None, runner)))
    first = c.get("/api/parity").json()
    assert first["status"] in {"running", "done"}
    runner.join(timeout=5)
    done = c.get("/api/parity").json()
    assert done["status"] == "done"
    assert done["both_match"] == 1
    assert done["baseline_file"] == "run1.jsonl"
    assert str(tmp_path) not in json.dumps(done)


@dataclass
class SlowRetriever(FakeRetriever):
    delay_s: float = 0.05

    def retrieve(self, question: Question, budget_tokens: int) -> Retrieval:
        time.sleep(self.delay_s)
        return super().retrieve(question, budget_tokens)


def test_parity_endpoint_wait_holds_the_request_until_the_run_ends(
    tmp_path: Path, settings: Settings
) -> None:
    ids = ("q1", "q2", "q3")
    baseline = write_baseline(
        tmp_path / "run1.jsonl",
        [{"question_id": q, "label": "lower", "retrieved_study_ids": ["S1", "S2"]} for q in ids],
    )
    runner = ParityRunner(
        [question(q) for q in ids], baseline, SlowRetriever(sample_evidence()), FakeReader()
    )
    c = TestClient(create_app(settings, Services(None, None, runner)))
    body = c.get("/api/parity", params={"wait": 10}).json()
    assert body["status"] == "done"
    assert body["completed"] == 3
    assert body["both_match"] == 3


def test_parity_endpoint_rejects_unbounded_wait(tmp_path: Path, settings: Settings) -> None:
    baseline = write_baseline(tmp_path / "run1.jsonl", [])
    runner = ParityRunner([], baseline, FakeRetriever(sample_evidence()), FakeReader())
    c = TestClient(create_app(settings, Services(None, None, runner)))
    assert c.get("/api/parity", params={"wait": 10_000}).status_code == 422
    assert c.get("/api/parity", params={"wait": -1}).status_code == 422
