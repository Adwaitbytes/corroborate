"""USD prices per million tokens, used to turn recorded token usage into cost."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Price:
    input_per_mtok: float
    output_per_mtok: float


# Source: Anthropic first-party API price list as published in the claude-api skill
# (model table cached 2026-11-03). Haiku 5.5's price holds for prompts up to 100K tokens,
# which every reader and extraction prompt here stays well under.
PRICES: dict[str, Price] = {
    "claude-sonnet-5-5": Price(input_per_mtok=2.00, output_per_mtok=10.00),
    "claude-haiku-5-5": Price(input_per_mtok=0.10, output_per_mtok=0.50),
}


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    price = PRICES.get(model)
    if price is None:
        raise ValueError(f"no price recorded for model {model!r}")
    return (input_tokens * price.input_per_mtok + output_tokens * price.output_per_mtok) / 1e6
