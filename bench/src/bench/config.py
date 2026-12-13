"""Paths and frozen run settings shared by every arm."""

import os
from pathlib import Path

BENCH_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BENCH_ROOT.parent
DATA_PATH = REPO_ROOT / "data" / "raw" / "medEvidence.csv"
RESULTS_DIR = REPO_ROOT / "results"
TUNING_DIR = RESULTS_DIR / "tuning"
CACHE_DIR = BENCH_ROOT / ".cache"
LLM_CACHE_PATH = CACHE_DIR / "llm.sqlite"
LATENCY_LOG_PATH = CACHE_DIR / "reader_latency.sqlite"
PROMPTS_DIR = BENCH_ROOT / "prompts"
READER_PROMPT_PATH = PROMPTS_DIR / "reader_v1.txt"
# Worktrees have no .env of their own, so the file holding ANTHROPIC_API_KEY can be named.
ENV_PATH = Path(os.environ.get("CORROBORATE_ENV_FILE", str(REPO_ROOT / ".env")))

# Frozen in docs/PLAN.md: 6,000 whitespace words of evidence per question for every arm.
EVIDENCE_BUDGET_WORDS = 6000
READER_MODEL = "claude-sonnet-5-5"
# Adaptive thinking is on by default for the reader model and its tokens count against
# max_tokens, so the ceiling is generous to avoid truncated JSON.
READER_MAX_TOKENS = 16_000
PRIMARY_BASELINE = "hybrid_rerank"
PRIMARY_SYSTEM = "hydragraph"
# Scored runs are numbered from 1; the product parity check reads results/hydragraph/run1.jsonl.
FIRST_RUN = 1
