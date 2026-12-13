from pathlib import Path

import pytest

from bench.config import READER_PROMPT_PATH
from bench.latency_log import LatencyLog
from bench.llm_cache import CachedLLM, LLMRequest, LLMResponse
from bench.reader import (
    Reader,
    ReaderPrompt,
    build_request,
    format_evidence,
    parse_reader_output,
)
from bench.types import Evidence, Retrieval
from tests.helpers import make_chunk, make_question

GOOD = '{"label": "lower", "cited_study_ids": ["s1"], "rationale": "Pain fell."}'


def prompt() -> ReaderPrompt:
    return ReaderPrompt.load(READER_PROMPT_PATH)


def retrieval(*, notes: tuple[str, ...] = ()) -> Retrieval:
    chunk = make_chunk("s1:0", "s1", 3, text="pain fell sharply")
    return Retrieval(evidence=(Evidence(chunk=chunk, score=1.0),), latency_ms=5.0, notes=notes)


class ScriptedBackend:
    def __init__(self, text: str) -> None:
        self.text = text
        self.requests: list[LLMRequest] = []

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        return LLMResponse(text=self.text, input_tokens=1000, output_tokens=200)


def test_parse_plain_json() -> None:
    answer = parse_reader_output(GOOD)
    assert answer.parse_ok
    assert answer.label == "lower"
    assert answer.cited_study_ids == ("s1",)
    assert answer.rationale == "Pain fell."


def test_parse_fenced_json_with_surrounding_prose() -> None:
    text = f"Here is my answer.\n```json\n{GOOD}\n```\nThanks."
    assert parse_reader_output(text).label == "lower"


def test_parse_normalises_label_case_and_numeric_ids() -> None:
    answer = parse_reader_output('{"label": " No Difference ", "cited_study_ids": [123, "s2"]}')
    assert answer.parse_ok
    assert answer.label == "no difference"
    assert answer.cited_study_ids == ("123", "s2")
    assert answer.rationale == ""


@pytest.mark.parametrize(
    "text",
    [
        "no json here",
        '{"label": "maybe", "cited_study_ids": []}',
        '{"cited_study_ids": []}',
        '{"label": "lower", "cited_study_ids": "s1"}',
        '["lower"]',
        '{"label": "lower", ',
    ],
)
def test_unparseable_output_defaults_to_insufficient_data(text: str) -> None:
    answer = parse_reader_output(text)
    assert not answer.parse_ok
    assert answer.label == "insufficient data"
    assert answer.cited_study_ids == ()


def test_format_evidence_heads_each_passage_with_id_title_date() -> None:
    text = format_evidence(retrieval().evidence)
    assert text.startswith("[s1 | Trial s1 | 2010-01-01]\npain fell sharply")


def test_format_evidence_when_empty() -> None:
    assert "no evidence" in format_evidence(()).lower()


def test_request_has_run_nonce_and_question_but_never_the_gold_answer() -> None:
    question = make_question(answer="insufficient data", text="Is {evidence} higher?")
    request = build_request(prompt(), question, retrieval(), run=2, model="m", max_tokens=10)
    assert request.system.startswith("Run: 2\n")
    assert "Is {evidence} higher?" in request.prompt
    assert "pain fell sharply" in request.prompt
    assert "Notes from the retrieval system" not in request.prompt
    assert "{" + "notes}" not in request.prompt


def test_runs_are_distinct_cache_keys() -> None:
    q = make_question()
    keys = {
        build_request(prompt(), q, retrieval(), run=k, model="m", max_tokens=10).key()
        for k in range(3)
    }
    assert len(keys) == 3


def test_notes_block_is_included_when_present() -> None:
    request = build_request(
        prompt(),
        make_question(),
        retrieval(notes=("A beats B in 3 trials",)),
        run=0,
        model="m",
        max_tokens=10,
    )
    assert "Notes from the retrieval system" in request.prompt
    assert "- A beats B in 3 trials" in request.prompt


def test_reader_reports_tokens_cost_and_cache_state(tmp_path: Path) -> None:
    backend = ScriptedBackend(GOOD)
    llm = CachedLLM(tmp_path / "llm.sqlite", backend)
    reader = Reader(llm, prompt(), LatencyLog(tmp_path / "lat.sqlite"), model="claude-sonnet-5-5")
    first = reader.read(make_question(), retrieval(), run=0)
    second = reader.read(make_question(), retrieval(), run=0)
    assert first.answer.label == "lower" and first.answer.parse_ok
    assert (first.input_tokens, first.output_tokens) == (1000, 200)
    assert first.cost_usd == pytest.approx(1000 * 2e-6 + 200 * 10e-6)
    assert not first.cached and first.latency_source == "live"
    assert second.cached and second.latency_source == "recorded"
    assert second.latency_ms == pytest.approx(first.latency_ms)
    assert len(backend.requests) == 1


def test_reader_marks_cache_hits_without_recorded_latency(tmp_path: Path) -> None:
    llm = CachedLLM(tmp_path / "llm.sqlite", ScriptedBackend(GOOD))
    Reader(llm, prompt(), LatencyLog(tmp_path / "a.sqlite"), model="claude-sonnet-5-5").read(
        make_question(), retrieval(), run=0
    )
    replay = Reader(llm, prompt(), LatencyLog(tmp_path / "b.sqlite"), model="claude-sonnet-5-5")
    result = replay.read(make_question(), retrieval(), run=0)
    assert result.cached and result.latency_source == "missing"


def test_prompt_file_has_all_sections() -> None:
    loaded = prompt()
    assert "{run}" in loaded.system and "{question}" in loaded.user and "{notes}" in loaded.notes


def test_latency_log_is_thread_safe(tmp_path: Path) -> None:
    from concurrent.futures import ThreadPoolExecutor

    log = LatencyLog(tmp_path / "lat.sqlite")

    def touch(i: int) -> float | None:
        log.record(f"k{i % 20}", float(i))
        return log.lookup(f"k{i % 20}")

    with ThreadPoolExecutor(max_workers=16) as pool:
        assert all(v is not None for v in pool.map(touch, range(600)))


def test_prediction_reader_returns_prediction_and_ignores_gold_fields(tmp_path: Path) -> None:
    from bench.reader import PredictionReader
    from bench.types import Prediction

    llm = CachedLLM(tmp_path / "llm.sqlite", ScriptedBackend(GOOD))
    reader = PredictionReader(
        Reader(llm, prompt(), LatencyLog(tmp_path / "lat.sqlite"), model="claude-sonnet-5-5")
    )
    claim = make_question("claim-1", answer="insufficient data", relevant=(), review_id="")
    prediction = reader.read(claim, retrieval())
    assert isinstance(prediction, Prediction)
    assert (prediction.question_id, prediction.arm, prediction.run) == ("claim-1", "hydragraph", 1)
    assert prediction.label == "lower"
    assert prediction.retrieved_study_ids == ("s1",)
    assert prediction.latency_ms >= 5.0
    other = reader.read(claim, retrieval(), arm="bm25", run=2)
    assert (other.arm, other.run) == ("bm25", 2)


def test_build_reader_is_a_zero_argument_factory(tmp_path: Path) -> None:
    from bench.reader import build_reader

    reader = build_reader(offline=True, cache_dir=tmp_path)
    with pytest.raises(LookupError):
        reader.read(make_question(), retrieval())
