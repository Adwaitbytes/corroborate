"""Greedy evidence packing: every arm fills the same word budget the same way."""

from collections.abc import Iterable

from bench.types import Chunk, Evidence


def pack_greedy(ranked: Iterable[tuple[Chunk, float]], budget_tokens: int) -> tuple[Evidence, ...]:
    """Take chunks in rank order, skipping any that would overflow the remaining budget."""
    packed: list[Evidence] = []
    seen: set[str] = set()
    remaining = budget_tokens
    for chunk, score in ranked:
        if chunk.chunk_id in seen or chunk.n_tokens > remaining:
            continue
        packed.append(Evidence(chunk=chunk, score=score))
        seen.add(chunk.chunk_id)
        remaining -= chunk.n_tokens
    return tuple(packed)
