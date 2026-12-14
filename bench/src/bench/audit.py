"""Post-hoc audit, descriptive: the as_of guarantee and the provenance guarantee, from committed files.

No API key, no LLM call, no HydraDB, no embeddings. Nothing here tunes, rescores or changes a retriever.

Temporal. The API answers "as of" a date by retrieving with the graph retriever and then keeping only
studies dated on or before that date (`corroborate_api.core.filter_as_of`); with nothing left it returns
"insufficient data" without calling the reader. The graph retriever needs HydraDB and query embeddings,
so this audit replays the studies it actually returned for each of the 284 questions (results/hydragraph,
identical in all three runs) through the API's own `ClaimChecker.check` with a counting reader. Each
question is checked at a fixed grid of cutoffs plus the day of and the day before each retrieved study's
date. Expectations are computed independently, from parsed dates rather than string order.

Provenance. Every finding in results/graph/findings.jsonl is re-checked against the chunk it names: its
quote must be a span of that chunk up to case and whitespace (the extraction-time rule, `verbatim_span`),
its study must be in the dataset, and every edge of the graph facts SelfGraph loads must end at a node
declared in the same load. SAME_AS synonym edges come from embeddings and are not audited here.

    python -m bench.audit [--results-dir results]
"""

import argparse
import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import cast

from corroborate_api.core import ClaimChecker, ReaderVerdict

from bench.chunking import chunk_study
from bench.config import DATA_PATH, RESULTS_DIR
from bench.dataset import Question, Study, load_medevidence
from bench.graph.build import build_graph
from bench.graph.extract import verbatim_span
from bench.graph.model import ChunkExtraction, read_extractions
from bench.records import read_records
from bench.types import Chunk, Evidence, Retrieval

LABEL = "post-hoc audit, descriptive"
ARM = "hydragraph"
GRID: tuple[date, ...] = tuple(date(year, 1, 1) for year in (1990, 2000, 2005, 2010, 2015, 2020))
_EXAMPLES = 20


@dataclass(frozen=True)
class TemporalAudit:
    questions: int
    retrieved_studies: int
    cutoffs_per_question_mean: float
    checks: int
    checks_without_as_of: int
    leaks: int
    wrongly_dropped: int
    abstentions: int
    abstentions_without_model_call: int
    abstention_mismatches: int
    reader_calls: int
    undated_retrieved: int
    undated_returned_without_as_of: int
    undated_returned_with_as_of: int
    unresolved_study_ids: int
    newest_study_date: str
    grid: tuple[str, ...]


@dataclass(frozen=True)
class ProvenanceAudit:
    extractions: int
    findings: int
    verbatim_exact: int
    verbatim_case_whitespace: int
    not_verbatim: tuple[str, ...]
    unknown_study: tuple[str, ...]
    unknown_chunk: tuple[str, ...]
    chunk_mismatch: tuple[str, ...]
    findings_in_graph: int
    findings_without_outcome: int
    graph_studies: int
    graph_edges: int
    unresolved_edges: int
    edges_skipped_empty_name: int
    evidence_offsets_located: int


def _parse(raw: str) -> date | None:
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


def cutoffs_for(grid: Sequence[date], dates: Iterable[str]) -> tuple[date, ...]:
    """The grid plus, for each dated study, its own date and the day before (the two sides of its boundary)."""
    cutoffs = set(grid)
    for raw in dates:
        parsed = _parse(raw)
        if parsed is not None:
            cutoffs |= {parsed, parsed - timedelta(days=1)}
    return tuple(sorted(cutoffs))


class _ReplayRetriever:
    name = f"{ARM} (replayed from committed run files)"

    def __init__(self, retrieval: Retrieval) -> None:
        self._retrieval = retrieval

    def retrieve(self, question: Question, budget_tokens: int) -> Retrieval:
        return self._retrieval


class _CountingReader:
    def __init__(self) -> None:
        self.calls = 0

    def read(self, question: Question, retrieval: Retrieval) -> ReaderVerdict:
        self.calls += 1
        return ReaderVerdict(
            label="uncertain effect", cited_study_ids=(), rationale="", cost_usd=0.0
        )


def _first_chunk(study: Study, cache: dict[str, Chunk]) -> Chunk:
    # Dates are per study, so any one of its chunks exercises the date filter the same way.
    if study.study_id not in cache:
        cache[study.study_id] = chunk_study(study)[0]
    return cache[study.study_id]


def audit_temporal(
    questions: Sequence[Question],
    retrieved: Mapping[str, tuple[str, ...]],
    studies: Mapping[str, Study],
    grid: Sequence[date],
) -> TemporalAudit:
    chunks: dict[str, Chunk] = {}
    counts = dict.fromkeys(
        (
            "retrieved",
            "cutoffs",
            "checks",
            "plain",
            "leaks",
            "dropped",
            "abstentions",
            "silent",
            "mismatches",
            "reader",
            "undated",
            "undated_plain",
            "undated_as_of",
            "unresolved",
        ),
        0,
    )
    for question in questions:
        ids = retrieved.get(question.question_id, ())
        found = [studies[s] for s in ids if s in studies]
        counts["unresolved"] += len(ids) - len(found)
        counts["retrieved"] += len(found)
        counts["undated"] += sum(1 for s in found if _parse(s.date) is None)
        evidence = tuple(
            Evidence(chunk=_first_chunk(s, chunks), score=float(len(found) - rank))
            for rank, s in enumerate(found)
        )
        reader = _CountingReader()
        checker = ClaimChecker(
            _ReplayRetriever(Retrieval(evidence=evidence, latency_ms=0.0)), reader
        )
        undated = {s.study_id for s in found if _parse(s.date) is None}

        plain = checker.check(question.question, None)
        counts["plain"] += 1
        counts["undated_plain"] += sum(1 for s in plain.studies if s.study_id in undated)

        cutoffs = cutoffs_for(grid, (s.date for s in found))
        counts["cutoffs"] += len(cutoffs)
        for cutoff in cutoffs:
            expected = {
                s.study_id for s in found if (d := _parse(s.date)) is not None and d <= cutoff
            }
            before = reader.calls
            result = checker.check(question.question, cutoff)
            called = reader.calls - before
            returned = {s.study_id for s in result.studies}
            counts["checks"] += 1
            counts["reader"] += called
            counts["leaks"] += sum(
                1
                for s in result.studies
                if (d := _parse(s.date)) is None or d > cutoff or s.study_id not in expected
            )
            counts["undated_as_of"] += len(returned & undated)
            counts["dropped"] += len(expected - returned)
            if result.abstained and called == 0:
                counts["abstentions"] += 1
                counts["silent"] += 1
            elif result.abstained:
                counts["abstentions"] += 1
            if (not expected) != (called == 0) or (not expected and not result.abstained):
                counts["mismatches"] += 1
    dates = [d for s in studies.values() if (d := _parse(s.date)) is not None]
    return TemporalAudit(
        questions=len(questions),
        retrieved_studies=counts["retrieved"],
        cutoffs_per_question_mean=round(counts["cutoffs"] / len(questions), 3)
        if questions
        else 0.0,
        checks=counts["checks"],
        checks_without_as_of=counts["plain"],
        leaks=counts["leaks"],
        wrongly_dropped=counts["dropped"],
        abstentions=counts["abstentions"],
        abstentions_without_model_call=counts["silent"],
        abstention_mismatches=counts["mismatches"],
        reader_calls=counts["reader"],
        undated_retrieved=counts["undated"],
        undated_returned_without_as_of=counts["undated_plain"],
        undated_returned_with_as_of=counts["undated_as_of"],
        unresolved_study_ids=counts["unresolved"],
        newest_study_date=max(dates).isoformat() if dates else "",
        grid=tuple(d.isoformat() for d in grid),
    )


def audit_provenance(
    studies: Mapping[str, Study], extractions: Sequence[ChunkExtraction]
) -> ProvenanceAudit:
    chunks = {c.chunk_id: c for s in studies.values() for c in chunk_study(s)}
    findings = [f for e in extractions for f in e.findings]
    exact = loose = 0
    not_verbatim: list[str] = []
    unknown_study: list[str] = []
    unknown_chunk: list[str] = []
    chunk_mismatch: list[str] = []
    for extraction in extractions:
        for finding in extraction.findings:
            if finding.study_id not in studies:
                unknown_study.append(finding.finding_id)
            if finding.chunk_id != extraction.chunk_id:
                chunk_mismatch.append(finding.finding_id)
            chunk = chunks.get(finding.chunk_id)
            if chunk is None:
                unknown_chunk.append(finding.finding_id)
                continue
            if chunk.study_id != finding.study_id:
                chunk_mismatch.append(finding.finding_id)
            if finding.quote and finding.quote in chunk.text:
                exact += 1
            if verbatim_span(finding.quote, chunk.text) is not None:
                loose += 1
            else:
                not_verbatim.append(finding.finding_id)

    facts = build_graph(dict(studies), list(extractions), None)
    edges = unresolved = located = 0
    graph_studies = sorted({f.study_id for f in facts.findings if f.study_id in studies})
    for study_id in graph_studies:
        loaded = facts.study_facts(study_id)
        declared = {(str(e["type"]), str(e["name"])) for e in loaded["entities"]}
        for relation in loaded["relations"]:
            edges += 1
            ends = (
                cast(dict[str, str], relation["from_entity"]),
                cast(dict[str, str], relation["to_entity"]),
            )
            if any((end["type"], end["name"]) not in declared for end in ends):
                unresolved += 1
            evidence = cast(list[dict[str, object]], relation["evidence"])
            located += sum(1 for e in evidence if "start_offset" in e)
    # Each finding in the graph links to up to three named nodes plus its study.
    in_graph = [f for f in facts.findings if f.study_id in studies]
    skipped = 4 * len(in_graph) - edges
    return ProvenanceAudit(
        extractions=len(extractions),
        findings=len(findings),
        verbatim_exact=exact,
        verbatim_case_whitespace=loose,
        not_verbatim=tuple(not_verbatim),
        unknown_study=tuple(unknown_study),
        unknown_chunk=tuple(unknown_chunk),
        chunk_mismatch=tuple(sorted(set(chunk_mismatch))),
        findings_in_graph=len(facts.findings),
        findings_without_outcome=len(findings) - len(facts.findings),
        graph_studies=len(graph_studies),
        graph_edges=edges,
        unresolved_edges=unresolved,
        edges_skipped_empty_name=skipped,
        evidence_offsets_located=located,
    )


def passed(temporal: TemporalAudit, provenance: ProvenanceAudit) -> bool:
    return (
        temporal.leaks == 0
        and temporal.wrongly_dropped == 0
        and temporal.abstention_mismatches == 0
        and temporal.undated_returned_with_as_of == 0
        and temporal.unresolved_study_ids == 0
        and temporal.abstentions == temporal.abstentions_without_model_call
        and not provenance.not_verbatim
        and not provenance.unknown_study
        and not provenance.unknown_chunk
        and not provenance.chunk_mismatch
        and provenance.unresolved_edges == 0
    )


def _examples(payload: dict[str, object]) -> dict[str, object]:
    """Failure lists are capped so a regression stays readable; the counts carry the full size."""
    out: dict[str, object] = {}
    for key, value in payload.items():
        if isinstance(value, tuple | list) and key != "grid":
            items = list(cast(Sequence[object], value))
            out[key] = len(items)
            if items:
                out[f"{key}_examples"] = items[:_EXAMPLES]
        else:
            out[key] = value
    return out


def to_json(temporal: TemporalAudit, provenance: ProvenanceAudit) -> str:
    payload = {
        "label": LABEL,
        "passed": passed(temporal, provenance),
        "temporal": asdict(temporal),
        "provenance": _examples(asdict(provenance)),
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def render_markdown(temporal: TemporalAudit, provenance: ProvenanceAudit) -> str:
    t, p = temporal, provenance
    verdict = "PASS" if passed(t, p) else "FAIL"
    rows = [
        ("questions", t.questions),
        ("retrieved studies replayed", t.retrieved_studies),
        ("as_of checks", t.checks),
        ("leaks", t.leaks),
        ("studies wrongly dropped", t.wrongly_dropped),
        ("abstentions", t.abstentions),
        ("abstentions without a model call", t.abstentions_without_model_call),
        ("abstention mismatches", t.abstention_mismatches),
        ("undated studies retrieved", t.undated_retrieved),
        ("unresolved retrieved study ids", t.unresolved_study_ids),
    ]
    prov = [
        ("findings", p.findings),
        ("quotes verbatim, exact", p.verbatim_exact),
        ("quotes verbatim up to case and whitespace", p.verbatim_case_whitespace),
        ("quotes not verbatim", len(p.not_verbatim)),
        ("findings with unknown study", len(p.unknown_study)),
        ("findings with unknown chunk", len(p.unknown_chunk)),
        ("findings whose chunk belongs to another study", len(p.chunk_mismatch)),
        ("findings in the graph (non-empty outcome)", p.findings_in_graph),
        ("graph edges (REPORTS, INTERVENTION, COMPARED_WITH, ON)", p.graph_edges),
        ("unresolved graph edges", p.unresolved_edges),
        ("edges not created (empty entity name)", p.edges_skipped_empty_name),
        ("edge evidence with located offsets", p.evidence_offsets_located),
    ]

    def table(pairs: Sequence[tuple[str, int]]) -> list[str]:
        return ["| check | value |", "|---|---|", *(f"| {k} | {v} |" for k, v in pairs)]

    lines = [
        "# Audit: as_of and provenance",
        "",
        f"Label: {LABEL}. Generated by `make audit` (`bench/src/bench/audit.py`) from committed files;",
        "no API key, no LLM call, no HydraDB. No retriever, reader, threshold or score was changed.",
        "",
        f"Result: **{verdict}**.",
        "",
        "## Temporal correctness (as_of)",
        "",
        f"The studies the `{ARM}` arm returned for each question (identical in all three runs) are",
        "replayed through the API's own `ClaimChecker.check`, so the date filter and the no-model-call",
        "abstention under test are the production code. HydraDB retrieval itself is not re-run.",
        f"Cutoffs: {', '.join(t.grid)}, plus the day of and the day before every retrieved study's date",
        f"(newest study {t.newest_study_date}); {t.cutoffs_per_question_mean} cutoffs per question on average.",
        "A leak is a returned study dated after the cutoff or undated. An abstention mismatch is a check",
        "where the reader was called with no dated study left, or not called with one left.",
        "",
        *table(rows),
        "",
        f"Undated studies: {t.undated_retrieved} retrieved, {t.undated_returned_with_as_of} returned under",
        f"an as_of date, {t.undated_returned_without_as_of} returned without one. The filter drops an",
        "undated study whenever as_of is set and keeps it when it is not; `bench/tests/test_audit.py`",
        "exercises that case, since every MedEvidence study used here is dated.",
        "",
        "## Provenance",
        "",
        *table(prov),
        "",
        "Findings with an empty outcome are not loaded into the graph (`build_graph`); edges to an empty",
        "intervention or comparator name are not created. SAME_AS synonym edges are built from embeddings",
        "and are not audited here.",
        "",
    ]
    return "\n".join(lines)


def load_retrieved(arm_dir: Path) -> tuple[dict[str, tuple[str, ...]], bool]:
    runs = sorted(arm_dir.glob("run*.jsonl"))
    if not runs:
        raise FileNotFoundError(f"no run files in {arm_dir}")
    per_run = [
        {r.prediction.question_id: r.prediction.retrieved_study_ids for r in read_records(path)}
        for path in runs
    ]
    return per_run[0], all(run == per_run[0] for run in per_run[1:])


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)
    results_dir = cast(Path, args.results_dir)

    benchmark = load_medevidence(DATA_PATH)
    retrieved, identical = load_retrieved(results_dir / ARM)
    if not identical:
        raise SystemExit(f"{ARM} runs retrieved different studies; the audit replays one set")
    newest = max(d for s in benchmark.studies.values() if (d := _parse(s.date)) is not None)
    grid = (*GRID, newest - timedelta(days=1), newest)
    temporal = audit_temporal(benchmark.questions, retrieved, benchmark.studies, grid)
    provenance = audit_provenance(
        benchmark.studies, read_extractions(results_dir / "graph" / "findings.jsonl")
    )
    (results_dir / "audit.json").write_text(to_json(temporal, provenance), encoding="utf-8")
    (results_dir / "AUDIT.md").write_text(render_markdown(temporal, provenance), encoding="utf-8")
    ok = passed(temporal, provenance)
    print(
        f"audit {'PASS' if ok else 'FAIL'}: {temporal.checks} as_of checks, {temporal.leaks} leaks; "
        f"{provenance.verbatim_case_whitespace}/{provenance.findings} quotes verbatim"
    )
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
