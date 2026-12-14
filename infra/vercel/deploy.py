"""Stages the image build context and deploys it to the Vercel project `corroborate-api`.

    bench/.venv/bin/python infra/vercel/deploy.py --context <dir> [--refresh-caches] [--skip-env]
        [--runtime-env KEY=VALUE ...]

Runs on bench's interpreter so the spend cap uses bench's own cost accounting.

The context mirrors the repository layout, with infra/vercel/Dockerfile as Dockerfile.vercel (which
selects Vercel's Container preset). SQLite caches are copied with the online backup API because a
benchmark run may be writing them; an existing staged copy is kept unless --refresh-caches is given,
so redeploys do not re-upload them. The LLM cache keeps run 1 only (see keep_first_run). Sets the
spend cap to the cost already recorded in the shipped LLM cache plus the headroom, and copies
ANTHROPIC_API_KEY from .env into an encrypted, sensitive Vercel variable. Never prints secrets.
See infra/vercel/DECISION.md.
"""

import argparse
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

REPO_ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PROJECT = "corroborate-api"
SCOPE = "adwaitbytes-projects"
WEB_ORIGINS = "https://corroborate.vercel.app"
PORT = "8080"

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
# bench/.cache is staged as cache/: the Vercel CLI never uploads directories named .cache.
CACHE_SOURCE = "bench/.cache"
CACHE_STAGED = "cache"
SQLITE_CACHES = ("llm.sqlite", "embeddings/qwen3-0.6b.sqlite")
PLAIN_CACHES = ("doc_embeddings_*.npy", "query_embeddings_*.npy")
IMAGE_FILES = {
    "Dockerfile": "Dockerfile.vercel",
    "entrypoint.sh": "entrypoint.sh",
    "build-graph.sh": "build-graph.sh",
    "verify_graph.py": "verify_graph.py",
    "vercel.json": "vercel.json",
}


def backup_sqlite(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".partial")
    src = sqlite3.connect(f"file:{source}?mode=ro", uri=True, timeout=120)
    dst = sqlite3.connect(partial)
    try:
        src.backup(dst)
        dst.execute("PRAGMA journal_mode=DELETE")
    finally:
        dst.close()
        src.close()
    partial.replace(target)


def keep_first_run(llm_cache: Path) -> int:
    """Drops cached reader calls from runs 2 and 3, which the product never replays.

    The API's reader (bench.reader.PredictionReader) always reads as run 1, the run /api/parity
    compares against, and the run number is the first line of the system prompt. Returns rows kept.
    """
    sys.path.insert(0, str(REPO_ROOT / "bench" / "src"))
    from bench.config import FIRST_RUN

    marker = f"Run: {FIRST_RUN}\n"
    with sqlite3.connect(llm_cache) as db:
        drop = [
            (key,)
            for key, request in db.execute("SELECT key, request FROM responses")
            if not _system_text(json.loads(request)).startswith(marker)
        ]
        db.executemany("DELETE FROM responses WHERE key = ?", drop)
        kept: int = db.execute("SELECT count(*) FROM responses").fetchone()[0]
    with sqlite3.connect(llm_cache) as db:
        db.execute("VACUUM")
    return kept


def _system_text(request: dict[str, object]) -> str:
    system = request.get("system")
    if isinstance(system, list):
        return "".join(str(block.get("text", "")) for block in system if isinstance(block, dict))
    return system if isinstance(system, str) else ""


def recorded_cost(llm_cache: Path) -> float:
    """Same sum bench.llm_cache.LLMCache computes at start-up, via bench's own `_recorded_cost`."""
    sys.path.insert(0, str(REPO_ROOT / "bench" / "src"))
    from bench.llm_cache import _recorded_cost  # pyright: ignore[reportPrivateUsage] - same total the cap enforces

    with sqlite3.connect(llm_cache) as db:
        rows = db.execute("SELECT request, response FROM responses").fetchall()
    return sum(_recorded_cost(request, response) for request, response in rows)


def stage(context: Path, *, refresh_caches: bool) -> None:
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", ".ruff_cache")
    for rel in SOURCE_FILES:
        (context / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / rel, context / rel)
    for rel in SOURCE_DIRS:
        shutil.rmtree(context / rel, ignore_errors=True)
        shutil.copytree(REPO_ROOT / rel, context / rel, ignore=ignore)
    cache_source, cache_staged = REPO_ROOT / CACHE_SOURCE, context / CACHE_STAGED
    for rel in SQLITE_CACHES:
        if refresh_caches or not (cache_staged / rel).is_file():
            backup_sqlite(cache_source / rel, cache_staged / rel)
            if rel == "llm.sqlite":
                keep_first_run(cache_staged / rel)
    for pattern in PLAIN_CACHES:
        for path in cache_source.glob(pattern):
            shutil.copy2(path, cache_staged / path.name)
    for name, staged in IMAGE_FILES.items():
        shutil.copy2(HERE / name, context / staged)
    leaked = [p for p in context.rglob("*") if p.name == ".env" or p.name.startswith(".env.")]
    if leaked:
        raise SystemExit(f"refusing to deploy env files: {leaked}")


def vercel(context: Path, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["vercel", *args, "--scope", SCOPE, "--cwd", str(context)],
        input=stdin,
        text=True,
        capture_output=True,
        check=False,
    )


def link(context: Path) -> None:
    if (context / ".vercel" / "project.json").is_file():
        return
    created = vercel(context, "project", "add", PROJECT)
    if created.returncode != 0 and "already exists" not in created.stderr:
        raise SystemExit(f"vercel project add failed: {created.stderr.strip()}")
    linked = vercel(context, "link", "--yes", "--project", PROJECT)
    if linked.returncode != 0:
        raise SystemExit(f"vercel link failed: {linked.stderr.strip()}")
    for name in (".env.local", ".gitignore"):  # written by `vercel link`; never part of the image
        (context / name).unlink(missing_ok=True)


def configure_project(context: Path) -> None:
    """Container preset (a project created from the CLI starts as "Other" and skips the Dockerfile)
    and the Performance instance (4 GB / 2 vCPU), which Fluid compute only takes from the project."""
    settings = {
        "framework": "container",
        "resourceConfig": {"functionDefaultMemoryType": "performance"},
    }
    project = json.loads((context / ".vercel" / "project.json").read_text())
    patched = vercel(
        context,
        "api",
        f"/v9/projects/{project['projectId']}?teamId={project['orgId']}",
        "-X",
        "PATCH",
        "--input",
        "-",
        "--raw",
        stdin=json.dumps(settings),
    )
    if patched.returncode != 0:
        raise SystemExit(f"project settings update failed: {patched.stderr.strip()}")


def set_env(context: Path, name: str, value: str, *, sensitive: bool) -> None:
    """Replaces a production variable; the value goes over stdin, never argv or the terminal."""
    vercel(context, "env", "rm", name, "production", "--yes")
    args = ["env", "add", name, "production"] + (["--sensitive"] if sensitive else [])
    added = vercel(context, *args, stdin=value)
    if added.returncode != 0:
        raise SystemExit(f"vercel env add {name} failed: {added.stderr.strip()}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--context", type=Path, required=True, help="staging dir, reused across deploys"
    )
    parser.add_argument("--spend-headroom", type=float, default=3.0)
    parser.add_argument(
        "--refresh-caches", action="store_true", help="re-snapshot the SQLite caches"
    )
    parser.add_argument(
        "--skip-env", action="store_true", help="leave project variables as they are"
    )
    parser.add_argument("--dry-run", action="store_true", help="stage only; do not deploy")
    parser.add_argument(
        "--runtime-env",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="variable for this deployment only, e.g. a raised rate limit for a load test; the "
        "project's variables are untouched, so promoting the previous deployment undoes it",
    )
    args = parser.parse_args()
    malformed = [item for item in args.runtime_env if "=" not in item or item.startswith("=")]
    if malformed:
        parser.error(f"--runtime-env takes KEY=VALUE, got {malformed}")

    context: Path = args.context.resolve()
    if REPO_ROOT in (context, *context.parents):
        raise SystemExit("stage outside the repository so the context is never committed")
    context.mkdir(parents=True, exist_ok=True)
    stage(context, refresh_caches=args.refresh_caches)
    spent = recorded_cost(context / CACHE_STAGED / "llm.sqlite")
    cap = round(spent + args.spend_headroom, 2)
    print(
        json.dumps({"context": str(context), "recorded_cost_usd": round(spent, 4), "cap_usd": cap})
    )
    if args.dry_run:
        return 0

    link(context)
    configure_project(context)
    if not args.skip_env:
        key = dotenv_values(REPO_ROOT / ".env").get("ANTHROPIC_API_KEY")
        if not key:
            raise SystemExit("ANTHROPIC_API_KEY missing from .env")
        set_env(context, "ANTHROPIC_API_KEY", key, sensitive=True)
        set_env(context, "CORROBORATE_SPEND_CAP_USD", f"{cap:.2f}", sensitive=False)
        set_env(context, "CORROBORATE_WEB_ORIGINS", WEB_ORIGINS, sensitive=False)
        set_env(context, "PORT", PORT, sensitive=False)

    runtime_env = [arg for item in args.runtime_env for arg in ("--env", item)]
    deployed = subprocess.run(
        ["vercel", "deploy", "--prod", "--yes", "--scope", SCOPE, "--cwd", str(context)]
        + runtime_env,
        text=True,
        stdout=subprocess.PIPE,
        check=False,
    )
    if deployed.returncode != 0:
        raise SystemExit(f"vercel deploy failed with exit code {deployed.returncode}")
    print(deployed.stdout.strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
