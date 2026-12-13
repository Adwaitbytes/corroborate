from pathlib import Path

import pytest

from bench.config import READER_PROMPT_PATH
from bench.dataset import fold_of
from bench.latency_log import LatencyLog
from bench.llm_cache import CachedLLM, LLMRequest, LLMResponse
from bench.reader import Reader, ReaderPrompt
from bench.records import read_records, write_records
from bench.run import run_arm, select_questions
from bench.types import Evidence, Retrieval
from tests.helpers import make_chunk, make_question


class EchoRunBackend:
    def __init__(self) -> None:
        self.calls = 0

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.calls += 1
        label = "higher" if "Run: 1" in request.system else "lower"
        return LLMResponse(
            text=f'{{"label": "{label}", "cited_study_ids": ["s1"], "rationale": "r"}}',
            input_tokens=100,
            output_tokens=10,
        )


class StubRetriever:
    name = "stub"

    def retrieve(self, question: object, budget_tokens: int) -> Retrieval:
        evidence = (
            Evidence(chunk=make_chunk("s1:0", "s1", 5), score=1.0),
            Evidence(chunk=make_chunk("s1:1", "s1", 5), score=0.9),
            Evidence(chunk=make_chunk("s2:0", "s2", 5), score=0.8),
        )
        return Retrieval(evidence=evidence, latency_ms=2.0, extra_cost_usd=0.5)


def make_reader(tmp_path: Path, backend: EchoRunBackend, *, offline: bool = False) -> Reader:
    llm = CachedLLM(tmp_path / "llm.sqlite", backend, offline=offline)
    return Reader(
        llm,
        ReaderPrompt.load(READER_PROMPT_PATH),
        LatencyLog(tmp_path / "lat.sqlite"),
        model="claude-sonnet-5-5",
    )


def test_run_arm_produces_one_prediction_per_question_and_run(tmp_path: Path) -> None:
    questions = [make_question("q1", text="first?"), make_question("q2", text="second?")]
    backend = EchoRunBackend()
    results = run_arm(
        StubRetriever(),
        make_reader(tmp_path, backend),
        questions,
        runs=[0, 1],
        budget=100,
        concurrency=2,
    )
    assert sorted(results) == [0, 1]
    run0 = results[0]
    assert [r.prediction.question_id for r in run0] == ["q1", "q2"]
    first = run0[0].prediction
    assert first.arm == "stub" and first.run == 0 and first.label == "lower"
    assert first.retrieved_study_ids == ("s1", "s2")
    assert first.cost_usd == pytest.approx(0.5 + 100 * 2e-6 + 10 * 10e-6)
    assert first.latency_ms >= 2.0
    assert results[1][0].prediction.label == "higher"
    assert backend.calls == 4


def test_offline_replay_matches_and_fails_on_missing_entries(tmp_path: Path) -> None:
    questions = [make_question("q1")]
    run_arm(
        StubRetriever(),
        make_reader(tmp_path, EchoRunBackend()),
        questions,
        runs=[0],
        budget=100,
        concurrency=1,
    )
    offline_backend = EchoRunBackend()
    replay = run_arm(
        StubRetriever(),
        make_reader(tmp_path, offline_backend, offline=True),
        questions,
        runs=[0],
        budget=100,
        concurrency=1,
    )
    assert offline_backend.calls == 0
    assert replay[0][0].reader_cached and replay[0][0].latency_source == "recorded"
    with pytest.raises(LookupError):
        run_arm(
            StubRetriever(),
            make_reader(tmp_path, offline_backend, offline=True),
            questions,
            runs=[5],
            budget=100,
            concurrency=1,
        )


def test_records_round_trip(tmp_path: Path) -> None:
    results = run_arm(
        StubRetriever(),
        make_reader(tmp_path, EchoRunBackend()),
        [make_question()],
        runs=[0],
        budget=100,
        concurrency=1,
    )
    path = tmp_path / "out" / "run0.jsonl"
    write_records(path, results[0])
    assert read_records(path) == results[0]


def test_select_questions_filters_fold_then_limits() -> None:
    reviews = [f"rev{i}" for i in range(30)]
    questions = [make_question(f"q{i}", review_id=r) for i, r in enumerate(reviews)]
    target = fold_of("rev0")
    picked = select_questions(questions, fold=target, limit=2)
    assert len(picked) <= 2
    assert all(fold_of(q.review_id) == target for q in picked)
    assert picked[0].question_id == "q0"
    assert select_questions(questions, fold=None, limit=None) == questions
