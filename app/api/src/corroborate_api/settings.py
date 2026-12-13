"""Runtime configuration, read once from the environment at startup."""

import os
from dataclasses import dataclass
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer, got {raw!r}") from exc
    if value < 1:
        raise ValueError(f"{name} must be >= 1")
    return value


@dataclass(frozen=True)
class Settings:
    web_origins: tuple[str, ...]
    rate_limit: int
    rate_window_s: int
    trust_proxy: bool
    retriever_factory: str
    reader_factory: str
    dataset_path: Path
    parity_baseline: Path

    @classmethod
    def from_env(cls) -> "Settings":
        origins = os.environ.get("CORROBORATE_WEB_ORIGINS", "http://localhost:3000")
        return cls(
            web_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
            rate_limit=_int("CORROBORATE_RATE_LIMIT", 30),
            rate_window_s=_int("CORROBORATE_RATE_WINDOW_S", 60),
            trust_proxy=os.environ.get("CORROBORATE_TRUST_PROXY", "0") == "1",
            retriever_factory=os.environ.get(
                "CORROBORATE_RETRIEVER", "bench.graph.retriever:build_retriever"
            ),
            reader_factory=os.environ.get("CORROBORATE_READER", "bench.reader:build_reader"),
            dataset_path=Path(
                os.environ.get(
                    "CORROBORATE_DATASET", str(_REPO_ROOT / "data" / "raw" / "medEvidence.csv")
                )
            ),
            parity_baseline=Path(
                os.environ.get(
                    "CORROBORATE_PARITY_BASELINE",
                    str(_REPO_ROOT / "results" / "hydragraph" / "run1.jsonl"),
                )
            ),
        )
