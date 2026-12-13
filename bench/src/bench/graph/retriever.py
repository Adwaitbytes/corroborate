"""Graph retriever (arm 7): question -> matched entities -> every Finding on that comparison -> chunks with paths.

No LLM at query time. The question is split by rules (bench.graph.query), each span is matched against the graph's
Treatment and Outcome entities by embedding and word overlap, SAME_AS synonym edges widen each match, and the
Findings linked to the intervention, the comparator and the outcome are intersected. All graph reads go through
the SelfGraph API, so the identical algorithm runs on HydraDB or on the in-memory control store.
"""

import re
import time
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace

import numpy as np
from selfgraph import SyncSelfGraph
from selfgraph.models import Entity

from bench.dataset import Question
from bench.graph.build import (
    COMPARED_WITH,
    INTERVENTION,
    ON,
    OUTCOME,
    REPORTS,
    SAME_AS,
    TREATMENT,
    normalize_name,
)
from bench.graph.embed import Embedder, Matrix
from bench.graph.query import ParsedQuestion, parse_question
from bench.types import Chunk, Evidence, Retrieval

_WORD = re.compile(r"[a-z0-9]+")
_STOP = frozenset(
    [
        "a",
        "an",
        "the",
        "of",
        "in",
        "on",
        "for",
        "to",
        "with",
        "and",
        "or",
        "by",
        "at",
        "vs",
        "versus",
        "from",
        "as",
        "is",
        "are",
        "be",
        "was",
        "were",
        "rate",
        "risk",
        "number",
        "incidence",
        "proportion",
        "level",
        "levels",
        "effect",
    ]
)
_NEGATION = frozenset({"no", "non", "not", "without", "none", "absence"})
NEIGHBOR_LIMIT = 2000
# "drainage" and "no drainage" are near neighbours in embedding space and in word overlap, yet opposite arms.
NEGATION_PENALTY = 0.5
_FLIP = {"higher": "lower", "lower": "higher"}


def _ui_direction(direction: str) -> str:
    """Extraction says "unclear"; the reader and UI use the benchmark's label "uncertain effect"."""
    return "uncertain effect" if direction == "unclear" else direction


@dataclass(frozen=True)
class GraphConfig:
    """Thresholds are tuned only on study-level retrieval recall over training folds (bench.graph.recall)."""

    treatment_threshold: float = 0.7
    outcome_threshold: float = 0.6
    max_matches: int = 8
    synonym_decay: float = 0.95
    traversal: bool = True
    aggregation: bool = True
    vector_seed: bool = True
    abstention: bool = True

    def label(self) -> str:
        off = [
            name
            for name, on in (
                ("traversal_off", self.traversal),
                ("aggregation_off", self.aggregation),
                ("vector_seed_off", self.vector_seed),
                ("abstention_off", self.abstention),
            )
            if not on
        ]
        return ",".join(off)


def tokens(text: str) -> frozenset[str]:
    return frozenset(w for w in _WORD.findall(text.lower()) if w not in _STOP)


def lexical_similarity(a: frozenset[str], b: frozenset[str]) -> float:
    """Dice overlap of content words; robust to word order and to the extra qualifiers questions add."""
    if not a or not b:
        return 0.0
    return 2 * len(a & b) / (len(a) + len(b))


@dataclass(frozen=True)
class Match:
    entity_id: str
    name: str
    score: float
    via: str = ""


@dataclass
class _Vocab:
    ids: list[str]
    names: list[str]
    token_sets: list[frozenset[str]]
    vectors: Matrix


@dataclass
class _Hit:
    finding: Entity
    roles: dict[str, float] = field(default_factory=dict)
    forward: bool | None = None
    matched: dict[str, Match] = field(default_factory=dict)

    def score(self) -> float:
        return sum(self.roles.values())

    def tier(self) -> int:
        return len(self.roles)


class HydraGraphRetriever:
    def __init__(
        self,
        graph: SyncSelfGraph,
        chunks: Mapping[str, Chunk],
        embedder: Embedder,
        config: GraphConfig | None = None,
        *,
        store: str = "hydradb",
    ) -> None:
        self._graph = graph
        self._chunks = chunks
        self._embedder = embedder
        self.config = config or GraphConfig()
        self.store = store
        suffix = ",".join(
            x
            for x in (self.config.label(), "store=memory" if store == "memory" else "")
            if x
        )
        self.name = f"hydragraph[{suffix}]" if suffix else "hydragraph"
        self._chunks_by_study: dict[str, list[Chunk]] = defaultdict(list)
        for chunk in chunks.values():
            self._chunks_by_study[chunk.study_id].append(chunk)
        self._vocab = {kind: self._load_vocab(kind) for kind in (TREATMENT, OUTCOME)}
        self._neighbor_cache: dict[
            tuple[str, tuple[str, ...], str, str],
            tuple[list[Entity], list[tuple[str, str, float]]],
        ] = {}
        self._study_cache: dict[tuple[str, str], Entity | None] = {}

    def with_config(self, config: GraphConfig) -> "HydraGraphRetriever":
        """A retriever sharing this one's caches, for ablations and threshold sweeps."""
        clone = object.__new__(HydraGraphRetriever)
        clone.__dict__.update(self.__dict__)
        clone.config = config
        suffix = ",".join(
            x
            for x in (config.label(), "store=memory" if self.store == "memory" else "")
            if x
        )
        clone.name = f"hydragraph[{suffix}]" if suffix else "hydragraph"
        return clone

    def _load_vocab(self, kind: str) -> _Vocab:
        ids: list[str] = []
        names: list[str] = []
        cursor: str | None = None
        while True:
            page = self._graph.entities.list(type=kind, cursor=cursor, limit=1000)
            for entity in page.items:
                ids.append(entity.id)
                names.append(entity.name)
            cursor = page.next_cursor
            if cursor is None:
                break
        vectors = (
            self._embedder.encode(names)
            if names
            else np.zeros((0, 1), dtype=np.float32)
        )
        return _Vocab(ids, names, [tokens(n) for n in names], vectors)

    def _neighbors(
        self, entity_id: str, types: tuple[str, ...], direction: str, as_of: str | None
    ) -> tuple[list[Entity], list[tuple[str, str, float]]]:
        """Memoised SelfGraph walk: (entities reached, (from, type, cosine) of relations walked)."""
        key = (entity_id, types, direction, as_of or "")
        cached = self._neighbor_cache.get(key)
        if cached is not None:
            return cached
        result = self._graph.neighbors(
            entity_id,
            direction="in" if direction == "in" else "both",
            types=list(types),
            limit=NEIGHBOR_LIMIT,
            as_of=as_of,
        )
        relations: list[tuple[str, str, float]] = []
        for relation in result.relations:
            cosine = relation.properties.get("cosine")
            other = (
                relation.from_entity
                if relation.to_entity == entity_id
                else relation.to_entity
            )
            relations.append(
                (
                    other,
                    relation.type,
                    float(cosine) if isinstance(cosine, int | float) else 1.0,
                )
            )
        value = ([n.entity for n in result.neighbors], relations)
        self._neighbor_cache[key] = value
        return value

    def match(self, span: str, kind: str) -> list[Match]:
        vocab = self._vocab[kind]
        if not span or not vocab.ids:
            return []
        threshold = (
            self.config.treatment_threshold
            if kind == TREATMENT
            else self.config.outcome_threshold
        )
        query_tokens = tokens(span)
        lexical = np.array(
            [lexical_similarity(query_tokens, t) for t in vocab.token_sets],
            dtype=np.float32,
        )
        exact = normalize_name(span)
        lexical[[i for i, n in enumerate(vocab.names) if n == exact]] = 1.0
        if self.config.vector_seed:
            scores = np.maximum(
                lexical, vocab.vectors @ self._embedder.encode([span])[0]
            )
        else:
            scores = lexical
        negated = bool(query_tokens & _NEGATION)
        mismatch = np.array(
            [bool(t & _NEGATION) != negated for t in vocab.token_sets], dtype=bool
        )
        scores = np.where(mismatch, scores * NEGATION_PENALTY, scores)
        order = np.argsort(-scores)[: self.config.max_matches]
        return [
            Match(vocab.ids[i], vocab.names[i], float(scores[i]))
            for i in order
            if scores[i] >= threshold
        ]

    def _expand(self, matches: list[Match], as_of: str | None) -> list[Match]:
        """Follow SAME_AS edges one hop so a question naming one synonym reaches findings filed under another."""
        best = {m.entity_id: m for m in matches}
        for seed in matches:
            _, relations = self._neighbors(seed.entity_id, (SAME_AS,), "both", as_of)
            for other, _, cosine in relations:
                score = seed.score * self.config.synonym_decay * cosine
                if other not in best or best[other].score < score:
                    best[other] = Match(
                        other, other.split(":", 1)[-1], score, via=seed.entity_id
                    )
        return sorted(best.values(), key=lambda m: -m.score)

    def _hits(self, parsed: ParsedQuestion, as_of: str | None) -> dict[str, _Hit]:
        roles = {
            "intervention": (
                self.match(parsed.intervention, TREATMENT),
                (INTERVENTION, COMPARED_WITH),
            ),
            "comparator": (
                self.match(parsed.comparator, TREATMENT),
                (INTERVENTION, COMPARED_WITH),
            ),
            "outcome": (self.match(parsed.outcome, OUTCOME), (ON,)),
        }
        hits: dict[str, _Hit] = {}
        for role, (matches, rel_types) in roles.items():
            seeds = self._expand(matches, as_of) if self.config.traversal else matches
            for seed in seeds:
                findings, relations = self._neighbors(
                    seed.entity_id, rel_types, "in", as_of
                )
                rel_of = {other: rel for other, rel, _ in relations}
                for finding in findings:
                    hit = hits.setdefault(finding.id, _Hit(finding))
                    if hit.roles.get(role, -1.0) >= seed.score:
                        continue
                    hit.roles[role] = seed.score
                    hit.matched[role] = seed
                    rel = rel_of.get(finding.id)
                    if role == "intervention" and rel is not None:
                        hit.forward = rel == INTERVENTION
                    elif (
                        role == "comparator" and rel is not None and hit.forward is None
                    ):
                        hit.forward = rel == COMPARED_WITH
        return hits

    def _ranked(self, hits: dict[str, _Hit]) -> list[_Hit]:
        if self.config.traversal:
            # Set intersection first: a finding on all three of intervention, comparator and outcome outranks any
            # finding that matches fewer, however strong its partial match.
            return sorted(
                hits.values(), key=lambda h: (-h.tier(), -h.score(), h.finding.id)
            )
        return sorted(
            hits.values(), key=lambda h: (-max(h.roles.values()), h.finding.id)
        )

    def _study(self, finding: Entity, as_of: str | None) -> Entity | None:
        key = (finding.id, as_of or "")
        if key not in self._study_cache:
            studies, _ = self._neighbors(finding.id, (REPORTS,), "in", as_of)
            self._study_cache[key] = studies[0] if studies else None
        return self._study_cache[key]

    def _path(self, hit: _Hit, study: Entity | None) -> tuple[str, ...]:
        """Path as "kind:label" steps (the product UI contract), oriented to the question's arms.

        The graph walk is Intervention <-[INTERVENTION]- Finding -[COMPARED_WITH]-> Comparator, Finding -[ON]->
        Outcome, Study -[REPORTS]-> Finding. A finding reported the other way round is shown swapped with its
        direction flipped, so "higher" always means the question's intervention is higher.
        """
        props = hit.finding.properties
        a, b = str(props.get("intervention", "")), str(props.get("comparator", ""))
        direction = _ui_direction(str(props.get("direction", "unclear")))
        if hit.forward is False:
            a, b = b, a
            direction = _FLIP.get(direction, direction)
        significant = props.get("significant")
        if direction in _FLIP and isinstance(significant, bool):
            direction += " (significant)" if significant else " (not significant)"
        year = str(props.get("date", ""))[:4]
        study_id = study.name if study else str(props.get("study_id", "?"))
        return (
            f"intervention:{a}",
            f"comparator:{b}",
            f"outcome:{props.get('outcome', '')}",
            f"study:{study_id} ({year})",
            f"finding:{direction}",
        )

    def _aggregate(
        self, parsed: ParsedQuestion, exact: list[_Hit], as_of: str | None
    ) -> tuple[str, ...]:
        if not exact:
            return ()
        per_study: dict[str, tuple[str, bool | None, str]] = {}
        for hit in exact:
            props = hit.finding.properties
            study_id = str(props.get("study_id", ""))
            if study_id in per_study:
                continue
            direction = str(props.get("direction", "unclear"))
            if hit.forward is False:
                direction = _FLIP.get(direction, direction)
            significant = props.get("significant")
            per_study[study_id] = (
                direction,
                significant if isinstance(significant, bool) else None,
                str(props.get("date", "")),
            )
        counts = Counter(
            f"{d} (significant)" if d in _FLIP and s else d
            for d, s, _ in per_study.values()
        )
        summary = ", ".join(f"{n} {label}" for label, n in counts.most_common())
        horizon = f" published by {as_of}" if as_of else ""
        lines = [
            (
                f"Graph aggregate: {len(per_study)} stud{'y' if len(per_study) == 1 else 'ies'}{horizon} report findings on "
                f"'{parsed.outcome}' for '{parsed.intervention}' vs '{parsed.comparator}': {summary}."
            )
        ]
        for study_id, (direction, significant, date) in sorted(
            per_study.items(), key=lambda kv: kv[1][2]
        ):
            sig = {
                True: "significant",
                False: "not significant",
                None: "significance not stated",
            }[significant]
            lines.append(f"  Study {study_id} ({date[:4]}): {direction}, {sig}")
        return tuple(lines)

    def _abstain(self, parsed: ParsedQuestion, as_of: str | None) -> tuple[str, ...]:
        terms = [
            t for t in (parsed.outcome, parsed.intervention, parsed.comparator) if t
        ]
        report = self._graph.check_answerable(" ".join(terms), terms=terms, as_of=as_of)
        missing = ", ".join(report.missing) or "none"
        return (
            (
                f"Abstention check: the graph holds no finding comparing '{parsed.intervention}' with "
                f"'{parsed.comparator}' on '{parsed.outcome}'. SelfGraph check_answerable verdict: {report.verdict}; "
                f"missing terms: {missing}. The evidence may be insufficient."
            ),
        )

    def retrieve(
        self, question: Question, budget_tokens: int, *, as_of: str | None = None
    ) -> Retrieval:
        started = time.perf_counter()
        parsed = parse_question(question.question)
        ranked = self._ranked(self._hits(parsed, as_of))
        exact = [h for h in ranked if h.tier() == 3] if self.config.traversal else []
        evidence = self._pack(ranked, budget_tokens, as_of)
        notes: tuple[str, ...] = ()
        if self.config.aggregation:
            notes += self._aggregate(parsed, exact, as_of)
        if self.config.abstention and not exact:
            notes += self._abstain(parsed, as_of)
        return Retrieval(
            evidence=evidence,
            latency_ms=(time.perf_counter() - started) * 1000,
            notes=notes,
            extra_cost_usd=0.0,
        )

    def _pack(
        self, ranked: Iterable[_Hit], budget: int, as_of: str | None
    ) -> tuple[Evidence, ...]:
        """Finding chunks in rank order, then the rest of each chosen study, until the word budget is spent."""
        chosen: list[Evidence] = []
        used = 0
        seen: set[str] = set()
        studies: list[tuple[str, float, tuple[str, ...]]] = []
        for hit in ranked:
            chunk = self._chunks.get(str(hit.finding.properties.get("chunk_id", "")))
            if chunk is None or chunk.chunk_id in seen:
                continue
            if used + chunk.n_tokens > budget:
                continue
            study = self._study(hit.finding, as_of)
            path = self._path(hit, study)
            chosen.append(Evidence(chunk=chunk, score=hit.score(), path=path))
            seen.add(chunk.chunk_id)
            used += chunk.n_tokens
            if chunk.study_id not in {s for s, _, _ in studies}:
                # Only the study step: the UI tallies "finding:" steps, and an adjacent chunk reports no finding.
                studies.append((chunk.study_id, hit.score(), path[3:4]))
        for study_id, score, path in studies:
            for chunk in self._chunks_by_study.get(study_id, []):
                if chunk.chunk_id in seen or used + chunk.n_tokens > budget:
                    continue
                chosen.append(
                    Evidence(
                        chunk=chunk,
                        score=score * 0.5,
                        path=path,
                    )
                )
                seen.add(chunk.chunk_id)
                used += chunk.n_tokens
        return tuple(chosen)


def configs_for_ablations(base: GraphConfig) -> dict[str, GraphConfig]:
    return {
        "full": base,
        "traversal_off": replace(base, traversal=False),
        "aggregation_off": replace(base, aggregation=False),
        "vector_seed_off": replace(base, vector_seed=False),
        "abstention_off": replace(base, abstention=False),
    }


def build_retriever() -> HydraGraphRetriever:
    """Zero-arg factory for the product service: reads HYDRADB_URL and HYDRADB_TOKEN, returns "hydragraph"."""
    # Imported here because bench.graph.load builds retrievers from this module.
    from bench.graph.load import make_retriever

    return make_retriever("hydradb")
