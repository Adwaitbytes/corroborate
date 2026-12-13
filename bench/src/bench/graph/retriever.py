"""Graph retriever (arm 7): question -> matched entities -> every Finding on that comparison -> chunks with paths.

No LLM at query time. The question is split by rules (bench.graph.query), each span is matched against the graph's
Treatment and Outcome entities by embedding and word overlap, SAME_AS synonym edges widen each match, and the
Findings linked to the intervention, the comparator and the outcome are intersected. All graph reads go through
the SelfGraph API, so the identical algorithm runs on HydraDB or on the in-memory control store.
"""

import re
import time
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, field, replace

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
    STUDY,
    TREATMENT,
    normalize_name,
)
from bench.graph.embed import QUERY_INSTRUCTION, Embedder, Matrix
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
# Dense fill ranks strictly below every graph hit (whose scores are at least a threshold, >= 0.5).
DENSE_FILL_WEIGHT = 0.1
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
    # Graph studies beyond this many give way to the dense fill: loose matches past the top few are mostly noise.
    max_studies: int = 8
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
        return "".join(f"_{name}" for name in off)


def config_from_json(raw: Mapping[str, object]) -> GraphConfig:
    """Strictly typed read of a GraphConfig written with dataclasses.asdict; bad keys or types raise."""

    def number(key: str) -> float:
        value = raw[key]
        if isinstance(value, bool) or not isinstance(value, int | float):
            raise ValueError(f"GraphConfig.{key} must be a number, got {value!r}")
        return float(value)

    def flag(key: str) -> bool:
        value = raw[key]
        if not isinstance(value, bool):
            raise ValueError(f"GraphConfig.{key} must be a bool, got {value!r}")
        return value

    unknown = set(raw) - set(asdict(GraphConfig()))
    if unknown:
        raise ValueError(f"unknown GraphConfig fields {sorted(unknown)}")
    return GraphConfig(
        treatment_threshold=number("treatment_threshold"),
        outcome_threshold=number("outcome_threshold"),
        max_matches=int(number("max_matches")),
        max_studies=int(number("max_studies"))
        if "max_studies" in raw
        else GraphConfig().max_studies,
        synonym_decay=number("synonym_decay"),
        traversal=flag("traversal"),
        aggregation=flag("aggregation"),
        vector_seed=flag("vector_seed"),
        abstention=flag("abstention"),
    )


def arm_name(config: GraphConfig, store: str) -> str:
    """Runner arm keys, e.g. "hydragraph", "hydragraph_traversal_off", "hydragraph_memory"."""
    return "hydragraph" + config.label() + ("_memory" if store == "memory" else "")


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
    roles: dict[str, float] = field(default_factory=dict[str, float])
    forward: bool | None = None
    matched: dict[str, Match] = field(default_factory=dict[str, Match])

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
        self.name = arm_name(self.config, store)
        self._vocab = {kind: self._load_vocab(kind) for kind in (TREATMENT, OUTCOME)}
        self._study_dates = self._load_study_dates()
        # Filled on first use and shared with with_config clones (same dict object).
        self._passages: dict[str, Matrix] = {}
        self._passage_ids = sorted(chunks)
        self._neighbor_cache: dict[
            tuple[str, tuple[str, ...], str, str],
            tuple[list[Entity], list[tuple[str, str, float]]],
        ] = {}
        self._study_cache: dict[tuple[str, str], Entity | None] = {}

    @property
    def graph(self) -> SyncSelfGraph:
        return self._graph

    def with_config(self, config: GraphConfig) -> "HydraGraphRetriever":
        """A retriever sharing this one's caches, for ablations and threshold sweeps."""
        clone = object.__new__(HydraGraphRetriever)
        clone.__dict__.update(self.__dict__)
        clone.config = config
        clone.name = arm_name(config, self.store)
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
        vectors = self._embedder.encode(names) if names else np.zeros((0, 1), dtype=np.float32)
        return _Vocab(ids, names, [tokens(n) for n in names], vectors)

    def _load_study_dates(self) -> dict[str, str]:
        dates: dict[str, str] = {}
        cursor: str | None = None
        while True:
            page = self._graph.entities.list(type=STUDY, cursor=cursor, limit=1000)
            for entity in page.items:
                dates[entity.name] = str(entity.properties.get("date", ""))
            cursor = page.next_cursor
            if cursor is None:
                return dates

    def _dense_ranking(self, question: str) -> list[tuple[str, float]]:
        """Chunks by cosine to the question, with the query instruction HippoRAG 2 uses (shared vector cache)."""
        if "vectors" not in self._passages:
            self._passages["vectors"] = self._embedder.encode(
                [self._chunks[c].text for c in self._passage_ids]
            )
        scores = (
            self._passages["vectors"] @ self._embedder.encode([QUERY_INSTRUCTION + question])[0]
        )
        return [
            (self._passage_ids[int(i)], float(scores[int(i)])) for i in np.argsort(-scores).tolist()
        ]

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
            other = relation.from_entity if relation.to_entity == entity_id else relation.to_entity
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
            self.config.treatment_threshold if kind == TREATMENT else self.config.outcome_threshold
        )
        query_tokens = tokens(span)
        lexical = np.array(
            [lexical_similarity(query_tokens, t) for t in vocab.token_sets],
            dtype=np.float32,
        )
        exact = normalize_name(span)
        lexical[[i for i, n in enumerate(vocab.names) if n == exact]] = 1.0
        if self.config.vector_seed:
            scores = np.maximum(lexical, vocab.vectors @ self._embedder.encode([span])[0])
        else:
            scores = lexical
        negated = bool(query_tokens & _NEGATION)
        mismatch = np.array([bool(t & _NEGATION) != negated for t in vocab.token_sets], dtype=bool)
        scores = np.where(mismatch, scores * NEGATION_PENALTY, scores)
        order = np.argsort(-scores)[: self.config.max_matches]
        return [
            Match(vocab.ids[int(i)], vocab.names[int(i)], float(scores[int(i)]))
            for i in order.tolist()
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
                    best[other] = Match(other, other.split(":", 1)[-1], score, via=seed.entity_id)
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
                findings, relations = self._neighbors(seed.entity_id, rel_types, "in", as_of)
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
                    elif role == "comparator" and rel is not None and hit.forward is None:
                        hit.forward = rel == COMPARED_WITH
        return hits

    def _ranked(self, hits: dict[str, _Hit]) -> list[_Hit]:
        if self.config.traversal:
            # Set intersection first: a finding on all three of intervention, comparator and outcome outranks any
            # finding that matches fewer, however strong its partial match.
            return sorted(hits.values(), key=lambda h: (-h.tier(), -h.score(), h.finding.id))
        return sorted(hits.values(), key=lambda h: (-max(h.roles.values()), h.finding.id))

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
            f"{d} (significant)" if d in _FLIP and s else d for d, s, _ in per_study.values()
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

    def _abstain(self, parsed: ParsedQuestion) -> tuple[str, ...]:
        """Which question terms the graph has no entity for, from the same matching the walk used.

        Not SelfGraph's check_answerable: on HydraDB it scans the whole namespace and took minutes per call on
        this graph (oss/FINDINGS.md #2), and this arm reaches here on every question without a full comparison.
        """
        terms = (
            (parsed.outcome, OUTCOME),
            (parsed.intervention, TREATMENT),
            (parsed.comparator, TREATMENT),
        )
        missing = ", ".join(t for t, kind in terms if t and not self.match(t, kind)) or "none"
        return (
            (
                f"Abstention check: the graph holds no finding comparing '{parsed.intervention}' with "
                f"'{parsed.comparator}' on '{parsed.outcome}'; missing terms: {missing}. "
                "The evidence may be insufficient."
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
        if self.config.vector_seed:
            evidence += self._dense_fill(question.question, evidence, budget_tokens, as_of)
        notes: tuple[str, ...] = ()
        if self.config.aggregation:
            notes += self._aggregate(parsed, exact, as_of)
        if self.config.abstention and not exact:
            notes += self._abstain(parsed)
        return Retrieval(
            evidence=evidence,
            latency_ms=(time.perf_counter() - started) * 1000,
            notes=notes,
            extra_cost_usd=0.0,
        )

    def _pack(self, ranked: Iterable[_Hit], budget: int, as_of: str | None) -> tuple[Evidence, ...]:
        """The chunk each matched finding was extracted from, in rank order, from at most max_studies studies.

        Only the finding's own chunk: these studies are full texts, so adding the rest of even one matched study
        used most of the 6,000-word budget and cut study recall from 0.95 (dense alone) to 0.79.
        """
        chosen: list[Evidence] = []
        used = 0
        seen: set[str] = set()
        graph_studies: set[str] = set()
        for hit in ranked:
            chunk = self._chunks.get(str(hit.finding.properties.get("chunk_id", "")))
            if chunk is None or chunk.chunk_id in seen or used + chunk.n_tokens > budget:
                continue
            if chunk.study_id not in graph_studies:
                if len(graph_studies) >= self.config.max_studies:
                    continue
                graph_studies.add(chunk.study_id)
            path = self._path(hit, self._study(hit.finding, as_of))
            chosen.append(Evidence(chunk=chunk, score=hit.score(), path=path))
            seen.add(chunk.chunk_id)
            used += chunk.n_tokens
        return tuple(chosen)

    def _dense_fill(
        self, question: str, taken: tuple[Evidence, ...], budget: int, as_of: str | None
    ) -> tuple[Evidence, ...]:
        """Spare budget goes to the passages nearest the question, so a sparse graph match never wastes it.

        Paths carry only the study step: these passages are context, not findings the UI should tally.
        """
        used = sum(e.chunk.n_tokens for e in taken)
        seen = {e.chunk.chunk_id for e in taken}
        filled: list[Evidence] = []
        for chunk_id, cosine in self._dense_ranking(question):
            if used >= budget:
                break
            chunk = self._chunks[chunk_id]
            date = self._study_dates.get(chunk.study_id, "")
            if chunk_id in seen or used + chunk.n_tokens > budget:
                continue
            if as_of is not None and (not date or date > as_of):
                continue
            filled.append(
                Evidence(
                    chunk=chunk,
                    score=DENSE_FILL_WEIGHT * cosine,
                    path=(f"study:{chunk.study_id} ({_year(date)})",),
                )
            )
            used += chunk.n_tokens
        return tuple(filled)


def _year(date: str) -> str:
    return date[:4] or "?"


def configs_for_ablations(base: GraphConfig) -> dict[str, GraphConfig]:
    return {
        "full": base,
        "traversal_off": replace(base, traversal=False),
        "aggregation_off": replace(base, aggregation=False),
        "vector_seed_off": replace(base, vector_seed=False),
        "abstention_off": replace(base, abstention=False),
    }


def build_retriever() -> HydraGraphRetriever:
    """Zero-arg factory for the product service: reads HYDRADB_URL and HYDRADB_TOKEN, returns "hydragraph".

    Uses the thresholds most cross-fit folds chose (results/tuning/hydragraph.json), else the defaults.
    """
    # Imported here because these modules build retrievers from this one.
    from bench.config import TUNING_DIR
    from bench.graph.arms import consensus_config, load_fold_configs
    from bench.graph.load import make_retriever

    try:
        config = consensus_config(load_fold_configs(TUNING_DIR, "hydragraph"))
    except FileNotFoundError:
        config = GraphConfig()
    return make_retriever("hydradb", config)
