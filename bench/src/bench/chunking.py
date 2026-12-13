"""One chunker for every arm. Token counts are whitespace words: model-independent and frozen."""

from bench.dataset import Study
from bench.types import Chunk

DEFAULT_MAX_TOKENS = 400
DEFAULT_OVERLAP_TOKENS = 50


def count_tokens(text: str) -> int:
    return len(text.split())


def chunk_study(
    study: Study,
    *,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    overlap_tokens: int = DEFAULT_OVERLAP_TOKENS,
) -> list[Chunk]:
    if not 0 <= overlap_tokens < max_tokens:
        raise ValueError("overlap_tokens must be in [0, max_tokens)")
    words = study.content.split()
    step = max_tokens - overlap_tokens
    starts = range(0, max(len(words) - overlap_tokens, 1), step)
    chunks: list[Chunk] = []
    for index, start in enumerate(starts):
        piece = words[start : start + max_tokens]
        chunks.append(
            Chunk(
                chunk_id=f"{study.study_id}:{index}",
                study_id=study.study_id,
                study_title=study.title,
                study_date=study.date,
                text=" ".join(piece),
                n_tokens=len(piece),
            )
        )
    return chunks
