"""Wire format. Every response field is listed explicitly so nothing internal leaks by accident."""

import unicodedata
from datetime import date
from typing import Literal

from bench.dataset import Answer
from pydantic import BaseModel, ConfigDict, Field, field_validator

from corroborate_api.core import CheckResult, Effect, NodeKind

MIN_CLAIM_CHARS = 8
MAX_CLAIM_CHARS = 500
EARLIEST_AS_OF = date(1900, 1, 1)


class CheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    claim: str = Field(min_length=MIN_CLAIM_CHARS, max_length=MAX_CLAIM_CHARS)
    as_of: date | None = None

    @field_validator("claim")
    @classmethod
    def _no_control_characters(cls, value: str) -> str:
        if any(unicodedata.category(ch) == "Cc" and ch not in "\t\n" for ch in value):
            raise ValueError("claim must not contain control characters")
        return " ".join(value.split())

    @field_validator("as_of")
    @classmethod
    def _as_of_in_range(cls, value: date | None) -> date | None:
        if value is not None and not EARLIEST_AS_OF <= value <= date.today():
            raise ValueError("as_of must be between 1900-01-01 and today")
        return value


class PathNodeOut(BaseModel):
    kind: NodeKind
    label: str


class StudyOut(BaseModel):
    id: str
    title: str
    date: str
    quote: str
    path: list[PathNodeOut]
    effect: Effect | None
    cited: bool


class TallyOut(BaseModel):
    studies: int
    cited: int
    by_effect: dict[Effect, int]
    unreported: int


class CheckResponse(BaseModel):
    verdict: Answer
    abstained: bool
    abstain_reason: str | None
    rationale: str
    tally: TallyOut
    studies: list[StudyOut]
    notes: list[str]
    retriever: str
    as_of: date | None
    latency_ms: float
    cost_usd: float

    @classmethod
    def from_result(cls, result: CheckResult, as_of: date | None) -> "CheckResponse":
        return cls(
            verdict=result.verdict,
            abstained=result.abstained,
            abstain_reason=result.abstain_reason,
            rationale=result.rationale,
            tally=TallyOut(
                studies=result.tally.studies,
                cited=result.tally.cited,
                by_effect=result.tally.by_effect,
                unreported=result.tally.unreported,
            ),
            studies=[
                StudyOut(
                    id=s.study_id,
                    title=s.title,
                    date=s.date,
                    quote=s.quote,
                    path=[PathNodeOut(kind=n.kind, label=n.label) for n in s.path],
                    effect=s.effect,
                    cited=s.cited,
                )
                for s in result.studies
            ],
            notes=list(result.notes),
            retriever=result.retriever,
            as_of=as_of,
            latency_ms=round(result.latency_ms, 1),
            cost_usd=round(result.cost_usd, 6),
        )


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    retriever: str | None
    reader: bool
    parity: bool


class ErrorResponse(BaseModel):
    error: str
    detail: str
