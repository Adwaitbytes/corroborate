"""Test doubles. Used only by tests; production wiring never imports this module."""

from dataclasses import dataclass, field

from bench.dataset import Answer, Question
from bench.types import Chunk, Evidence, Retrieval

from corroborate_api.core import ReaderVerdict


def evidence(
    study_id: str,
    date: str,
    text: str,
    *,
    path: tuple[str, ...] = (),
    score: float = 1.0,
    chunk: int = 0,
) -> Evidence:
    return Evidence(
        chunk=Chunk(
            chunk_id=f"{study_id}:{chunk}",
            study_id=study_id,
            study_title=f"Trial {study_id}",
            study_date=date,
            text=text,
            n_tokens=len(text.split()),
        ),
        score=score,
        path=path,
    )


@dataclass
class FakeRetriever:
    items: tuple[Evidence, ...]
    name: str = "fake"
    fail: bool = False
    seen: list[Question] = field(default_factory=list[Question])

    def retrieve(self, question: Question, budget_tokens: int) -> Retrieval:
        self.seen.append(question)
        if self.fail:
            raise ConnectionError("store down")
        return Retrieval(evidence=self.items, latency_ms=1.0, notes=("2 studies aggregated",))


@dataclass
class FakeReader:
    label: Answer = "lower"
    cost_usd: float = 0.01
    seen: list[Retrieval] = field(default_factory=list[Retrieval])

    def read(self, question: Question, retrieval: Retrieval) -> ReaderVerdict:
        self.seen.append(retrieval)
        cited = tuple(sorted({e.chunk.study_id for e in retrieval.evidence}))
        return ReaderVerdict(
            label=self.label,
            cited_study_ids=cited,
            rationale="Both trials agree.",
            cost_usd=self.cost_usd,
        )


DRAIN_PATH = (
    "intervention:retroperitoneal drainage",
    "comparator:no drainage",
    "outcome:lymphocyst formation",
    "study:S1",
    "finding:lower",
)


def sample_evidence() -> tuple[Evidence, ...]:
    return (
        evidence(
            "S2",
            "2011-04-27",
            "Patients were randomised. Lymphocyst formation occurred in 9% with drainage "
            "and 20% without drainage.",
            path=(*DRAIN_PATH[:3], "study:S2", "finding:no difference"),
            score=0.7,
        ),
        evidence(
            "S1",
            "1997-06-01",
            "We enrolled 234 women. Lymphocyst formation was lower after retroperitoneal drainage.",
            path=DRAIN_PATH,
            score=0.9,
        ),
        evidence("S1", "1997-06-01", "Follow-up lasted two years.", score=0.2, chunk=1),
    )
