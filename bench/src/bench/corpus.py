"""The pooled chunk corpus every retriever searches, in one deterministic order."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from bench.chunking import chunk_study
from bench.dataset import Study
from bench.types import Chunk


@dataclass(frozen=True)
class Corpus:
    chunks: tuple[Chunk, ...]
    _by_study: dict[str, tuple[Chunk, ...]] = field(repr=False)

    def chunks_of(self, study_id: str) -> tuple[Chunk, ...]:
        return self._by_study.get(study_id, ())


def build_corpus(studies: Mapping[str, Study]) -> Corpus:
    by_study = {sid: tuple(chunk_study(studies[sid])) for sid in sorted(studies)}
    chunks = tuple(chunk for sid in sorted(by_study) for chunk in by_study[sid])
    return Corpus(chunks=chunks, _by_study=by_study)
