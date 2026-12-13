from pathlib import Path

import pytest

from bench.llm_cache import CachedLLM, LLMRequest, LLMResponse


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
