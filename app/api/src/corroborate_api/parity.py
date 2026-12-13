"""Proves the deployed service is the benchmarked system: re-runs every benchmark question through
the live retriever and reader and compares against the committed result file."""

import json
import logging
import threading
import time
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, cast

from bench.dataset import ANSWERS, Answer, Question
from bench.types import Retriever

from corroborate_api.core import EVIDENCE_BUDGET_TOKENS, Reader

logger = logging.getLogger(__name__)

MAX_REPORTED_MISMATCHES = 25

ParityStatus = Literal["idle", "running", "done", "failed"]


@dataclass(frozen=True)
class BaselineRow:
    label: Answer
    retrieved_study_ids: frozenset[str]


def load_baseline(path: Path) -> dict[str, BaselineRow]:
    """Reads a `results/<arm>/run<k>.jsonl` file of serialized `bench.types.Prediction` rows."""
    rows: dict[str, BaselineRow] = {}
    with path.open(encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            if not line.strip():
                continue
            record = cast(dict[str, object], json.loads(line))
            question_id = record.get("question_id")
            label = record.get("label")
            retrieved = record.get("retrieved_study_ids")
            if not isinstance(question_id, str) or label not in ANSWERS:
                raise ValueError(f"{path}:{line_no}: missing question_id or unknown label")
            if not isinstance(retrieved, list):
                raise ValueError(f"{path}:{line_no}: retrieved_study_ids must be a list")
            rows[question_id] = BaselineRow(
                label=label,
                retrieved_study_ids=frozenset(str(s) for s in cast(list[object], retrieved)),
            )
    return rows


@dataclass(frozen=True)
class Mismatch:
    question_id: str
    retrieval_match: bool
    verdict_match: bool
    error: str | None = None


@dataclass
class ParityReport:
    status: ParityStatus = "idle"
    total: int = 0
    completed: int = 0
    retrieval_matches: int = 0
    verdict_matches: int = 0
    both_match: int = 0
    errors: int = 0
    missing_from_baseline: int = 0
    mismatches: list[Mismatch] = field(default_factory=list[Mismatch])
    baseline_file: str = ""
    retriever: str = ""
    started_at: str | None = None
    finished_at: str | None = None
    duration_ms: float | None = None
    failure: str | None = None

    def snapshot(self) -> "ParityReport":
        return replace(self, mismatches=list(self.mismatches))


class ParityRunner:
    def __init__(
        self,
        questions: Sequence[Question],
        baseline_path: Path,
        retriever: Retriever,
        reader: Reader,
    ) -> None:
        self._questions = tuple(questions)
        self._baseline_path = baseline_path
        self._retriever = retriever
        self._reader = reader
        self._lock = threading.Lock()
        self._report = ParityReport(baseline_file=baseline_path.name, retriever=retriever.name)
        self._thread: threading.Thread | None = None

    def report(self) -> ParityReport:
        with self._lock:
            return self._report.snapshot()

    def start(self) -> ParityReport:
        """Starts a run unless one is in progress; a finished run is kept until restarted."""
        with self._lock:
            if self._report.status == "running":
                return self._report.snapshot()
            self._report = ParityReport(
                status="running",
                total=len(self._questions),
                baseline_file=self._baseline_path.name,
                retriever=self._retriever.name,
                started_at=datetime.now(UTC).isoformat(timespec="seconds"),
            )
            self._thread = threading.Thread(target=self._run, name="parity", daemon=True)
            self._thread.start()
            return self._report.snapshot()

    def join(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    def _run(self) -> None:
        started = time.perf_counter()
        try:
            baseline = load_baseline(self._baseline_path)
            for question in self._questions:
                self._run_one(question, baseline.get(question.question_id))
        except Exception as exc:  # The worker thread must record every failure, never die silently.
            logger.exception("parity run failed")
            with self._lock:
                self._report.status = "failed"
                self._report.failure = type(exc).__name__
        else:
            with self._lock:
                self._report.status = "done"
        finally:
            with self._lock:
                self._report.finished_at = datetime.now(UTC).isoformat(timespec="seconds")
                self._report.duration_ms = round((time.perf_counter() - started) * 1000, 1)

    def _run_one(self, question: Question, expected: BaselineRow | None) -> None:
        if expected is None:
            with self._lock:
                self._report.completed += 1
                self._report.missing_from_baseline += 1
            return
        try:
            retrieval = self._retriever.retrieve(question, EVIDENCE_BUDGET_TOKENS)
            verdict = self._reader.read(question, retrieval)
        except Exception as exc:  # One bad question is a recorded mismatch, not a failed run.
            logger.exception("parity question %s failed", question.question_id)
            with self._lock:
                self._report.completed += 1
                self._report.errors += 1
                self._record(Mismatch(question.question_id, False, False, type(exc).__name__))
            return
        retrieved = frozenset(e.chunk.study_id for e in retrieval.evidence)
        retrieval_match = retrieved == expected.retrieved_study_ids
        verdict_match = verdict.label == expected.label
        with self._lock:
            self._report.completed += 1
            self._report.retrieval_matches += retrieval_match
            self._report.verdict_matches += verdict_match
            self._report.both_match += retrieval_match and verdict_match
            if not (retrieval_match and verdict_match):
                self._record(Mismatch(question.question_id, retrieval_match, verdict_match))

    def _record(self, mismatch: Mismatch) -> None:
        if len(self._report.mismatches) < MAX_REPORTED_MISMATCHES:
            self._report.mismatches.append(mismatch)
