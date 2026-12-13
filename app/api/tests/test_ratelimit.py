import pytest

from corroborate_api.ratelimit import SlidingWindowLimiter


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_allows_up_to_limit_then_reports_wait() -> None:
    clock = Clock()
    limiter = SlidingWindowLimiter(2, 10, clock)
    assert limiter.acquire("a") is None
    assert limiter.acquire("a") is None
    assert limiter.acquire("a") == pytest.approx(10)
    assert limiter.acquire("b") is None
    clock.now = 10.0
    assert limiter.acquire("a") is None


def test_rejects_bad_configuration() -> None:
    with pytest.raises(ValueError):
        SlidingWindowLimiter(0, 10)
