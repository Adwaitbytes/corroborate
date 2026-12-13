# Build plan

Owner: Adwait Keshari. Deadline: 15 Dec 2026, 09:00 IST. Benchmark and analysis are frozen in `PREREGISTRATION.md`.

## Fixed decisions

| Decision | Value |
|---|---|
| Reader model | `claude-haiku-5-5` (changed from Sonnet for the $50 budget; see PREREGISTRATION deviations), same prompt for every arm, structured JSON output `{label, cited_study_ids, rationale}` |
| Extraction model | `claude-haiku-5-5`, run once, cached, shared by HippoRAG 2 and our system |
| Chunks | `bench.chunking.chunk_study`, 400 words, 50 overlap (1,673 chunks) |
| Context budget | 6,000 words of evidence per question, every arm |
| Embedder | `Qwen/Qwen3-Embedding-0.6B` (sentence-transformers, MPS) |
| BM25 | `bm25s`, k1 1.2, b 0.75 |
| Reranker | `BAAI/bge-reranker-v2-m3` |
| Store | HydraDB `ghcr.io/hydra-db/hydradb:0.5.0`, SelfGraph pinned to a main commit |
| Contracts | `bench/src/bench/types.py`: `Chunk`, `Evidence`, `Retrieval`, `Retriever`, `Prediction` |

## Work streams (parallel, each in its own worktree and directory)

1. **Harness and baselines** (`bench/`): reader, BM25, dense, hybrid RRF, reranker, closed-book and oracle arms, cross-fit tuning on retrieval recall only, runner that writes `results/<arm>/run<k>.jsonl`, stats tables, `make eval`.
2. **Graph system** (`bench/src/bench/graph/`, `infra/`): HydraDB in Docker, fact extraction into `Finding(intervention, comparator, outcome, direction, significance, n)` per study, bulk load via SelfGraph, graph retriever implementing `Retriever` with paths, aggregation notes and `check_answerable`, plus in-memory-store control and ablation switches. HippoRAG 2 retrieval-only baseline from the same facts.
3. **Product** (`app/`): Next.js + Tailwind + shadcn UI, FastAPI service wrapping the graph retriever and reader, claim input, verdict with graph path, quotes, study dates, `as_of` slider, abstention state, `/api/parity`, load test script.
4. **Docs and GTM** (`docs/`): `GTM.md`, `X_ARTICLE.md`, walkthrough video script, launch video storyboard. Numbers left as placeholders until results land; never invented.
5. **OSS bounty** (`oss/`): failing fixtures for the two unfiled SelfGraph performance issues; issue drafts for Adwait to review before filing.

## Integration order

1. Streams 1 and 2 both deliver retrievers that pass the shared contract tests.
2. Smoke run: all arms on 5 questions from fold 0 to check plumbing (scores not read).
3. Full scored run: every arm, all 284 questions, 3 runs. Cost estimate shown before launch.
4. Stats, error taxonomy, README results, then deploy and parity.

## Guardrails

- Total API budget $50. `CachedLLM` refuses live calls once the benchmark cache records $35 of spend (`CORROBORATE_SPEND_CAP_USD`).

- No arm may read `answer` from the dataset. Only the scorer imports gold labels.
- Tuning reads only `relevant_study_ids` from training folds.
- Every LLM call goes through `CachedLLM`.
- Conventional commits authored by Adwait Keshari, pushed only to `Adwaitbytes/corroborate`.
