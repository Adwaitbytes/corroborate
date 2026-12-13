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


class LLMBackend(Protocol):
    def complete(self, request: LLMRequest) -> LLMResponse: ...


class CachedLLM:
    """Wraps a backend; offline=True turns any cache miss into an error instead of a paid call."""

    def __init__(self, path: Path, backend: LLMBackend, *, offline: bool = False) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS responses (key TEXT PRIMARY KEY, request TEXT, response TEXT)"
        )
        self._db.commit()
        self._backend = backend
        self._offline = offline
        # One connection is shared by the runner's reader threads; the lock covers database
        # access only, so backend calls still run concurrently.
        self._lock = threading.Lock()

    def complete(self, request: LLMRequest) -> LLMResponse:
        key = request.key()
        with self._lock:
            row = self._db.execute(
                "SELECT response FROM responses WHERE key = ?", (key,)
            ).fetchone()
        if row is not None:
            stored = json.loads(row[0])
            return LLMResponse(**stored, cached=True)
        if self._offline:
            raise LookupError(f"cache miss in offline mode for request {key[:12]}")
        response = self._backend.complete(request)
        payload = {k: v for k, v in asdict(response).items() if k != "cached"}
        with self._lock:
            self._db.execute(
                "INSERT OR REPLACE INTO responses VALUES (?, ?, ?)",
                (key, json.dumps(asdict(request)), json.dumps(payload)),
            )
            self._db.commit()
        return replace(response, cached=False)


class AnthropicBackend:
    def __init__(self) -> None:
        self._client = anthropic.Anthropic()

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
