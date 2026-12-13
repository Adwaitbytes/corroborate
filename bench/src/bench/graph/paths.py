"""Filesystem locations for the graph arm, resolved from the source tree so scripts run from any cwd."""

import os
from pathlib import Path

from dotenv import load_dotenv

BENCH_DIR = Path(__file__).resolve().parents[3]
REPO_ROOT = BENCH_DIR.parent
PROMPTS_DIR = BENCH_DIR / "prompts"
LLM_CACHE = BENCH_DIR / ".cache" / "llm.sqlite"
EMBED_CACHE_DIR = BENCH_DIR / ".cache" / "embeddings"
RESULTS_DIR = REPO_ROOT / "results" / "graph"
FINDINGS_JSONL = RESULTS_DIR / "findings.jsonl"
HYDRA_TOKEN_FILE = REPO_ROOT / "infra" / ".hydradb" / "auth-token"


def _search_up(start: Path, relative: str) -> Path | None:
    for directory in (start, *start.parents):
        candidate = directory / relative
        if candidate.is_file():
            return candidate
    return None


def dataset_path() -> Path:
    """The data file is git-ignored, so worktrees find it in an enclosing checkout unless MEDEVIDENCE_CSV is set."""
    override = os.environ.get("MEDEVIDENCE_CSV")
    if override:
        return Path(override)
    found = _search_up(REPO_ROOT, "data/raw/medEvidence.csv")
    if found is None:
        raise FileNotFoundError(
            "data/raw/medEvidence.csv not found; run scripts/fetch_data.sh"
        )
    return found


def load_env() -> None:
    """Load the nearest .env (an enclosing checkout's for worktrees) without overriding the real environment."""
    path = _search_up(REPO_ROOT, ".env")
    if path is not None:
        load_dotenv(path, override=False)
