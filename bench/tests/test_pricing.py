import pytest

from bench.pricing import cost_usd


def test_sonnet_cost_uses_per_million_token_prices() -> None:
    assert cost_usd("claude-sonnet-5-5", 1_000_000, 100_000) == pytest.approx(2.0 + 1.0)


def test_haiku_cost() -> None:
    assert cost_usd("claude-haiku-5-5", 2_000_000, 1_000_000) == pytest.approx(0.2 + 0.5)


def test_unknown_model_is_rejected() -> None:
    with pytest.raises(ValueError):
        cost_usd("gpt-whatever", 1, 1)
