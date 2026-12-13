"""Turns extractions into SelfGraph facts: Study, Finding, Treatment and Outcome nodes plus synonym edges.

Schema (relation event_time is the study's publication date, so SelfGraph's as_of hides later studies):
    Study -[REPORTS]-> Finding
    Finding -[INTERVENTION]-> Treatment     Finding -[COMPARED_WITH]-> Treatment     Finding -[ON]-> Outcome
    Treatment -[SAME_AS]-> Treatment        Outcome -[SAME_AS]-> Outcome   (embedding cosine >= threshold)
"""

import re
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np
from selfgraph.ids import entity_id

from bench.dataset import Study
from bench.graph.embed import Embedder
from bench.graph.model import ChunkExtraction, Finding

STUDY, FINDING, TREATMENT, OUTCOME = "Study", "Finding", "Treatment", "Outcome"
REPORTS, INTERVENTION, COMPARED_WITH, ON, SAME_AS = (
    "REPORTS",
    "INTERVENTION",
    "COMPARED_WITH",
    "ON",
    "SAME_AS",
)
SYNONYM_THRESHOLD = 0.8
# Generic names ("placebo", "control") would otherwise link to hundreds of variants and turn into hubs.
MAX_SYNONYMS_PER_NAME = 10
_EDGE_PUNCT = re.compile(r"^[\s\"'.,;:()\[\]]+|[\s\"'.,;:()\[\]]+$")

FactsDict = dict[str, list[dict[str, object]]]


def normalize_name(text: str) -> str:
    return _EDGE_PUNCT.sub("", " ".join(text.lower().split()))


def finding_name(finding: Finding) -> str:
    """Slug-safe finding name: SelfGraph ids drop ':' and '#', so encode them as words to stay unique."""
    study, rest = finding.finding_id.split(":", 1)
    chunk, index = rest.split("#", 1)
    return f"{study} c{chunk} f{index}"


def evidence_for(finding: Finding, content: str) -> dict[str, object]:
    """Evidence with every field set, offsets into the study text and our chunk id as provenance.

    On HydraDB, an evidence row with any null field makes SelfGraph run a cleared-column probe
    (`MATCH (n:Evidence) WHERE n.id IN $iids AND (... IS NOT NULL)`) that slows as the store grows and hit the
    30 s query limit after ~250 studies (oss/FINDINGS.md). Confidence 1.0 records that the quote was verified
    verbatim against the chunk at extraction time.
    """
    evidence: dict[str, object] = {
        "quote": finding.quote,
        "chunk_id": finding.chunk_id,
        "confidence": 1.0,
    }
    pattern = r"\s+".join(re.escape(word) for word in finding.quote.split())
    located = re.search(pattern, content) if pattern else None
    if located is not None:
        evidence |= {
            "quote": located.group(0),
            "start_offset": located.start(),
            "end_offset": located.end(),
        }
    return evidence


@dataclass(frozen=True)
class SynonymEdge:
    kind: str
    a: str
    b: str
    cosine: float


@dataclass
class GraphFacts:
    studies: dict[str, Study]
    findings: list[Finding]
    synonyms: list[SynonymEdge] = field(default_factory=list)

    def study_facts(self, study_id: str) -> FactsDict:
        """Facts for one study, written with its text so SelfGraph stores passages and evidence quotes."""
        study = self.studies[study_id]
        entities: list[dict[str, object]] = [
            {
                "type": STUDY,
                "name": study_id,
                "properties": {"title": study.title, "date": study.date},
            }
        ]
        relations: list[dict[str, object]] = []
        seen: set[tuple[str, str]] = set()
        for finding in (f for f in self.findings if f.study_id == study_id):
            fname = finding_name(finding)
            entities.append(
                {
                    "type": FINDING,
                    "name": fname,
                    "properties": {
                        "finding_id": finding.finding_id,
                        "study_id": finding.study_id,
                        "chunk_id": finding.chunk_id,
                        "intervention": finding.intervention,
                        "comparator": finding.comparator,
                        "outcome": finding.outcome,
                        "population": finding.population,
                        "direction": finding.direction,
                        "significant": finding.significant,
                        "effect": finding.effect,
                        "n": finding.n,
                        "quote": finding.quote,
                        "date": study.date,
                    },
                }
            )
            evidence = [evidence_for(finding, study.content)]
            links = (
                (STUDY, study_id, REPORTS, FINDING, fname),
                (
                    FINDING,
                    fname,
                    INTERVENTION,
                    TREATMENT,
                    normalize_name(finding.intervention),
                ),
                (
                    FINDING,
                    fname,
                    COMPARED_WITH,
                    TREATMENT,
                    normalize_name(finding.comparator),
                ),
                (FINDING, fname, ON, OUTCOME, normalize_name(finding.outcome)),
            )
            for from_type, from_name, rel, to_type, to_name in links:
                if not to_name:
                    continue
                if to_type in (TREATMENT, OUTCOME) and (to_type, to_name) not in seen:
                    seen.add((to_type, to_name))
                    entities.append({"type": to_type, "name": to_name})
                relations.append(
                    {
                        "from_entity": {"type": from_type, "name": from_name},
                        "type": rel,
                        "to_entity": {"type": to_type, "name": to_name},
                        "event_time": study.date,
                        "evidence": evidence,
                    }
                )
        return {"entities": entities, "relations": relations}

    def synonym_facts(self) -> FactsDict:
        return {
            "entities": [],
            "relations": [
                {
                    "from_entity": entity_id(edge.kind, edge.a),
                    "type": SAME_AS,
                    "to_entity": entity_id(edge.kind, edge.b),
                    "properties": {"cosine": round(edge.cosine, 4)},
                }
                for edge in self.synonyms
            ],
        }


def link_synonyms(
    kind: str,
    names: list[str],
    embedder: Embedder,
    *,
    threshold: float = SYNONYM_THRESHOLD,
) -> list[SynonymEdge]:
    """Pairs whose embeddings reach the threshold, keeping each name's strongest links only."""
    unique = sorted(set(names))
    if len(unique) < 2:
        return []
    vectors = embedder.encode(unique)
    sims = vectors @ vectors.T
    np.fill_diagonal(sims, -1.0)
    # Names that differ only in punctuation share a SelfGraph id, and a self-loop adds nothing.
    ids = [entity_id(kind, name) for name in unique]
    chosen: dict[tuple[int, int], float] = {}
    for i in range(len(unique)):
        order = np.argsort(-sims[i])[:MAX_SYNONYMS_PER_NAME]
        for j in order:
            cosine = float(sims[i, j])
            if cosine < threshold:
                break
            if ids[i] != ids[int(j)]:
                chosen[(min(i, int(j)), max(i, int(j)))] = cosine
    return [
        SynonymEdge(kind, unique[i], unique[j], c)
        for (i, j), c in sorted(chosen.items())
    ]


def build_graph(
    studies: dict[str, Study],
    extractions: list[ChunkExtraction],
    embedder: Embedder | None,
) -> GraphFacts:
    findings = [f for e in extractions for f in e.findings if normalize_name(f.outcome)]
    facts = GraphFacts(studies=studies, findings=findings)
    if embedder is not None:
        by_kind: dict[str, list[str]] = defaultdict(list)
        for f in findings:
            by_kind[TREATMENT] += [
                n
                for n in (normalize_name(f.intervention), normalize_name(f.comparator))
                if n
            ]
            by_kind[OUTCOME].append(normalize_name(f.outcome))
        for kind in (TREATMENT, OUTCOME):
            facts.synonyms += link_synonyms(kind, by_kind[kind], embedder)
    return facts
