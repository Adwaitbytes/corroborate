# bench

Evaluation harness for the preregistered MedEvidence study (`../PREREGISTRATION.md`).

```sh
make data                         # fetch and checksum MedEvidence
make test                         # ruff, pyright (strict), pytest
make tune                         # cross-fit hybrid/reranker configs -> results/tuning/*.json
make run-bm25 RUNS=3              # live run of one arm -> results/bm25/run{1,2,3}.jsonl
make eval                         # offline replay of every arm from the cache, then the report
```

Live runs read `ANTHROPIC_API_KEY` from the repo's `.env`, or from the file named by
`CORROBORATE_ENV_FILE` (worktrees have no `.env`). `--limit N --fold F` restricts a run to the
first N questions of one fold for smoke tests; `--results-dir` writes elsewhere.

## Reproducibility notes

- Every reader call goes through `CachedLLM` (`bench/.cache/llm.sqlite`), keyed by the full request.
- The reader model takes no sampling parameters. Runs differ only by a `Run: k` line at the top
  of the system prompt, which makes each run a distinct cache entry and a fresh sample. That
  nonce is the only source of run-to-run variance.
- Latency of a live call is stored in `bench/.cache/reader_latency.sqlite`, so replays report
  the original reader latency. Cache hits without a recorded latency are flagged
  `latency_source: "missing"` and left out of the latency percentiles.
- Arms: `closed_book`, `bm25`, `dense`, `hybrid`, `hybrid_rerank` (primary baseline), `oracle`.
  The product API loads the reader through `bench.reader:build_reader()`.
