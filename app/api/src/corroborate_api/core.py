"""Turns one free-text claim into a verdict with study-level provenance.

The retriever and reader are injected so the service never knows which store or model sits
behind them; production wires the HydraDB graph retriever, tests wire fakes.
"""

import hashlib
import re
import time
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date
from typing import Literal, Protocol, cast

from bench.dataset import ANSWERS, Answer, Question
from bench.types import Evidence, Retrieval, Retriever

# Same evidence budget as every benchmark arm, so the product answers the way the benchmark scored.
EVIDENCE_BUDGET_TOKENS = 6000
MAX_QUOTE_CHARS = 480

Effect = Literal["higher", "lower", "no difference", "uncertain effect"]
EFFECTS: tuple[Effect, ...] = ("higher", "lower", "no difference", "uncertain effect")
NodeKind = Literal["intervention", "comparator", "outcome", "study", "finding", "node"]
_NODE_KINDS: frozenset[str] = frozenset(
    {"intervention", "comparator", "outcome", "study", "finding"}
)


@dataclass(frozen=True)
class ReaderVerdict:
    label: Answer
    cited_study_ids: tuple[str, ...]
    rationale: str
    cost_usd: float


class Reader(Protocol):
    def read(self, question: Question, retrieval: Retrieval) -> ReaderVerdict: ...


@dataclass(frozen=True)
class PathNode:
    kind: NodeKind
    label: str


@dataclass(frozen=True)
class StudyEvidence:
    study_id: str
    title: str
    date: str
    quote: str
    path: tuple[PathNode, ...]
    effect: Effect | None
    cited: bool
    score: float


@dataclass(frozen=True)
class Tally:
    studies: int
    cited: int
    by_effect: dict[Effect, int]
    unreported: int


@dataclass(frozen=True)
class CheckResult:
    verdict: Answer
    abstained: bool
    abstain_reason: str | None
    rationale: str
    tally: Tally
    studies: tuple[StudyEvidence, ...]
    notes: tuple[str, ...]
    retriever: str
    latency_ms: float
    cost_usd: float


def claim_to_question(claim: str) -> Question:
    digest = hashlib.sha256(claim.encode("utf-8")).hexdigest()[:16]
    # Retrievers and readers never read `answer` (benchmark guardrail); the field is required
    # by the shared contract, so it carries the abstention label as an inert placeholder.
    return Question(
        question_id=f"claim-{digest}",
        question=claim,
        answer="insufficient data",
        relevant_study_ids=(),
        review_id="",
        review_year=0,
        evidence_certainty="",
        fulltext_required=False,
        specialty="",
    )


def filter_as_of(retrieval: Retrieval, as_of: date | None) -> Retrieval:
    if as_of is None:
        return retrieval
    cutoff = as_of.isoformat()
    # Study dates are ISO-8601 strings, so lexicographic order is chronological order.
    kept = tuple(
        e for e in retrieval.evidence if e.chunk.study_date and e.chunk.study_date <= cutoff
    )
    return replace(retrieval, evidence=kept)


def parse_path(path: Iterable[str]) -> tuple[PathNode, ...]:
    """Reads `kind:label` path elements; unknown elements become generic nodes.

    A known kind with an empty label (an entity the extractor left blank) carries no
    information, so it is dropped rather than drawn as a bare "comparator:" node.
    """
    nodes: list[PathNode] = []
    for raw in path:
        kind, sep, label = raw.partition(":")
        normalized = kind.strip().lower()
        if sep and normalized in _NODE_KINDS:
            if label.strip():
                nodes.append(PathNode(kind=cast(NodeKind, normalized), label=label.strip()))
        elif raw.strip():
            nodes.append(PathNode(kind="node", label=raw.strip()))
    return tuple(nodes)


def effect_of(nodes: Iterable[PathNode]) -> Effect | None:
    for node in nodes:
        if node.kind != "finding":
            continue
        label = node.label.lower()
        # Longest first, so "no difference" is never misread as a shorter label it contains.
        for effect in sorted(EFFECTS, key=len, reverse=True):
            if effect in label:
                return effect
    return None


_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9(\[])")
_WORD = re.compile(r"[a-z0-9]+")
_STOPWORDS = frozenset(
    "the and for with when comparing compared rate risk higher lower same than that this from "
    "are was were have has had not but into over under between versus who which what their "
    "there these those such patients people".split()
)


def _content_words(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if len(w) >= 3 and w not in _STOPWORDS}


def pick_quote(claim: str, texts: Iterable[str]) -> str:
    """Returns the single sentence that best matches the claim, verbatim from the source."""
    claim_words = _content_words(claim)
    best = ""
    best_key = (-1, False, 0)
    for text in texts:
        for sentence in _SENTENCE_SPLIT.split(text.strip()):
            sentence = sentence.strip()
            if not sentence:
                continue
            overlap = len(claim_words & _content_words(sentence))
            # Sentences with numbers usually carry the result, so they win ties.
            key = (overlap, any(ch.isdigit() for ch in sentence), -len(sentence))
            if key > best_key:
                best, best_key = sentence, key
    if len(best) <= MAX_QUOTE_CHARS:
        return best
    cut = best[:MAX_QUOTE_CHARS].rsplit(" ", 1)[0]
    return f"{cut}…"


def group_by_study(
    claim: str, evidence: Iterable[Evidence], cited: frozenset[str]
) -> tuple[StudyEvidence, ...]:
    grouped: dict[str, list[Evidence]] = {}
    for item in evidence:
        grouped.setdefault(item.chunk.study_id, []).append(item)
    studies: list[StudyEvidence] = []
    for study_id, items in grouped.items():
        items.sort(key=lambda e: e.score, reverse=True)
        top = items[0]
        with_path = next((e for e in items if e.path), None)
        nodes = parse_path(with_path.path) if with_path else ()
        studies.append(
            StudyEvidence(
                study_id=study_id,
                title=top.chunk.study_title,
                date=top.chunk.study_date,
                quote=pick_quote(claim, (e.chunk.text for e in items)),
                path=nodes,
                effect=effect_of(nodes),
                cited=study_id in cited,
                score=top.score,
            )
        )
    studies.sort(key=lambda s: (s.date or "9999", s.study_id))
    return tuple(studies)


def tally(studies: Iterable[StudyEvidence]) -> Tally:
    by_effect: dict[Effect, int] = dict.fromkeys(EFFECTS, 0)
    total = cited = unreported = 0
    for study in studies:
        total += 1
        cited += study.cited
        if study.effect is None:
            unreported += 1
        else:
            by_effect[study.effect] += 1
    return Tally(studies=total, cited=cited, by_effect=by_effect, unreported=unreported)


class ClaimChecker:
    def __init__(self, retriever: Retriever, reader: Reader) -> None:
        self._retriever = retriever
        self._reader = reader

    @property
    def retriever_name(self) -> str:
        return self._retriever.name

    def check(self, claim: str, as_of: date | None) -> CheckResult:
        started = time.perf_counter()
        question = claim_to_question(claim)
        retrieval = filter_as_of(self._retriever.retrieve(question, EVIDENCE_BUDGET_TOKENS), as_of)
        cost = retrieval.extra_cost_usd
        if not retrieval.evidence:
            reason = (
                f"No studies dated on or before {as_of.isoformat()} match this claim."
                if as_of
                else "No studies in the evidence graph match this claim."
            )
            return CheckResult(
                verdict="insufficient data",
                abstained=True,
                abstain_reason=reason,
                rationale="",
                tally=tally(()),
                studies=(),
                notes=retrieval.notes,
                retriever=self._retriever.name,
                latency_ms=(time.perf_counter() - started) * 1000,
                cost_usd=cost,
            )
        verdict = self._reader.read(question, retrieval)
        if verdict.label not in ANSWERS:
            raise ValueError(f"reader returned unknown label {verdict.label!r}")
        studies = group_by_study(claim, retrieval.evidence, frozenset(verdict.cited_study_ids))
        abstained = verdict.label == "insufficient data"
        return CheckResult(
            verdict=verdict.label,
            abstained=abstained,
            abstain_reason=(
                "The retrieved studies do not answer this comparison." if abstained else None
            ),
            rationale=verdict.rationale,
            tally=tally(studies),
            studies=studies,
            notes=retrieval.notes,
            retriever=self._retriever.name,
            latency_ms=(time.perf_counter() - started) * 1000,
            cost_usd=cost + verdict.cost_usd,
        )
