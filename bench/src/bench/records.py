"""On-disk form of predictions: `results/<arm>/run<k>.jsonl`, one JSON object per question.

Each line is a `Prediction` plus harness fields that say how its latency was obtained.
"""

import json
import os
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import cast

from bench.dataset import ANSWERS
from bench.reader import LatencySource
from bench.types import Prediction

LATENCY_SOURCES: tuple[LatencySource, ...] = ("live", "recorded", "missing")


@dataclass(frozen=True)
class PredictionRecord:
    prediction: Prediction
    retrieval_latency_ms: float
    reader_cached: bool
    latency_source: LatencySource

    def to_json(self) -> str:
        payload = asdict(self.prediction) | {
            "retrieval_latency_ms": self.retrieval_latency_ms,
            "reader_cached": self.reader_cached,
            "latency_source": self.latency_source,
        }
        return json.dumps(payload, ensure_ascii=False)

    @classmethod
    def from_json(cls, line: str) -> "PredictionRecord":
        raw = cast(dict[str, object], json.loads(line))
        label = raw["label"]
        source = raw["latency_source"]
        if label not in ANSWERS:
            raise ValueError(f"unknown label in record: {label!r}")
        if source not in LATENCY_SOURCES:
            raise ValueError(f"unknown latency source in record: {source!r}")
        prediction = Prediction(
            question_id=str(raw["question_id"]),
            arm=str(raw["arm"]),
            run=int(cast(int, raw["run"])),
            label=label,
            cited_study_ids=tuple(str(x) for x in cast(list[object], raw["cited_study_ids"])),
            rationale=str(raw["rationale"]),
            input_tokens=int(cast(int, raw["input_tokens"])),
            output_tokens=int(cast(int, raw["output_tokens"])),
            cost_usd=float(cast(float, raw["cost_usd"])),
            latency_ms=float(cast(float, raw["latency_ms"])),
            parse_ok=bool(raw["parse_ok"]),
            retrieved_study_ids=tuple(
                str(x) for x in cast(list[object], raw["retrieved_study_ids"])
            ),
        )
        return cls(
            prediction=prediction,
            retrieval_latency_ms=float(cast(float, raw["retrieval_latency_ms"])),
            reader_cached=bool(raw["reader_cached"]),
            latency_source=source,
        )


def write_records(path: Path, records: Sequence[PredictionRecord]) -> None:
    """Write via a temporary file so an interrupted run never leaves a truncated results file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text("".join(r.to_json() + "\n" for r in records), encoding="utf-8")
    os.replace(tmp, path)


def read_records(path: Path) -> list[PredictionRecord]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [PredictionRecord.from_json(line) for line in lines if line.strip()]
