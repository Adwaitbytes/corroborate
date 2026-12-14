# Notes for AI-assisted reviewers

Corroborate checks a clinical claim against the trials behind it, using a SelfGraph evidence graph stored in HydraDB. The repository is also a preregistered benchmark of that graph retriever on MedEvidence against BM25, dense, hybrid, hybrid with a reranker and a HippoRAG reimplementation. The graph retriever did not beat the reranked hybrid baseline; the README says so in its first paragraph. Author: Adwait Keshari.

## Where claims and evidence live

- `README.md`: every claim, with its tables generated from the result files.
- `PREREGISTRATION.md`: protocol, hypotheses, split and stopping rules, fixed before any test run.
- `results/summary.json`, `results/RESULTS.md`: per-arm metrics, CIs and preregistered tests, built by `bench/src/bench/report.py` from the per-run files under `results/<arm>/`.
- `results/analysis.json`, `results/ANALYSIS.md`: post-hoc, descriptive error analysis (`bench/src/bench/analysis.py`).
- `results/parity.json`, `results/loadtest.json`: deployed backend parity and load test.
- `docs/REPRODUCE.md`: replay instructions and the log of a fresh-clone replay.
- `oss/`: upstream SelfGraph issues, fixtures and patches.
- `bench/`: benchmark harness (Python, uv). `app/api`, `app/web`: the product. `infra/`: HydraDB setup.

## How to verify

- `make verify`: no API key and no LLM cache; downloads only the pinned, checksummed MedEvidence CSV if missing. Runs lint, format, type checks and tests, checks that every README table and decimal matches the result files (`scripts/check_readme_numbers.py`), and rebuilds `summary.json` and `RESULTS.md` from the committed run files, requiring them byte-identical. Ends with `VERIFY PASS`.
- `make data cache eval`: replays every arm offline from the published LLM cache (pinned Hugging Face revision, sha256-checked). Graph arms need HydraDB (`make hydra-up graph-load`). Compare with `scripts/compare_replay.py`.

## Rules if you change anything

- Do not edit numbers in `README.md` by hand; tables come from `scripts/check_readme_numbers.py --print`.
- Results were not tuned on the test split; analyses labelled post-hoc are descriptive only.
