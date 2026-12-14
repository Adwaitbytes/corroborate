import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from bench.llm_cache import BudgetExceeded, CachedLLM, LLMRequest, LLMResponse


class FakeBackend:
    def __init__(self) -> None:
        self.calls = 0

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.calls += 1
        return LLMResponse(text=f"answer-{self.calls}", input_tokens=10, output_tokens=3)


def make_request(prompt: str = "q") -> LLMRequest:
    return LLMRequest(model="m", system="s", prompt=prompt, max_tokens=16)


def test_second_identical_call_is_served_from_cache(tmp_path: Path) -> None:
    backend = FakeBackend()
    llm = CachedLLM(tmp_path / "cache.sqlite", backend)
    first = llm.complete(make_request())
    second = llm.complete(make_request())
    assert backend.calls == 1
    assert first.text == second.text == "answer-1"
    assert not first.cached and second.cached


def test_cache_survives_reopen(tmp_path: Path) -> None:
    path = tmp_path / "cache.sqlite"
    CachedLLM(path, FakeBackend()).complete(make_request())
    backend = FakeBackend()
    result = CachedLLM(path, backend).complete(make_request())
    assert backend.calls == 0 and result.text == "answer-1"


def test_different_prompts_are_cached_separately(tmp_path: Path) -> None:
    backend = FakeBackend()
    llm = CachedLLM(tmp_path / "cache.sqlite", backend)
    llm.complete(make_request("a"))
    llm.complete(make_request("b"))
    assert backend.calls == 2


def test_offline_mode_fails_loudly_on_cache_miss(tmp_path: Path) -> None:
    llm = CachedLLM(tmp_path / "cache.sqlite", FakeBackend(), offline=True)
    with pytest.raises(LookupError):
        llm.complete(make_request())


def test_concurrent_calls_from_threads_are_safe(tmp_path: Path) -> None:
    from concurrent.futures import ThreadPoolExecutor

    llm = CachedLLM(tmp_path / "cache.sqlite", FakeBackend())

    def call(i: int) -> LLMResponse:
        return llm.complete(make_request(f"p{i % 50}"))

    with ThreadPoolExecutor(max_workers=16) as pool:
        results = list(pool.map(call, range(800)))
    assert len(results) == 800


class PricedBackend:
    """Each call reports 1M input tokens of a known model, i.e. a fixed dollar amount."""

    def __init__(self) -> None:
        self.calls = 0

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.calls += 1
        return LLMResponse(text="x", input_tokens=1_000_000, output_tokens=0)


def priced_request(prompt: str) -> LLMRequest:
    # claude-haiku-5-5 input is priced at $0.10 per million tokens.
    return LLMRequest(model="claude-haiku-5-5", system="s", prompt=prompt, max_tokens=16)


def test_spend_cap_blocks_live_calls_once_reached(tmp_path: Path) -> None:
    backend = PricedBackend()
    llm = CachedLLM(tmp_path / "cache.sqlite", backend, spend_cap_usd=0.25)
    llm.complete(priced_request("a"))
    llm.complete(priced_request("b"))
    llm.complete(priced_request("c"))
    with pytest.raises(BudgetExceeded):
        llm.complete(priced_request("d"))
    assert backend.calls == 3
    assert llm.spent_usd == pytest.approx(0.30)


def test_spend_cap_counts_spend_already_in_the_cache(tmp_path: Path) -> None:
    path = tmp_path / "cache.sqlite"
    CachedLLM(path, PricedBackend()).complete(priced_request("a"))
    reopened = CachedLLM(path, PricedBackend(), spend_cap_usd=0.05)
    assert reopened.spent_usd == pytest.approx(0.10)
    with pytest.raises(BudgetExceeded):
        reopened.complete(priced_request("b"))


def test_cache_hits_are_free_even_over_the_cap(tmp_path: Path) -> None:
    path = tmp_path / "cache.sqlite"
    CachedLLM(path, PricedBackend()).complete(priced_request("a"))
    result = CachedLLM(path, PricedBackend(), spend_cap_usd=0.0).complete(priced_request("a"))
    assert result.cached


class SlowBackend:
    """Blocks inside the call so two identical requests are in flight at once."""

    def __init__(self) -> None:
        self.calls = 0
        self._lock = threading.Lock()

    def complete(self, request: LLMRequest) -> LLMResponse:
        with self._lock:
            self.calls += 1
            call = self.calls
        time.sleep(0.2)
        return LLMResponse(text=f"answer-{call}", input_tokens=1, output_tokens=1)


def test_identical_concurrent_requests_make_one_call_and_agree(tmp_path: Path) -> None:
    backend = SlowBackend()
    llm = CachedLLM(tmp_path / "cache.sqlite", backend)

    def ask(_: int) -> LLMResponse:
        return llm.complete(make_request("dup"))

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(ask, range(2)))
    assert backend.calls == 1
    assert results[0].text == results[1].text == "answer-1"
