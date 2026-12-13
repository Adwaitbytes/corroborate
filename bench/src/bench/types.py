"""Contracts shared by every arm, so all systems feed the reader the same shape of evidence."""

from dataclasses import dataclass, field
from typing import Protocol

from bench.dataset import Answer, Question


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    study_id: str
    study_title: str
    study_date: str
    text: str
    n_tokens: int


@dataclass(frozen=True)
class Evidence:
    chunk: Chunk
    score: float
    # Human-readable graph path that led to this chunk; empty for non-graph arms.
    path: tuple[str, ...] = ()


@dataclass(frozen=True)
class Retrieval:
    evidence: tuple[Evidence, ...]
    latency_ms: float
    # Arm-specific structured facts surfaced to the reader (e.g. aggregated findings).
    notes: tuple[str, ...] = ()
    extra_cost_usd: float = 0.0


class Retriever(Protocol):
    name: str

    def retrieve(self, question: Question, budget_tokens: int) -> Retrieval: ...


@dataclass(frozen=True)
class Prediction:
    question_id: str
    arm: str
    run: int
    label: Answer
    cited_study_ids: tuple[str, ...]
    rationale: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    latency_ms: float
    parse_ok: bool
    retrieved_study_ids: tuple[str, ...] = field(default=())
