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
# Haiku, not Sonnet: the whole project has a $50 API budget (decided 14 Dec before any scored
# run; see PREREGISTRATION.md "Deviations").
READER_MODEL = "claude-haiku-5-5"
# Adaptive thinking is on by default for the reader model and its tokens count against
# max_tokens, so the ceiling is generous to avoid truncated JSON.
READER_MAX_TOKENS = 16_000
# Hard ceiling on recorded spend in the benchmark LLM cache; a live call past it raises.
SPEND_CAP_USD = float(os.environ.get("CORROBORATE_SPEND_CAP_USD", "35"))
PRIMARY_BASELINE = "hybrid_rerank"
PRIMARY_SYSTEM = "hydragraph"
# Scored runs are numbered from 1; the product parity check reads results/hydragraph/run1.jsonl.
FIRST_RUN = 1
# Post-hoc, exploratory arm added after the preregistered analysis (PREREGISTRATION.md, deviation 7). Its runs
# live in results/<arm>/ but stay out of summary.json, RESULTS.md and the analysis, so no preregistered number or
# Holm adjustment moves; results/<arm>/SUMMARY.md reports it.
EXPLORATORY_ARM = "hydradb_native"
