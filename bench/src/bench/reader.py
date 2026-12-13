"""The single frozen reader shared by every arm: prompt rendering, the LLM call and parsing."""

import json
import re
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

from dotenv import load_dotenv

from bench.config import (
    CACHE_DIR,
    ENV_PATH,
    FIRST_RUN,
    LATENCY_LOG_PATH,
    LLM_CACHE_PATH,
    PRIMARY_SYSTEM,
    READER_MAX_TOKENS,
    READER_MODEL,
    READER_PROMPT_PATH,
    SPEND_CAP_USD,
)
from bench.dataset import ANSWERS, Answer, Question
from bench.latency_log import LatencyLog
from bench.llm_cache import AnthropicBackend, CachedLLM, LLMBackend, LLMRequest, LLMResponse
from bench.pricing import cost_usd
from bench.types import Evidence, Prediction, Retrieval

LatencySource = Literal["live", "recorded", "missing"]
FALLBACK_LABEL: Answer = "insufficient data"
_SECTION = re.compile(r"^=== (SYSTEM|USER|NOTES) ===\n", re.MULTILINE)
_PLACEHOLDER = re.compile(r"\{(run|question|evidence|notes)\}")
_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


@dataclass(frozen=True)
class ReaderPrompt:
    system: str
    user: str
    notes: str

    @classmethod
    def load(cls, path: Path) -> "ReaderPrompt":
        parts = _SECTION.split(path.read_text(encoding="utf-8"))
        sections = dict(zip(parts[1::2], parts[2::2], strict=True))
        missing = {"SYSTEM", "USER", "NOTES"} - sections.keys()
        if missing:
            raise ValueError(f"{path} lacks sections {sorted(missing)}")
        return cls(system=sections["SYSTEM"], user=sections["USER"], notes=sections["NOTES"])


@dataclass(frozen=True)
class ReaderAnswer:
    label: Answer
    cited_study_ids: tuple[str, ...]
    rationale: str
    parse_ok: bool


@dataclass(frozen=True)
class ReaderResult:
    answer: ReaderAnswer
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_ms: float
    cached: bool
    latency_source: LatencySource


def _render(template: str, values: dict[str, str]) -> str:
    # One pass, so placeholder-like text inside a question or passage is never re-expanded.
    return _PLACEHOLDER.sub(lambda m: values.get(m.group(1), m.group(0)), template)


def format_evidence(evidence: Sequence[Evidence]) -> str:
    if not evidence:
        return "(no evidence passages provided)\n"
    blocks = [
        f"[{e.chunk.study_id} | {e.chunk.study_title} | {e.chunk.study_date}]\n{e.chunk.text}\n"
        for e in evidence
    ]
    return "\n".join(blocks)


def build_request(
    prompt: ReaderPrompt,
    question: Question,
    retrieval: Retrieval,
    *,
    run: int,
    model: str,
    max_tokens: int,
) -> LLMRequest:
    """The run number is part of the system prompt, so each repeated run is a distinct cache
    entry and a fresh sample from the model: this is the only source of run-to-run variance."""
    notes = ""
    if retrieval.notes:
        notes = _render(prompt.notes, {"notes": "\n".join(f"- {n}" for n in retrieval.notes)})
    user = _render(
        prompt.user,
        {
            "question": question.question,
            "evidence": format_evidence(retrieval.evidence),
            "notes": notes,
        },
    )
    return LLMRequest(
        model=model,
        system=_render(prompt.system, {"run": str(run)}),
        prompt=user,
        max_tokens=max_tokens,
    )


def _json_candidates(text: str) -> list[str]:
    candidates = [m.strip() for m in _FENCE.findall(text)]
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        candidates.append(text[start : end + 1])
    candidates.append(text.strip())
    return candidates


def _failed(text: str) -> ReaderAnswer:
    return ReaderAnswer(label=FALLBACK_LABEL, cited_study_ids=(), rationale=text, parse_ok=False)


def parse_reader_output(text: str) -> ReaderAnswer:
    for candidate in _json_candidates(text):
        try:
            payload: object = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if not isinstance(payload, dict):
            continue
        fields = cast(dict[str, object], payload)
        label = fields.get("label")
        cited = fields.get("cited_study_ids", [])
        rationale = fields.get("rationale", "")
        if not isinstance(label, str) or not isinstance(cited, list):
            return _failed(text)
        normalised = label.strip().lower()
        if normalised not in ANSWERS:
            return _failed(text)
        cited_ids = tuple(str(x).strip() for x in cast(list[object], cited))
        return ReaderAnswer(
            label=normalised,
            cited_study_ids=cited_ids,
            rationale=rationale if isinstance(rationale, str) else str(rationale),
            parse_ok=True,
        )
    return _failed(text)


class Reader:
    def __init__(
        self,
        llm: LLMBackend,
        prompt: ReaderPrompt,
        latency_log: LatencyLog,
        *,
        model: str,
        max_tokens: int = 16_000,
    ) -> None:
        self._llm = llm
        self._prompt = prompt
        self._latency_log = latency_log
        self._model = model
        self._max_tokens = max_tokens

    def read(self, question: Question, retrieval: Retrieval, run: int) -> ReaderResult:
        request = build_request(
            self._prompt,
            question,
            retrieval,
            run=run,
            model=self._model,
            max_tokens=self._max_tokens,
        )
        started = time.perf_counter()
        response = self._llm.complete(request)
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        cached = response.cached
        key = request.key()
        latency_source: LatencySource
        if not cached:
            self._latency_log.record(key, elapsed_ms)
            latency_ms, latency_source = elapsed_ms, "live"
        else:
            recorded = self._latency_log.lookup(key)
            if recorded is None:
                latency_ms, latency_source = elapsed_ms, "missing"
            else:
                latency_ms, latency_source = recorded, "recorded"
        return ReaderResult(
            answer=parse_reader_output(response.text),
            input_tokens=response.input_tokens,
            output_tokens=response.output_tokens,
            cost_usd=cost_usd(self._model, response.input_tokens, response.output_tokens),
            latency_ms=latency_ms,
            cached=cached,
            latency_source=latency_source,
        )


def to_prediction(
    question: Question, retrieval: Retrieval, result: ReaderResult, *, arm: str, run: int
) -> Prediction:
    return Prediction(
        question_id=question.question_id,
        arm=arm,
        run=run,
        label=result.answer.label,
        cited_study_ids=result.answer.cited_study_ids,
        rationale=result.answer.rationale,
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        cost_usd=result.cost_usd + retrieval.extra_cost_usd,
        latency_ms=retrieval.latency_ms + result.latency_ms,
        parse_ok=result.answer.parse_ok,
        retrieved_study_ids=tuple(dict.fromkeys(e.chunk.study_id for e in retrieval.evidence)),
    )


class PredictionReader:
    """The reader as the product API consumes it: one call in, one `Prediction` out.

    The default run is the first scored run, so a parity replay of `results/<arm>/run1.jsonl`
    hits the same cached responses.
    """

    def __init__(self, reader: Reader) -> None:
        self._reader = reader

    def read(
        self,
        question: Question,
        retrieval: Retrieval,
        *,
        arm: str = PRIMARY_SYSTEM,
        run: int = FIRST_RUN,
    ) -> Prediction:
        result = self._reader.read(question, retrieval, run)
        return to_prediction(question, retrieval, result, arm=arm, run=run)


class OfflineBackend:
    def complete(self, request: LLMRequest) -> LLMResponse:
        raise LookupError("offline mode: no backend calls allowed")


def make_backend(*, offline: bool) -> LLMBackend:
    if offline:
        return OfflineBackend()
    # The key stays in the environment; it is loaded from .env and never logged.
    load_dotenv(ENV_PATH)
    return AnthropicBackend()


def build_frozen_reader(*, offline: bool = False, cache_dir: Path = CACHE_DIR) -> Reader:
    """The reader every arm shares: frozen prompt, reader model, and the on-disk caches."""
    llm = CachedLLM(
        cache_dir / LLM_CACHE_PATH.name,
        make_backend(offline=offline),
        offline=offline,
        spend_cap_usd=SPEND_CAP_USD,
    )
    return Reader(
        llm,
        ReaderPrompt.load(READER_PROMPT_PATH),
        LatencyLog(cache_dir / LATENCY_LOG_PATH.name),
        model=READER_MODEL,
        max_tokens=READER_MAX_TOKENS,
    )


def build_reader(*, offline: bool = False, cache_dir: Path = CACHE_DIR) -> PredictionReader:
    """Zero-argument factory for the product API (`bench.reader:build_reader`)."""
    return PredictionReader(build_frozen_reader(offline=offline, cache_dir=cache_dir))
