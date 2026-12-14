"""Post-hoc analysis of the scored runs: writes `results/ANALYSIS.md` and `results/analysis.json`.

Everything here is descriptive. The trust metrics and run-to-run sd are preregistered secondaries;
the rest was specified after the primary result was known, to explain it, and is exploratory. No
LLM calls: the retrieval notes each reader saw are recovered from the reader requests stored in
the LLM cache, and extraction quality is read from `results/graph/findings.jsonl`.

python -m bench.analysis [--results-dir results] [--cache bench/.cache/llm.sqlite]
"""

import argparse
import json
import re
import sqlite3
import statistics
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from itertools import combinations
from pathlib import Path
from typing import Literal, cast

import numpy as np

from bench.chunking import chunk_study
from bench.config import (
    DATA_PATH,
    LLM_CACHE_PATH,
    PRIMARY_BASELINE,
    PRIMARY_SYSTEM,
    READER_PROMPT_PATH,
    RESULTS_DIR,
)
from bench.dataset import ANSWERS, Answer, MedEvidence, Question, load_medevidence
from bench.efficiency import SVG_PATH as EFFICIENCY_SVG_PATH
from bench.efficiency import write_efficiency
from bench.metrics import percentile, run_metrics
from bench.pricing import cost_usd
from bench.reader import ReaderPrompt, parse_reader_output
from bench.records import PredictionRecord
from bench.report import load_arm_runs
from bench.stats import cluster_bootstrap_ci, exact_mcnemar, holm_adjust, mean_sd

ArmRuns = Mapping[str, Mapping[int, list[PredictionRecord]]]
ErrorType = Literal[
    "parse failure",
    "false abstention",
    "missed abstention",
    "direction flip",
    "no difference vs uncertain",
    "missed effect",
    "spurious effect",
]
ERROR_TYPES: tuple[ErrorType, ...] = (
    "parse failure",
    "false abstention",
    "missed abstention",
    "direction flip",
    "no difference vs uncertain",
    "missed effect",
    "spurious effect",
)
TallyLabel = Answer | Literal["tie"]
ORACLE = "oracle"
CLOSED_BOOK = "closed_book"
AGGREGATION_OFF = "hydragraph_aggregation_off"
# Arms that never read retrieved evidence, or always read the gold studies, say nothing about
# retrieval quality, so the recall analysis leaves them out.
NON_RETRIEVAL_ARMS = frozenset({ORACLE, CLOSED_BOOK})
SMALL_SLICE = 30
EXAMPLE_RATIONALE_CHARS = 240
EXTRACTION_MODEL = "claude-haiku-5-5"
_RUN_LINE = re.compile(r"^Run: (\d+)\n")
_TALLY_STUDY = re.compile(
    r"^\s*Study (\S+) \((\d*)\): (higher|lower|no difference|unclear), "
    r"(significant|not significant|significance not stated)$"
)
TALLY_PREFIX = "Graph aggregate:"
ABSTENTION_PREFIX = "Abstention check:"


# ---------------------------------------------------------------------------------------------
# Retrieval notes recovered from the reader requests in the LLM cache
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class RequestLayout:
    """Fixed text around the placeholders of the frozen reader prompt."""

    question_prefix: str
    question_suffix: str
    notes_prefix: str
    notes_suffix: str

    @classmethod
    def from_prompt(cls, prompt: ReaderPrompt) -> "RequestLayout":
        before_question, after_question = prompt.user.split("{question}", 1)
        question_suffix = after_question.split("{evidence}", 1)[0]
        notes_prefix = prompt.notes.split("{notes}", 1)[0]
        # The notes block runs until the fixed text that follows it in the user template.
        notes_suffix = prompt.user.split("{notes}", 1)[1]
        return cls(
            question_prefix=before_question,
            question_suffix=question_suffix,
            notes_prefix=notes_prefix,
            notes_suffix=notes_suffix,
        )


@dataclass(frozen=True)
class ParsedRequest:
    run: int
    question: str
    notes: tuple[str, ...]


def parse_reader_request(system: str, prompt: str, layout: RequestLayout) -> ParsedRequest | None:
    """None for cache rows that are not reader calls (for example fact extraction)."""
    run_match = _RUN_LINE.match(system)
    if run_match is None or not prompt.startswith(layout.question_prefix):
        return None
    end = prompt.find(layout.question_suffix, len(layout.question_prefix))
    if end < 0:
        return None
    question = prompt[len(layout.question_prefix) : end]
    notes: tuple[str, ...] = ()
    start = prompt.rfind(layout.notes_prefix)
    if start >= 0:
        block = prompt[start + len(layout.notes_prefix) :]
        stop = block.rfind(layout.notes_suffix)
        block = block if stop < 0 else block[:stop]
        notes = tuple(line[2:] for line in block.split("\n") if line.startswith("- "))
    return ParsedRequest(run=int(run_match.group(1)), question=question, notes=notes)


CallKey = tuple[str, int, Answer, str]


def _call_key(question: str, run: int, label: Answer, rationale: str) -> CallKey:
    return (question, run, label, rationale)


def iter_cache_rows(path: Path) -> Iterator[tuple[str, str]]:
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        for row in db.execute("SELECT request, response FROM responses"):
            yield cast(tuple[str, str], row)
    finally:
        db.close()


def index_reader_notes(
    rows: Iterator[tuple[str, str]], layout: RequestLayout
) -> dict[CallKey, set[tuple[str, ...]]]:
    """(question, run, label, rationale) -> the note sets of every cached request with that answer.

    A prediction record stores the parsed answer but not the request, so the answer is the join key.
    Identical requests from different arms share one row, which is exactly what we want.
    """
    index: dict[CallKey, set[tuple[str, ...]]] = {}
    for request_json, response_json in rows:
        request = cast(dict[str, object], json.loads(request_json))
        system, prompt = request.get("system"), request.get("prompt")
        if not isinstance(system, str) or not isinstance(prompt, str):
            continue
        parsed = parse_reader_request(system, prompt, layout)
        if parsed is None:
            continue
        response = cast(dict[str, object], json.loads(response_json))
        text = response.get("text")
        if not isinstance(text, str):
            continue
        answer = parse_reader_output(text)
        key = _call_key(parsed.question, parsed.run, answer.label, answer.rationale)
        index.setdefault(key, set()).add(parsed.notes)
    return index


def notes_for(
    record: PredictionRecord, question: Question, index: Mapping[CallKey, set[tuple[str, ...]]]
) -> tuple[str, ...] | None:
    """The notes the reader saw for this record, or None if the cache cannot tell unambiguously."""
    p = record.prediction
    found = index.get(_call_key(question.question, p.run, p.label, p.rationale))
    if found is None or len(found) != 1:
        return None
    return next(iter(found))


# ---------------------------------------------------------------------------------------------
# Graph tally notes
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class TallyStudy:
    study_id: str
    year: str
    direction: str
    significance: str


def parse_tally(notes: Sequence[str]) -> list[TallyStudy] | None:
    """Per-study lines of the graph aggregate note; None when the reader saw no aggregate."""
    if not any(n.startswith(TALLY_PREFIX) for n in notes):
        return None
    studies: list[TallyStudy] = []
    for note in notes:
        match = _TALLY_STUDY.match(note)
        if match:
            studies.append(TallyStudy(*match.groups()))
    return studies


def study_label(study: TallyStudy) -> Answer:
    """Post-hoc reading of one tallied finding as a MedEvidence label.

    A significant or unqualified higher/lower keeps its direction, a non-significant one counts as
    no difference, and an unclear direction counts as an uncertain effect.
    """
    if study.direction in ("higher", "lower"):
        if study.significance == "not significant":
            return "no difference"
        return "higher" if study.direction == "higher" else "lower"
    if study.direction == "no difference":
        return "no difference"
    return "uncertain effect"


def tally_label(studies: Sequence[TallyStudy]) -> TallyLabel:
    """Plurality label across tallied studies; "tie" when two labels share the top count."""
    if not studies:
        return "tie"
    counts: Counter[Answer] = Counter(study_label(s) for s in studies)
    ranked = counts.most_common()
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        return "tie"
    return ranked[0][0]


# ---------------------------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------------------------


def by_question(records: Sequence[PredictionRecord]) -> dict[str, PredictionRecord]:
    return {r.prediction.question_id: r for r in records}


def first_run(runs: Mapping[int, list[PredictionRecord]]) -> dict[str, PredictionRecord]:
    return by_question(runs[min(runs)])


def mean_correct(
    runs: Mapping[int, list[PredictionRecord]], questions: Mapping[str, Question]
) -> dict[str, float]:
    """Per question, the share of runs that answered correctly."""
    totals: Counter[str] = Counter()
    for records in runs.values():
        for r in records:
            qid = r.prediction.question_id
            totals[qid] += int(r.prediction.label == questions[qid].answer)
    return {qid: totals[qid] / len(runs) for qid in by_question(runs[min(runs)])}


def missing_relevant(record: PredictionRecord, question: Question) -> bool:
    return not set(question.relevant_study_ids) <= set(record.prediction.retrieved_study_ids)


def classify_error(gold: Answer, predicted: Answer, parse_ok: bool) -> ErrorType:
    """Mutually exclusive error type for a wrong prediction, checked in this order."""
    if gold == predicted:
        raise ValueError("classify_error is for wrong predictions only")
    if not parse_ok:
        return "parse failure"
    if predicted == "insufficient data":
        return "false abstention"
    if gold == "insufficient data":
        return "missed abstention"
    directional = ("higher", "lower")
    if gold in directional and predicted in directional:
        return "direction flip"
    if gold in directional:
        return "missed effect"
    if predicted in directional:
        return "spurious effect"
    return "no difference vs uncertain"


def _ci(values: tuple[float, float]) -> list[float]:
    return [values[0], values[1]]


@dataclass(frozen=True)
class Paired:
    """arm minus baseline on the same questions: run 1 (preregistered protocol) and the run mean."""

    arm: str
    baseline: str
    subset: str
    n: int
    accuracy_arm: float
    accuracy_baseline: float
    delta_run1: float
    ci_run1: list[float]
    mcnemar_b: int
    mcnemar_c: int
    p_value: float
    p_holm: float | None
    delta_mean_runs: float
    ci_mean_runs: list[float]


def paired(
    arm_runs: ArmRuns,
    arm: str,
    baseline: str,
    questions: Mapping[str, Question],
    *,
    subset: str = "all",
    ids: Sequence[str] | None = None,
    resamples: int,
) -> Paired:
    a_first, b_first = first_run(arm_runs[arm]), first_run(arm_runs[baseline])
    chosen = sorted(set(a_first) & set(b_first)) if ids is None else sorted(ids)
    if not chosen:
        raise ValueError(f"no shared questions for {arm} vs {baseline} on {subset}")
    clusters = [questions[i].review_id for i in chosen]
    a_correct = [a_first[i].prediction.label == questions[i].answer for i in chosen]
    b_correct = [b_first[i].prediction.label == questions[i].answer for i in chosen]
    run1 = cluster_bootstrap_ci(
        [float(x) for x in a_correct],
        [float(x) for x in b_correct],
        clusters,
        resamples=resamples,
    )
    a_mean, b_mean = (
        mean_correct(arm_runs[arm], questions),
        mean_correct(arm_runs[baseline], questions),
    )
    pooled = cluster_bootstrap_ci(
        [a_mean[i] for i in chosen], [b_mean[i] for i in chosen], clusters, resamples=resamples
    )
    test = exact_mcnemar(a_correct, b_correct)
    return Paired(
        arm=arm,
        baseline=baseline,
        subset=subset,
        n=len(chosen),
        accuracy_arm=sum(a_mean[i] for i in chosen) / len(chosen),
        accuracy_baseline=sum(b_mean[i] for i in chosen) / len(chosen),
        delta_run1=run1.delta,
        ci_run1=_ci((run1.low, run1.high)),
        mcnemar_b=test.b,
        mcnemar_c=test.c,
        p_value=test.p_value,
        p_holm=None,
        delta_mean_runs=pooled.delta,
        ci_mean_runs=_ci((pooled.low, pooled.high)),
    )


def _with_holm(results: list[Paired]) -> list[Paired]:
    adjusted = holm_adjust([r.p_value for r in results])
    return [replace(r, p_holm=p) for r, p in zip(results, adjusted, strict=True)]


def _run_accuracy(
    runs: Mapping[int, list[PredictionRecord]], questions: Mapping[str, Question]
) -> float:
    return statistics.fmean(
        run_metrics([r.prediction for r in records], questions).accuracy
        for records in runs.values()
    )


# ---------------------------------------------------------------------------------------------
# 1. Retrieval headroom
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class RecallRow:
    arm: str
    study_recall: float
    all_relevant_share: float
    n_all_relevant: int
    accuracy_all_relevant: float | None
    n_missing_relevant: int
    accuracy_missing_relevant: float | None
    point_biserial_r: float | None


@dataclass(frozen=True)
class Headroom:
    best_baseline: str
    oracle_minus_best_baseline: Paired
    oracle_minus_primary: Paired
    best_baseline_minus_closed_book: Paired
    recall: list[RecallRow]


def _correlation(x: Sequence[float], y: Sequence[float]) -> float | None:
    if len(set(x)) < 2 or len(set(y)) < 2:
        return None
    return float(np.corrcoef(np.asarray(x, dtype=float), np.asarray(y, dtype=float))[0, 1])


def recall_row(
    arm: str, runs: Mapping[int, list[PredictionRecord]], questions: Mapping[str, Question]
) -> RecallRow:
    first = first_run(runs)
    correct = mean_correct(runs, questions)
    ids = sorted(first)
    complete = [not missing_relevant(first[i], questions[i]) for i in ids]
    recall = [
        len(set(questions[i].relevant_study_ids) & set(first[i].prediction.retrieved_study_ids))
        / len(set(questions[i].relevant_study_ids))
        for i in ids
    ]
    hit = [correct[i] for i, ok in zip(ids, complete, strict=True) if ok]
    miss = [correct[i] for i, ok in zip(ids, complete, strict=True) if not ok]
    return RecallRow(
        arm=arm,
        study_recall=statistics.fmean(recall),
        all_relevant_share=sum(complete) / len(ids),
        n_all_relevant=len(hit),
        accuracy_all_relevant=statistics.fmean(hit) if hit else None,
        n_missing_relevant=len(miss),
        accuracy_missing_relevant=statistics.fmean(miss) if miss else None,
        point_biserial_r=_correlation([float(c) for c in complete], [correct[i] for i in ids]),
    )


def best_baseline(arm_runs: ArmRuns, questions: Mapping[str, Question], primary: str) -> str:
    """Highest mean accuracy among arms that are neither ours, its ablations, nor a bound."""
    candidates = [a for a in arm_runs if a not in NON_RETRIEVAL_ARMS and not a.startswith(primary)]
    return max(candidates, key=lambda a: _run_accuracy(arm_runs[a], questions))


def headroom(
    arm_runs: ArmRuns, questions: Mapping[str, Question], primary: str, *, resamples: int
) -> Headroom:
    best = best_baseline(arm_runs, questions, primary)
    return Headroom(
        best_baseline=best,
        oracle_minus_best_baseline=paired(arm_runs, ORACLE, best, questions, resamples=resamples),
        oracle_minus_primary=paired(arm_runs, ORACLE, primary, questions, resamples=resamples),
        best_baseline_minus_closed_book=paired(
            arm_runs, best, CLOSED_BOOK, questions, resamples=resamples
        ),
        recall=[
            recall_row(arm, runs, questions)
            for arm, runs in sorted(arm_runs.items())
            if arm not in NON_RETRIEVAL_ARMS
        ],
    )


# ---------------------------------------------------------------------------------------------
# 2. Confusion matrices and the error taxonomy of discordant pairs
# ---------------------------------------------------------------------------------------------


def confusion(
    records: Sequence[PredictionRecord], questions: Mapping[str, Question]
) -> dict[str, dict[str, int]]:
    """gold label -> predicted label -> count."""
    matrix: dict[str, dict[str, int]] = {gold: {label: 0 for label in ANSWERS} for gold in ANSWERS}
    for r in records:
        matrix[questions[r.prediction.question_id].answer][r.prediction.label] += 1
    return {gold: dict(row) for gold, row in matrix.items()}


@dataclass(frozen=True)
class DiscordantCase:
    question_id: str
    gold: Answer
    primary_label: Answer
    baseline_label: Answer
    winner: str
    loser_error: ErrorType
    loser_missing_relevant: bool
    winner_missing_relevant: bool
    tally_present: bool
    tally_label: TallyLabel | None
    tally_contradicts_gold: bool
    abstention_note: bool


@dataclass(frozen=True)
class Example:
    question_id: str
    question: str
    gold: Answer
    primary_label: Answer
    baseline_label: Answer
    loser_error: ErrorType
    graph_note: str | None
    primary_rationale: str
    why_chosen: str


@dataclass(frozen=True)
class Taxonomy:
    primary: str
    baseline: str
    run: int
    primary_wins: int
    baseline_wins: int
    notes_recovered: int
    loser_errors: dict[str, dict[str, int]]
    flags: dict[str, dict[str, int]]
    cases: list[DiscordantCase]
    examples: list[Example]
    all_errors: dict[str, dict[str, int]]


def _graph_note_flags(
    notes: tuple[str, ...] | None, gold: Answer
) -> tuple[bool, TallyLabel | None, bool, bool]:
    if notes is None:
        return False, None, False, False
    studies = parse_tally(notes)
    label = None if studies is None else tally_label(studies)
    contradicts = label is not None and label != gold
    abstained = any(n.startswith(ABSTENTION_PREFIX) for n in notes)
    return studies is not None, label, contradicts, abstained


def error_counts(
    records: Sequence[PredictionRecord], questions: Mapping[str, Question]
) -> dict[str, int]:
    counts: dict[str, int] = {error: 0 for error in ERROR_TYPES}
    for r in records:
        gold = questions[r.prediction.question_id].answer
        if r.prediction.label != gold:
            counts[classify_error(gold, r.prediction.label, r.prediction.parse_ok)] += 1
    return dict(counts)


def _truncate(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3].rstrip() + "..."


def _pick_examples(
    cases: Sequence[DiscordantCase],
    primary_first: Mapping[str, PredictionRecord],
    questions: Mapping[str, Question],
    notes: Mapping[str, tuple[str, ...] | None],
    primary: str,
) -> list[Example]:
    """Deterministic, not cherry-picked: lowest question id within each named group."""
    ordered = sorted(cases, key=lambda c: int(c.question_id) if c.question_id.isdigit() else 0)
    losses = [c for c in ordered if c.winner != primary]
    wins = [c for c in ordered if c.winner == primary]
    chosen: list[tuple[DiscordantCase, str]] = []
    for error, _ in Counter(c.loser_error for c in losses).most_common(2):
        case = next(c for c in losses if c.loser_error == error)
        chosen.append((case, f"lowest question id among {primary} losses of type '{error}'"))
    tally_case = next(
        (c for c in losses if c.tally_contradicts_gold and all(c is not x for x, _ in chosen)),
        None,
    )
    if tally_case is not None:
        chosen.append(
            (
                tally_case,
                f"lowest question id among {primary} losses where the tally contradicts gold",
            )
        )
    if wins:
        chosen.append((wins[0], f"lowest question id among {primary} wins"))
    examples: list[Example] = []
    for case, why in chosen:
        question = questions[case.question_id]
        seen = notes.get(case.question_id)
        graph_note = (
            next((n for n in seen if n.startswith((TALLY_PREFIX, ABSTENTION_PREFIX))), None)
            if seen
            else None
        )
        examples.append(
            Example(
                question_id=case.question_id,
                question=question.question,
                gold=case.gold,
                primary_label=case.primary_label,
                baseline_label=case.baseline_label,
                loser_error=case.loser_error,
                graph_note=graph_note,
                primary_rationale=_truncate(
                    primary_first[case.question_id].prediction.rationale, EXAMPLE_RATIONALE_CHARS
                ),
                why_chosen=why,
            )
        )
    return examples


def taxonomy(
    arm_runs: ArmRuns,
    questions: Mapping[str, Question],
    notes: Mapping[str, tuple[str, ...] | None],
    *,
    primary: str,
    baseline: str,
    error_arms: Sequence[str],
) -> Taxonomy:
    a_first, b_first = first_run(arm_runs[primary]), first_run(arm_runs[baseline])
    cases: list[DiscordantCase] = []
    for qid in sorted(set(a_first) & set(b_first)):
        a, b, gold = a_first[qid], b_first[qid], questions[qid].answer
        a_ok, b_ok = a.prediction.label == gold, b.prediction.label == gold
        if a_ok == b_ok:
            continue
        winner, loser = (a, b) if a_ok else (b, a)
        present, label, contradicts, abstained = _graph_note_flags(notes.get(qid), gold)
        cases.append(
            DiscordantCase(
                question_id=qid,
                gold=gold,
                primary_label=a.prediction.label,
                baseline_label=b.prediction.label,
                winner=primary if a_ok else baseline,
                loser_error=classify_error(gold, loser.prediction.label, loser.prediction.parse_ok),
                loser_missing_relevant=missing_relevant(loser, questions[qid]),
                winner_missing_relevant=missing_relevant(winner, questions[qid]),
                tally_present=present,
                tally_label=label,
                tally_contradicts_gold=contradicts,
                abstention_note=abstained,
            )
        )
    loser_errors: dict[str, dict[str, int]] = {}
    flags: dict[str, dict[str, int]] = {}
    for winner in (primary, baseline):
        group = [c for c in cases if c.winner == winner]
        counts: dict[str, int] = {error: 0 for error in ERROR_TYPES}
        counts.update(Counter(c.loser_error for c in group))
        loser_errors[winner] = dict(counts)
        flags[winner] = {
            "loser missing a relevant study": sum(c.loser_missing_relevant for c in group),
            "winner missing a relevant study": sum(c.winner_missing_relevant for c in group),
            "graph tally shown": sum(c.tally_present for c in group),
            "graph tally contradicts gold": sum(c.tally_contradicts_gold for c in group),
            "abstention note shown": sum(c.abstention_note for c in group),
        }
    return Taxonomy(
        primary=primary,
        baseline=baseline,
        run=min(arm_runs[primary]),
        primary_wins=sum(c.winner == primary for c in cases),
        baseline_wins=sum(c.winner == baseline for c in cases),
        notes_recovered=sum(notes.get(c.question_id) is not None for c in cases),
        loser_errors=loser_errors,
        flags=flags,
        cases=cases,
        examples=_pick_examples(cases, a_first, questions, notes, primary),
        all_errors={
            arm: error_counts(arm_runs[arm][min(arm_runs[arm])], questions)
            for arm in error_arms
            if arm in arm_runs
        },
    )


# ---------------------------------------------------------------------------------------------
# 3. The aggregation tally and extraction quality
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class TallyAnalysis:
    questions: int
    notes_recovered: int
    with_tally: int
    with_abstention_note: int
    tally_vs_gold: dict[str, dict[str, int]]
    tally_agrees_with_gold: int
    reader_matches_tally: int
    tally_contradicts_gold: int
    primary_wrong_when_tally_contradicts: int
    ablation_wrong_when_tally_contradicts: int | None
    tally_study_precision: float | None
    tally_study_recall: float | None
    primary_vs_aggregation_off_with_tally: Paired | None
    identical_without_tally: bool | None


def tally_analysis(
    arm_runs: ArmRuns,
    questions: Mapping[str, Question],
    notes: Mapping[str, tuple[str, ...] | None],
    *,
    primary: str,
    resamples: int,
) -> TallyAnalysis:
    first = first_run(arm_runs[primary])
    ablation = first_run(arm_runs[AGGREGATION_OFF]) if AGGREGATION_OFF in arm_runs else None
    tallies: dict[str, list[TallyStudy]] = {}
    abstention = 0
    for qid in first:
        seen = notes.get(qid)
        if seen is None:
            continue
        abstention += any(n.startswith(ABSTENTION_PREFIX) for n in seen)
        studies = parse_tally(seen)
        if studies is not None:
            tallies[qid] = studies
    vs_gold: dict[str, dict[str, int]] = {
        gold: {label: 0 for label in (*ANSWERS, "tie")} for gold in ANSWERS
    }
    agree = follows = contradicts = primary_wrong = 0
    ablation_wrong = 0
    precisions: list[float] = []
    recalls: list[float] = []
    for qid, studies in tallies.items():
        gold = questions[qid].answer
        label = tally_label(studies)
        vs_gold[gold][label] += 1
        agree += label == gold
        follows += first[qid].prediction.label == label
        if label != gold:
            contradicts += 1
            primary_wrong += first[qid].prediction.label != gold
            if ablation is not None:
                ablation_wrong += ablation[qid].prediction.label != gold
        relevant = set(questions[qid].relevant_study_ids)
        tallied = {s.study_id for s in studies}
        if tallied:
            precisions.append(len(tallied & relevant) / len(tallied))
        recalls.append(len(tallied & relevant) / len(relevant))
    comparison: Paired | None = None
    identical: bool | None = None
    if AGGREGATION_OFF in arm_runs and tallies:
        comparison = paired(
            arm_runs,
            primary,
            AGGREGATION_OFF,
            questions,
            subset="questions with a graph tally",
            ids=sorted(tallies),
            resamples=resamples,
        )
        # Without a tally both arms send byte-identical requests, so their answers must match.
        identical = all(
            by_question(arm_runs[primary][run])[qid].prediction.label
            == by_question(arm_runs[AGGREGATION_OFF][run])[qid].prediction.label
            for run in arm_runs[primary]
            if run in arm_runs[AGGREGATION_OFF]
            for qid in first
            if qid not in tallies and notes.get(qid) is not None
        )
    return TallyAnalysis(
        questions=len(first),
        notes_recovered=sum(notes.get(q) is not None for q in first),
        with_tally=len(tallies),
        with_abstention_note=abstention,
        tally_vs_gold={gold: dict(row) for gold, row in vs_gold.items()},
        tally_agrees_with_gold=agree,
        reader_matches_tally=follows,
        tally_contradicts_gold=contradicts,
        primary_wrong_when_tally_contradicts=primary_wrong,
        ablation_wrong_when_tally_contradicts=ablation_wrong if ablation is not None else None,
        tally_study_precision=statistics.fmean(precisions) if precisions else None,
        tally_study_recall=statistics.fmean(recalls) if recalls else None,
        primary_vs_aggregation_off_with_tally=comparison,
        identical_without_tally=identical,
    )


@dataclass(frozen=True)
class ExtractionQuality:
    chunks: int
    chunks_parsed: int
    chunks_with_findings: int
    findings: int
    findings_per_chunk: float
    studies: int
    studies_with_findings: int
    findings_per_study_mean: float
    findings_per_study_median: float
    quotes_dropped_not_verbatim: int
    quotes_kept_verbatim_checked: int
    quote_verbatim_rate: float
    directions: dict[str, int]
    significance_stated_share: float
    relevant_studies_with_findings_share: float
    ingest_input_tokens: int
    ingest_output_tokens: int
    ingest_cost_usd: float
    ingest_cost_per_question_usd: float


def _normalise(text: str) -> str:
    return " ".join(text.lower().split())


def extraction_quality(findings_path: Path, data: MedEvidence) -> ExtractionQuality:
    rows = [
        cast(dict[str, object], json.loads(line))
        for line in findings_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    chunk_text = {
        c.chunk_id: _normalise(c.text) for s in data.studies.values() for c in chunk_study(s)
    }
    per_study: Counter[str] = Counter()
    directions: Counter[str] = Counter()
    findings = verbatim = significance = dropped = parsed = with_findings = 0
    tokens_in = tokens_out = 0
    for row in rows:
        parsed += row.get("parse_ok") is True
        dropped += cast(int, row.get("dropped_quotes") or 0)
        tokens_in += cast(int, row.get("input_tokens") or 0)
        tokens_out += cast(int, row.get("output_tokens") or 0)
        items = cast(list[dict[str, object]], row.get("findings") or [])
        with_findings += bool(items)
        for finding in items:
            findings += 1
            per_study[str(finding.get("study_id", ""))] += 1
            directions[str(finding.get("direction", ""))] += 1
            significance += isinstance(finding.get("significant"), bool)
            quote = _normalise(str(finding.get("quote", "")))
            verbatim += bool(quote) and quote in chunk_text.get(
                str(finding.get("chunk_id", "")), ""
            )
    counts = [per_study.get(s, 0) for s in data.studies]
    relevant = {s for q in data.questions for s in q.relevant_study_ids}
    ingest = cost_usd(EXTRACTION_MODEL, tokens_in, tokens_out)
    return ExtractionQuality(
        chunks=len(rows),
        chunks_parsed=parsed,
        chunks_with_findings=with_findings,
        findings=findings,
        findings_per_chunk=findings / len(rows),
        studies=len(data.studies),
        studies_with_findings=sum(c > 0 for c in counts),
        findings_per_study_mean=statistics.fmean(counts),
        findings_per_study_median=float(statistics.median(counts)),
        quotes_dropped_not_verbatim=dropped,
        quotes_kept_verbatim_checked=verbatim,
        quote_verbatim_rate=verbatim / findings if findings else 0.0,
        directions=dict(directions.most_common()),
        significance_stated_share=significance / findings if findings else 0.0,
        relevant_studies_with_findings_share=sum(per_study.get(s, 0) > 0 for s in relevant)
        / len(relevant),
        ingest_input_tokens=tokens_in,
        ingest_output_tokens=tokens_out,
        ingest_cost_usd=ingest,
        ingest_cost_per_question_usd=ingest / len(data.questions),
    )


# ---------------------------------------------------------------------------------------------
# 4. Slices
# ---------------------------------------------------------------------------------------------

SliceDimension = Literal["studies", "fulltext_required", "evidence_certainty", "specialty"]
SLICE_DIMENSIONS: tuple[SliceDimension, ...] = (
    "studies",
    "fulltext_required",
    "evidence_certainty",
    "specialty",
)


def slice_value(question: Question, dimension: SliceDimension) -> str:
    if dimension == "studies":
        return "multi-study" if len(question.relevant_study_ids) >= 2 else "single-study"
    if dimension == "fulltext_required":
        return "full text required" if question.fulltext_required else "abstract suffices"
    if dimension == "evidence_certainty":
        return question.evidence_certainty or "not graded"
    return question.specialty


@dataclass(frozen=True)
class SliceRow:
    dimension: SliceDimension
    value: str
    n: int
    small: bool
    preregistered: bool
    accuracy: dict[str, float]


def slices(
    arm_runs: ArmRuns, questions: Mapping[str, Question], arms: Sequence[str]
) -> list[SliceRow]:
    present = [a for a in arms if a in arm_runs]
    correct = {a: mean_correct(arm_runs[a], questions) for a in present}
    rows: list[SliceRow] = []
    for dimension in SLICE_DIMENSIONS:
        groups: dict[str, list[str]] = {}
        for qid, q in questions.items():
            groups.setdefault(slice_value(q, dimension), []).append(qid)
        for value, ids in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            rows.append(
                SliceRow(
                    dimension=dimension,
                    value=value,
                    n=len(ids),
                    small=len(ids) < SMALL_SLICE,
                    preregistered=dimension == "studies",
                    accuracy={a: statistics.fmean(correct[a][i] for i in ids) for a in present},
                )
            )
    return rows


# ---------------------------------------------------------------------------------------------
# 5. Trust metrics, latency split and cost
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class TrustRow:
    arm: str
    citation_precision: float | None
    citation_recall: float
    insufficient_precision: float | None
    insufficient_recall: float | None
    parse_rate: float
    cost_per_question_usd: float
    retrieval_ms_n: int
    retrieval_ms_p50: float
    retrieval_ms_p95: float
    retrieval_ms_p99: float
    reader_ms_n: int
    reader_ms_p50: float | None
    reader_ms_p95: float | None
    reader_ms_p99: float | None


def _mean_or_none(values: Sequence[float | None]) -> float | None:
    present = [v for v in values if v is not None]
    return statistics.fmean(present) if present else None


def trust_row(
    arm: str, runs: Mapping[int, list[PredictionRecord]], questions: Mapping[str, Question]
) -> TrustRow:
    per_run = [run_metrics([r.prediction for r in rs], questions) for _, rs in sorted(runs.items())]
    # Retrieval runs once per question and is shared by every run, so run 1 holds each value once.
    retrieval = [r.retrieval_latency_ms for r in runs[min(runs)]]
    reader = [
        r.prediction.latency_ms - r.retrieval_latency_ms
        for rs in runs.values()
        for r in rs
        if r.latency_source != "missing"
    ]
    return TrustRow(
        arm=arm,
        citation_precision=_mean_or_none([m.citation_precision for m in per_run]),
        citation_recall=statistics.fmean(m.citation_recall for m in per_run),
        insufficient_precision=_mean_or_none([m.insufficient_precision for m in per_run]),
        insufficient_recall=_mean_or_none([m.insufficient_recall for m in per_run]),
        parse_rate=statistics.fmean(m.parse_rate for m in per_run),
        cost_per_question_usd=statistics.fmean(m.cost_per_question for m in per_run),
        retrieval_ms_n=len(retrieval),
        retrieval_ms_p50=percentile(retrieval, 50),
        retrieval_ms_p95=percentile(retrieval, 95),
        retrieval_ms_p99=percentile(retrieval, 99),
        reader_ms_n=len(reader),
        reader_ms_p50=percentile(reader, 50) if reader else None,
        reader_ms_p95=percentile(reader, 95) if reader else None,
        reader_ms_p99=percentile(reader, 99) if reader else None,
    )


# ---------------------------------------------------------------------------------------------
# 6. Run-to-run variance, and ablations against the full system
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class RunVariance:
    arm: str
    runs: int
    accuracy_per_run: list[float]
    accuracy_sd: float
    pairwise_label_agreement: float | None
    same_label_all_runs: float
    correct_all_runs: float
    correct_no_run: float
    reader_cache_hits: int
    reader_calls: int


def run_variance(
    arm: str, runs: Mapping[int, list[PredictionRecord]], questions: Mapping[str, Question]
) -> RunVariance:
    ordered = [by_question(runs[k]) for k in sorted(runs)]
    accuracy = [
        run_metrics([r.prediction for r in run.values()], questions).accuracy for run in ordered
    ]
    ids = sorted(ordered[0])
    pairs = list(combinations(range(len(ordered)), 2))
    agreement = (
        statistics.fmean(
            sum(ordered[a][i].prediction.label == ordered[b][i].prediction.label for i in ids)
            / len(ids)
            for a, b in pairs
        )
        if pairs
        else None
    )
    correct = mean_correct(runs, questions)
    return RunVariance(
        arm=arm,
        runs=len(ordered),
        accuracy_per_run=accuracy,
        accuracy_sd=mean_sd(accuracy).sd,
        pairwise_label_agreement=agreement,
        same_label_all_runs=sum(len({run[i].prediction.label for run in ordered}) == 1 for i in ids)
        / len(ids),
        correct_all_runs=sum(correct[i] == 1.0 for i in ids) / len(ids),
        correct_no_run=sum(correct[i] == 0.0 for i in ids) / len(ids),
        reader_cache_hits=sum(r.reader_cached for rs in runs.values() for r in rs),
        reader_calls=sum(len(rs) for rs in runs.values()),
    )


def ablations(
    arm_runs: ArmRuns, questions: Mapping[str, Question], primary: str, *, resamples: int
) -> list[Paired]:
    """Each ablation minus the full system; Holm across this exploratory family."""
    arms = sorted(a for a in arm_runs if a.startswith(f"{primary}_"))
    if not arms:
        return []
    return _with_holm([paired(arm_runs, a, primary, questions, resamples=resamples) for a in arms])


# ---------------------------------------------------------------------------------------------
# Assembly, rendering and CLI
# ---------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Analysis:
    primary: str
    baseline: str
    resamples: int
    primary_vs_baseline: Paired
    headroom: Headroom
    confusion: dict[str, dict[str, dict[str, int]]]
    taxonomy: Taxonomy
    tally: TallyAnalysis
    extraction: ExtractionQuality | None
    slices: list[SliceRow]
    trust: list[TrustRow]
    variance: list[RunVariance]
    ablations: list[Paired]


SLICE_ARMS = (PRIMARY_SYSTEM, PRIMARY_BASELINE, AGGREGATION_OFF, "hipporag2", ORACLE, CLOSED_BOOK)
CONFUSION_ARMS = (PRIMARY_SYSTEM, PRIMARY_BASELINE, ORACLE)


def build_analysis(
    arm_runs: ArmRuns,
    data: MedEvidence,
    notes: Mapping[str, tuple[str, ...] | None],
    *,
    findings_path: Path | None,
    primary: str = PRIMARY_SYSTEM,
    baseline: str = PRIMARY_BASELINE,
    resamples: int = 10_000,
) -> Analysis:
    questions = {q.question_id: q for q in data.questions}
    for required in (primary, baseline, ORACLE, CLOSED_BOOK):
        if required not in arm_runs:
            raise ValueError(f"results for arm {required!r} are missing")
    return Analysis(
        primary=primary,
        baseline=baseline,
        resamples=resamples,
        primary_vs_baseline=paired(arm_runs, primary, baseline, questions, resamples=resamples),
        headroom=headroom(arm_runs, questions, primary, resamples=resamples),
        confusion={
            arm: confusion(arm_runs[arm][min(arm_runs[arm])], questions) for arm in CONFUSION_ARMS
        },
        taxonomy=taxonomy(
            arm_runs,
            questions,
            notes,
            primary=primary,
            baseline=baseline,
            error_arms=(primary, baseline, AGGREGATION_OFF, ORACLE, CLOSED_BOOK),
        ),
        tally=tally_analysis(arm_runs, questions, notes, primary=primary, resamples=resamples),
        extraction=extraction_quality(findings_path, data) if findings_path is not None else None,
        slices=slices(arm_runs, questions, SLICE_ARMS),
        trust=[trust_row(arm, runs, questions) for arm, runs in sorted(arm_runs.items())],
        variance=[run_variance(arm, runs, questions) for arm, runs in sorted(arm_runs.items())],
        ablations=ablations(arm_runs, questions, primary, resamples=resamples),
    )


def primary_notes(
    arm_runs: ArmRuns,
    questions: Mapping[str, Question],
    index: Mapping[CallKey, set[tuple[str, ...]]],
    primary: str = PRIMARY_SYSTEM,
) -> dict[str, tuple[str, ...] | None]:
    first = first_run(arm_runs[primary])
    return {qid: notes_for(r, questions[qid], index) for qid, r in first.items()}


def analysis_json(analysis: Analysis) -> str:
    return json.dumps(asdict(analysis), indent=2, ensure_ascii=False) + "\n"


def _f(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def _signed(value: float, digits: int = 3) -> str:
    return f"{value:+.{digits}f}"


def _interval(ci: Sequence[float]) -> str:
    return f"[{ci[0]:+.3f}, {ci[1]:+.3f}]"


def _p(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def _pct(part: int, whole: int) -> str:
    return f"{part}/{whole} ({100 * part / whole:.1f}%)" if whole else f"{part}/0"


def _paired_rows(rows: Sequence[Paired]) -> list[str]:
    lines = [
        "| comparison | subset | n | acc (run mean) | Δ run 1 | 95% CI run 1 | b / c | McNemar p | Holm p "
        "| Δ run mean | 95% CI run mean |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r.arm} vs {r.baseline} | {r.subset} | {r.n} "
            f"| {r.accuracy_arm:.3f} vs {r.accuracy_baseline:.3f} | {_signed(r.delta_run1)} "
            f"| {_interval(r.ci_run1)} | {r.mcnemar_b} / {r.mcnemar_c} | {_p(r.p_value)} "
            f"| {_p(r.p_holm)} | {_signed(r.delta_mean_runs)} | {_interval(r.ci_mean_runs)} |"
        )
    return lines


_SHORT = {
    "higher": "higher",
    "lower": "lower",
    "no difference": "no diff.",
    "uncertain effect": "uncertain",
    "insufficient data": "insuff.",
    "tie": "tie",
}


def _matrix(rows: Mapping[str, Mapping[str, int]], columns: Sequence[str]) -> list[str]:
    lines = [
        "| gold \\ predicted | " + " | ".join(_SHORT[c] for c in columns) + " | n |",
        "|---|" + "---|" * (len(columns) + 1),
    ]
    for gold in ANSWERS:
        row = rows[gold]
        lines.append(
            f"| {_SHORT[gold]} | "
            + " | ".join(str(row[c]) for c in columns)
            + f" | {sum(row.values())} |"
        )
    return lines


def render_markdown(a: Analysis) -> str:
    h, t, tally = a.headroom, a.taxonomy, a.tally
    out: list[str] = [
        "# Analysis",
        "",
        "Generated by `python -m bench.analysis` from `results/<arm>/run<k>.jsonl`, "
        "`results/graph/findings.jsonl` and the reader requests in the LLM cache. Do not edit by hand.",
        "",
        "**Status of these numbers.** The primary test and its secondaries are in `RESULTS.md`, as "
        "preregistered. Everything below except the trust metrics and the run-to-run sd was "
        "specified after the primary result was known. It is descriptive and exploratory: it "
        "explains the result, it does not test new hypotheses, and none of it was used to change "
        "a retriever, prompt or setting. Run 1 is the preregistered protocol for paired tests; "
        '"run mean" uses the per-question share of correct runs. 95% CIs resample Cochrane '
        f"reviews ({a.resamples} resamples).",
        "",
        "## 0. Primary comparison, both protocols",
        "",
        "The run-1 row repeats the preregistered H1 test in `RESULTS.md`; the run-mean columns "
        "use all three runs (exploratory).",
        "",
        *_paired_rows([a.primary_vs_baseline]),
        "",
        "## 1. Retrieval headroom",
        "",
        f"Best baseline by mean accuracy: `{h.best_baseline}`. The oracle hands the reader the "
        "gold studies, so oracle minus a retriever bounds what better retrieval could add with "
        "this reader.",
        "",
        *_paired_rows(
            [
                h.oracle_minus_best_baseline,
                h.oracle_minus_primary,
                h.best_baseline_minus_closed_book,
            ]
        ),
        "",
        "Study recall (run 1 evidence; retrieval is identical across runs) and accuracy split by "
        "whether every relevant study reached the reader. r is the point-biserial correlation "
        "between that indicator and per-question run-mean correctness; question difficulty "
        "confounds it, so it is descriptive only.",
        "",
        "| arm | study recall | all relevant retrieved | acc, all retrieved (n) | acc, some missing (n) | r |",
        "|---|---|---|---|---|---|",
    ]
    for row in h.recall:
        out.append(
            f"| {row.arm} | {row.study_recall:.3f} | {row.all_relevant_share:.3f} "
            f"| {_f(row.accuracy_all_relevant)} ({row.n_all_relevant}) "
            f"| {_f(row.accuracy_missing_relevant)} ({row.n_missing_relevant}) "
            f"| {_f(row.point_biserial_r)} |"
        )
    out += ["", "## 2. Where the primary system and the baseline differ", ""]
    for arm, matrix in a.confusion.items():
        out += [f"Confusion matrix, `{arm}`, run 1:", "", *_matrix(matrix, ANSWERS), ""]
    out += [
        f"Discordant pairs, run {t.run}: `{t.primary}` right and `{t.baseline}` wrong in "
        f"{t.primary_wins} questions, the reverse in {t.baseline_wins}. Each pair is classified by "
        "the error of the arm that got it wrong, by fixed rules applied in this order: parse "
        "failure; false abstention (predicted insufficient data); missed abstention (gold "
        "insufficient data); direction flip (higher vs lower); missed effect (gold higher or "
        "lower, predicted no difference or uncertain); spurious effect (the reverse); no "
        f"difference vs uncertain. Retrieval notes were recovered for {t.notes_recovered} of "
        f"{len(t.cases)} pairs.",
        "",
        f"| error of the losing arm | `{t.primary}` lost | `{t.baseline}` lost |",
        "|---|---|---|",
    ]
    for error in ERROR_TYPES:
        out.append(
            f"| {error} | {t.loser_errors[t.baseline][error]} | {t.loser_errors[t.primary][error]} |"
        )
    out += [
        "",
        "Contributing factors (not exclusive; graph notes are those `"
        f"{t.primary}` showed its reader):",
        "",
        f"| factor | `{t.primary}` lost | `{t.baseline}` lost |",
        "|---|---|---|",
    ]
    for flag in t.flags[t.primary]:
        out.append(f"| {flag} | {t.flags[t.baseline][flag]} | {t.flags[t.primary][flag]} |")
    out += [
        "",
        "All run-1 errors by type, for context:",
        "",
        "| arm | errors | " + " | ".join(ERROR_TYPES) + " |",
        "|---|---|" + "---|" * len(ERROR_TYPES),
    ]
    for arm, counts in t.all_errors.items():
        out.append(
            f"| {arm} | {sum(counts.values())} | "
            + " | ".join(str(counts[e]) for e in ERROR_TYPES)
            + " |"
        )
    out += ["", "Illustrative examples (chosen by a fixed rule, stated per example):", ""]
    for ex in t.examples:
        out += [
            f"- **Question {ex.question_id}** ({ex.why_chosen}). {ex.question} Gold: "
            f"*{ex.gold}*; `{t.primary}`: *{ex.primary_label}*; `{t.baseline}`: "
            f"*{ex.baseline_label}*; error type: {ex.loser_error}.",
            f"  Graph note: {ex.graph_note or 'none'}",
            f'  `{t.primary}` rationale: "{ex.primary_rationale}"',
        ]
    out += [
        "",
        "## 3. The aggregation tally",
        "",
        f"Graph notes recovered for {tally.notes_recovered} of {tally.questions} `{a.primary}` "
        "run-1 answers (an answer cannot be matched when the cache holds a different response to "
        "the same request, which happens only for the duplicated question; see "
        "`docs/REPRODUCE.md`). A tally of exactly matched findings was shown for "
        f"{_pct(tally.with_tally, tally.questions)} questions and the abstention note for "
        f"{_pct(tally.with_abstention_note, tally.questions)}.",
        "",
        "Tally label (post hoc: plurality over tallied studies; a significant or unqualified "
        "direction keeps it, a non-significant one counts as no difference, unclear counts as "
        "uncertain) against gold:",
        "",
        *_matrix(tally.tally_vs_gold, (*ANSWERS, "tie")),
        "",
        f"- Tally label equals gold: {_pct(tally.tally_agrees_with_gold, tally.with_tally)}.",
        f"- Reader's run-1 label equals the tally label: {_pct(tally.reader_matches_tally, tally.with_tally)}.",
        f"- Tally contradicts gold in {tally.tally_contradicts_gold} questions; `{a.primary}` is "
        f"wrong on {tally.primary_wrong_when_tally_contradicts} of them"
        + (
            f", `{AGGREGATION_OFF}` (same evidence, no tally) on "
            f"{tally.ablation_wrong_when_tally_contradicts}."
            if tally.ablation_wrong_when_tally_contradicts is not None
            else "."
        ),
        f"- Share of tallied studies that are relevant studies: {_f(tally.tally_study_precision)}; "
        f"share of relevant studies that appear in the tally: {_f(tally.tally_study_recall)}.",
        f"- On questions without a tally both arms send byte-identical requests; answers identical "
        f"in every run: {tally.identical_without_tally}.",
        "",
    ]
    if tally.primary_vs_aggregation_off_with_tally is not None:
        out += [*_paired_rows([tally.primary_vs_aggregation_off_with_tally]), ""]
    if a.extraction is not None:
        e = a.extraction
        out += [
            "Extraction quality proxies (`results/graph/findings.jsonl`, one Haiku call per chunk):",
            "",
            "| proxy | value |",
            "|---|---|",
            f"| chunks parsed | {_pct(e.chunks_parsed, e.chunks)} |",
            f"| chunks with at least one finding | {_pct(e.chunks_with_findings, e.chunks)} |",
            f"| findings | {e.findings} ({e.findings_per_chunk:.2f} per chunk) |",
            f"| studies with at least one finding | {_pct(e.studies_with_findings, e.studies)} |",
            f"| findings per study, mean / median | {e.findings_per_study_mean:.1f} / {e.findings_per_study_median:.1f} |",
            f"| relevant studies with at least one finding | {e.relevant_studies_with_findings_share:.3f} |",
            f"| kept quotes found verbatim in their chunk (case and whitespace normalised) | {_pct(e.quotes_kept_verbatim_checked, e.findings)} |",
            f"| quotes dropped at extraction as not verbatim | {e.quotes_dropped_not_verbatim} |",
            f"| findings stating significance | {e.significance_stated_share:.3f} |",
            "| finding directions | "
            + ", ".join(f"{k} {v}" for k, v in e.directions.items())
            + " |",
            f"| ingest cost (one-off) | ${e.ingest_cost_usd:.2f}, ${e.ingest_cost_per_question_usd:.4f} per question amortised |",
            "",
        ]
    present = [arm for arm in SLICE_ARMS if a.slices and arm in a.slices[0].accuracy]
    out += [
        "## 4. Slices",
        "",
        "Run-mean accuracy per slice. Only the study-count split (H2) was preregistered. Slices "
        f"with n < {SMALL_SLICE} are marked and should not be read as findings; no tests are run here.",
        "",
        "| dimension | slice | n | " + " | ".join(present) + " |",
        "|---|---|---|" + "---|" * len(present),
    ]
    for row in a.slices:
        n = f"{row.n} (small)" if row.small else str(row.n)
        out.append(
            f"| {row.dimension} | {row.value} | {n} | "
            + " | ".join(f"{row.accuracy[arm]:.3f}" for arm in present)
            + " |"
        )
    out += [
        "",
        "## 5. Trust, latency and cost",
        "",
        "Means over runs. Latency is split into retrieval (measured once per question, on this "
        "laptop) and the reader call (Anthropic API, under the concurrency of the scored run, so "
        "it also reflects API load at the time each arm ran).",
        "",
        "| arm | cite P | cite R | insuff. P | insuff. R | parse ok | $/question | retrieval p50 / p95 / p99 ms | reader p50 / p95 / p99 ms |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in a.trust:
        out.append(
            f"| {r.arm} | {_f(r.citation_precision)} | {r.citation_recall:.3f} "
            f"| {_f(r.insufficient_precision)} | {_f(r.insufficient_recall)} | {r.parse_rate:.3f} "
            f"| {r.cost_per_question_usd:.4f} "
            f"| {r.retrieval_ms_p50:.0f} / {r.retrieval_ms_p95:.0f} / {r.retrieval_ms_p99:.0f} "
            f"| {_f(r.reader_ms_p50, 0)} / {_f(r.reader_ms_p95, 0)} / {_f(r.reader_ms_p99, 0)} |"
        )
    out += [
        "",
        "## 6. Run-to-run variance",
        "",
        "Runs differ only in the run number in the system prompt, which makes each a fresh "
        "sample. Cache hits are reader requests byte-identical to an earlier arm's request.",
        "",
        "| arm | accuracy per run | sd | pairwise label agreement | same label in all runs | correct in all runs | correct in no run | reader cache hits |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for v in a.variance:
        out.append(
            f"| {v.arm} | {' / '.join(f'{x:.3f}' for x in v.accuracy_per_run)} | {v.accuracy_sd:.3f} "
            f"| {_f(v.pairwise_label_agreement)} | {v.same_label_all_runs:.3f} "
            f"| {v.correct_all_runs:.3f} | {v.correct_no_run:.3f} "
            f"| {v.reader_cache_hits}/{v.reader_calls} |"
        )
    if a.ablations:
        out += [
            "",
            "## 7. Ablations against the full system",
            "",
            f"Each ablation minus `{a.primary}`, Holm-corrected within this exploratory family. "
            "`RESULTS.md` reports the preregistered comparison of each ablation against the "
            "primary baseline.",
            "",
            *_paired_rows(a.ablations),
        ]
    return "\n".join(out) + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    parser.add_argument("--cache", type=Path, default=LLM_CACHE_PATH)
    parser.add_argument("--resamples", type=int, default=10_000)
    args = parser.parse_args(argv)
    results_dir = cast(Path, args.results_dir)
    cache = cast(Path, args.cache)
    if not cache.is_file():
        raise SystemExit(f"{cache} missing; run `make cache` to install the published LLM cache")

    data = load_medevidence(DATA_PATH)
    questions = {q.question_id: q for q in data.questions}
    arm_runs = load_arm_runs(results_dir)
    layout = RequestLayout.from_prompt(ReaderPrompt.load(READER_PROMPT_PATH))
    notes = primary_notes(arm_runs, questions, index_reader_notes(iter_cache_rows(cache), layout))
    findings = results_dir / "graph" / "findings.jsonl"
    analysis = build_analysis(
        arm_runs,
        data,
        notes,
        findings_path=findings if findings.is_file() else None,
        resamples=cast(int, args.resamples),
    )
    (results_dir / "analysis.json").write_text(analysis_json(analysis), encoding="utf-8")
    (results_dir / "ANALYSIS.md").write_text(render_markdown(analysis), encoding="utf-8")
    # The efficiency section reads the trust rows just written, so it is rebuilt with them.
    write_efficiency(results_dir, EFFICIENCY_SVG_PATH)
    print(f"wrote {results_dir / 'ANALYSIS.md'} and {results_dir / 'analysis.json'}")


if __name__ == "__main__":
    main()
