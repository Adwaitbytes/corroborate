"""Content-addressed LLM response cache so `make eval` replays every call deterministically."""

import hashlib
import json
import sqlite3
import threading
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Protocol

import anthropic
from anthropic.types import MessageParam

from bench.pricing import cost_usd


@dataclass(frozen=True)
class LLMRequest:
    model: str
    system: str
    prompt: str
    max_tokens: int

    def key(self) -> str:
        canonical = json.dumps(asdict(self), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class LLMResponse:
    text: str
    input_tokens: int
    output_tokens: int
    cached: bool = False


class BudgetExceeded(RuntimeError):
    pass


class LLMBackend(Protocol):
    def complete(self, request: LLMRequest) -> LLMResponse: ...


class CachedLLM:
    """Wraps a backend; offline=True turns any cache miss into an error instead of a paid call.

    spend_cap_usd bounds the total recorded spend in this cache file, so a runaway run
    cannot exceed the project budget. Concurrent callers can overshoot by at most one
    call each, since the check happens before the call is made.
    """

    def __init__(
        self,
        path: Path,
        backend: LLMBackend,
        *,
        offline: bool = False,
        spend_cap_usd: float | None = None,
    ) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS responses (key TEXT PRIMARY KEY, request TEXT, response TEXT)"
        )
        self._db.commit()
        self._backend = backend
        self._offline = offline
        self._spend_cap_usd = spend_cap_usd
        # Pricing is only consulted when a cap is set, so uncapped caches accept any model.
        self._spent_usd = (
            0.0
            if spend_cap_usd is None
            else sum(
                _recorded_cost(request, response)
                for request, response in self._db.execute("SELECT request, response FROM responses")
            )
        )
        # One connection is shared by the runner's reader threads; the lock covers database
        # access only, so backend calls still run concurrently.
        self._lock = threading.Lock()
        # Identical requests in flight together (MedEvidence repeats one question) must make
        # one call; otherwise the later response silently overwrites the earlier one.
        self._key_locks: dict[str, threading.Lock] = {}

    def complete(self, request: LLMRequest) -> LLMResponse:
        key = request.key()
        with self._lock:
            key_lock = self._key_locks.setdefault(key, threading.Lock())
        with key_lock:
            return self._complete_once(request, key)

    def _complete_once(self, request: LLMRequest, key: str) -> LLMResponse:
        with self._lock:
            row = self._db.execute(
                "SELECT response FROM responses WHERE key = ?", (key,)
            ).fetchone()
        if row is not None:
            stored = json.loads(row[0])
            return LLMResponse(**stored, cached=True)
        if self._offline:
            raise LookupError(f"cache miss in offline mode for request {key[:12]}")
        with self._lock:
            if self._spend_cap_usd is not None and self._spent_usd >= self._spend_cap_usd:
                raise BudgetExceeded(
                    f"spent ${self._spent_usd:.2f} of the ${self._spend_cap_usd:.2f} cap"
                )
        response = self._backend.complete(request)
        payload = {k: v for k, v in asdict(response).items() if k != "cached"}
        with self._lock:
            if self._spend_cap_usd is not None:
                self._spent_usd += cost_usd(
                    request.model, response.input_tokens, response.output_tokens
                )
            self._db.execute(
                "INSERT INTO responses VALUES (?, ?, ?)",
                (key, json.dumps(asdict(request)), json.dumps(payload)),
            )
            self._db.commit()
        return replace(response, cached=False)

    @property
    def spent_usd(self) -> float:
        return self._spent_usd


def _recorded_cost(request_json: str, response_json: str) -> float:
    request = json.loads(request_json)
    response = json.loads(response_json)
    return cost_usd(request["model"], response["input_tokens"], response["output_tokens"])


class AnthropicBackend:
    def __init__(self) -> None:
        # The org limit is 2M input tokens/minute; the SDK backs off on 429s using retry-after.
        self._client = anthropic.Anthropic(max_retries=10)

    def complete(self, request: LLMRequest) -> LLMResponse:
        messages: list[MessageParam] = [{"role": "user", "content": request.prompt}]
        message = self._client.messages.create(
            model=request.model,
            system=request.system,
            max_tokens=request.max_tokens,
            messages=messages,
        )
        text = "".join(block.text for block in message.content if block.type == "text")
        return LLMResponse(
            text=text,
            input_tokens=message.usage.input_tokens,
            output_tokens=message.usage.output_tokens,
        )
