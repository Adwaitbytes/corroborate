"""Stages the Space build context and pushes it to the Hugging Face Docker Space.

    bench/.venv/bin/python infra/hf-space/deploy.py --spend-headroom 3.00

Runs on bench's interpreter so the cap uses bench's own cost accounting.

Takes consistent SQLite backups of the live bench caches (a benchmark run may be writing them),
sets the spend cap to the cost already recorded in the shipped cache plus the headroom, copies
ANTHROPIC_API_KEY from .env into a Space secret, and uploads the context. Never prints secrets.
"""

import argparse
import json
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

from dotenv import dotenv_values
from huggingface_hub import HfApi

REPO_ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
SPACE_ID = "Adwaitkeshari/corroborate-api"
WEB_ORIGINS = "https://corroborate.vercel.app"

SOURCE_FILES = (
    "bench/pyproject.toml",
    "bench/README.md",
    "app/api/pyproject.toml",
    "app/api/uv.lock",
    "data/raw/medEvidence.csv",
    "results/graph/findings.jsonl",
    "results/hydragraph/run1.jsonl",
)
SOURCE_DIRS = ("bench/src", "bench/prompts", "app/api/src", "results/tuning")
SQLITE_CACHES = ("bench/.cache/llm.sqlite", "bench/.cache/embeddings/qwen3-0.6b.sqlite")
PLAIN_CACHES = ("bench/.cache/doc_embeddings_*.npy", "bench/.cache/query_embeddings_*.npy")
SPACE_FILES = ("Dockerfile", "entrypoint.sh", "loading.py", "README.md")


def backup_sqlite(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{source}?mode=ro", uri=True, timeout=120)
    dst = sqlite3.connect(target)
    try:
        src.backup(dst)
        dst.execute("PRAGMA journal_mode=DELETE")
    finally:
        dst.close()
        src.close()


def recorded_cost(llm_cache: Path) -> float:
    """Same sum bench.llm_cache.LLMCache computes at start-up, via bench's own `_recorded_cost`."""
    sys.path.insert(0, str(REPO_ROOT / "bench" / "src"))
    from bench.llm_cache import _recorded_cost  # pyright: ignore[reportPrivateUsage] - same total the cap enforces

    with sqlite3.connect(llm_cache) as db:
        rows = db.execute("SELECT request, response FROM responses").fetchall()
    return sum(_recorded_cost(request, response) for request, response in rows)


def stage(context: Path) -> None:
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", ".ruff_cache")
    for rel in SOURCE_FILES:
        (context / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / rel, context / rel)
    for rel in SOURCE_DIRS:
        shutil.copytree(REPO_ROOT / rel, context / rel, ignore=ignore)
    for rel in SQLITE_CACHES:
        backup_sqlite(REPO_ROOT / rel, context / rel)
    for pattern in PLAIN_CACHES:
        for path in REPO_ROOT.glob(pattern):
            shutil.copy2(path, context / path.relative_to(REPO_ROOT))
    for name in SPACE_FILES:
        shutil.copy2(HERE / name, context / name)
    leaked = [p for p in context.rglob("*") if p.name == ".env" or p.name.startswith(".env.")]
    if leaked:
        raise SystemExit(f"refusing to upload env files: {leaked}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spend-headroom", type=float, default=3.0)
    parser.add_argument("--context", type=Path, help="staging dir (default: a temporary one)")
    parser.add_argument("--dry-run", action="store_true", help="stage only; do not upload")
    args = parser.parse_args()

    context = args.context or Path(tempfile.mkdtemp(prefix="corroborate-space-"))
    if context.exists() and any(context.iterdir()):
        shutil.rmtree(context)
    context.mkdir(parents=True, exist_ok=True)
    stage(context)
    spent = recorded_cost(context / "bench/.cache/llm.sqlite")
    cap = round(spent + args.spend_headroom, 2)
    print(json.dumps({"context": str(context), "recorded_cost_usd": round(spent, 4), "cap_usd": cap}))
    if args.dry_run:
        return 0

    api = HfApi()
    api.create_repo(SPACE_ID, repo_type="space", space_sdk="docker", private=False, exist_ok=True)
    key = dotenv_values(REPO_ROOT / ".env").get("ANTHROPIC_API_KEY")
    if not key:
        raise SystemExit("ANTHROPIC_API_KEY missing from .env")
    api.add_space_secret(SPACE_ID, "ANTHROPIC_API_KEY", key)
    for name, value in {
        "CORROBORATE_SPEND_CAP_USD": f"{cap:.2f}",
        "CORROBORATE_WEB_ORIGINS": WEB_ORIGINS,
    }.items():
        api.add_space_variable(SPACE_ID, name, value)
    commit = api.upload_folder(
        repo_id=SPACE_ID,
        repo_type="space",
        folder_path=context,
        commit_message="Deploy Corroborate API",
    )
    print(json.dumps({"commit": commit.oid, "space": f"https://huggingface.co/spaces/{SPACE_ID}"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
