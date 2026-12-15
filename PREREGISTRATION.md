# Preregistration

Author: Adwait Keshari. Frozen 14 Dec 2026 before any retrieval system, prompt or reader was run on the data. Any later change to this file is visible in git history and must be listed under "Deviations" with a reason.

## Data

- Benchmark: MedEvidence (Zhang et al., ICLR 2026), `clcp/med-evidence` on Hugging Face, MIT license.
- Revision: `844757da1b09818b84fed23207c6764fbb08cc11`, file `medEvidence.csv`, SHA-256 `14d6d784d6b7bb9ddfc13fded85d09be6b7e029007e648285e9ead8ea647b705`. The loader refuses any other bytes.
- Evaluation set: all 284 questions. The dataset ships one split; it is the full public evaluation set, and we score every question. No subset.
- Corpus: the 329 unique studies referenced by the dataset, pooled. Every system retrieves from the same pool.

## Setting

The paper's setting hands each question its relevant studies. We evaluate the harder open-corpus setting: systems must find the relevant studies in the pooled corpus. The paper's setting is reported as the oracle-evidence ceiling.

## Folds and tuning

- Five folds grouped by Cochrane review: `fold = sha256("medevidence-prereg-2026-12-14:" + review_id) mod 5` (see `bench/src/bench/dataset.py`).
- Retrieval hyperparameters (fusion weights, top-k, graph thresholds, reranker depth) are tuned only on retrieval recall against `relevant_sources`, on four folds, and applied to the fifth. Every question is answered by a configuration that never saw it.
- Answer accuracy is never used for tuning. Prompts are written once, frozen in `bench/prompts/` before the first scored run, and shared by every arm.

## Arms

All arms share the same chunking, the same reader model and version, the same reader prompt and the same maximum context-token budget.

1. Closed-book (no retrieval).
2. BM25.
3. Dense retrieval.
4. Hybrid (reciprocal rank fusion of 2 and 3), cross-fit tuned.
5. Hybrid plus cross-encoder reranker. **Primary baseline.**
6. HippoRAG 2, retrieval only, using the same extracted facts as arm 7.
7. HydraDB + SelfGraph (ours). **Primary system.**
8. Oracle evidence (the paper's setting). Ceiling.

Ablations of arm 7: graph traversal off; finding aggregation off; vector seeding off; abstention check off; same algorithm on an in-memory store instead of HydraDB.

## Hypotheses

- **H1 (primary):** arm 7 accuracy is higher than arm 5 accuracy on all 284 questions.
- **H2 (secondary):** on the 155 questions with two or more relevant studies, arm 7 beats arm 5 by more than on the 129 single-study questions.
- **H3 (secondary):** arm 7 has higher recall of `relevant_sources` than arm 5 at equal context budget.

We expect a tie on single-study questions. If H1 is not supported, we report that as the result.

## Metrics

- Primary: exact-match accuracy over the five labels.
- Secondary: macro-F1; precision and recall of the "insufficient data" label; citation precision and recall against `relevant_sources`; cost per question in USD (online, and amortized ingest separately); latency p50, p95 and p99 per question.

## Statistics

- Three reader runs per arm. Report mean ± sample sd.
- H1: exact McNemar test (two-sided) on the first run, plus a paired bootstrap 95% CI of the accuracy difference (10,000 resamples, resampling Cochrane reviews as clusters).
- H2 and H3 and all ablations: same tests, Holm-corrected across the secondary family.
- Significance level 0.05.

## Reproducibility

Every LLM call is cached by a hash of its full request. `make eval` replays the cache offline and regenerates every table and figure. A script checks that each number in the README matches the result files.

## Deviations

1. **Reader model fixed as `claude-haiku-5-5`** (14 Dec 2026, before any scored run). `docs/PLAN.md` had named `claude-sonnet-5-5`. The project has a hard $50 API budget, and Sonnet would cost about $350 for every arm at three runs. All arms use the same reader, so the comparison stays fair. The only reader outputs seen before this change were a 10-call Sonnet plumbing check and a 5-call Haiku cost check on the same 5 fold-0 questions; their accuracy was not read.
2. **Graph retriever design was revised using retrieval recall** (14 Dec 2026, before any scored reader run of the graph arms). The first all-graph design reached 0.831 study recall, because pulling every chunk of a matched full-text study exhausted the budget. The fix (graph contributes the source chunks of at most `max_studies` studies; dense passages fill the rest) was diagnosed on folds 1 to 4 and then cross-fit on all five folds. Answer accuracy was never used, but every fold's relevant-study labels informed the design to some degree, so the graph arms' retrieval design is not strictly held out.
3. **Abstention no longer calls SelfGraph `check_answerable`.** On the loaded HydraDB graph one call took 485 s (filed upstream as a performance issue, see `oss/`). The abstention note instead lists question terms with no matching graph entity.
4. **HippoRAG 2 is a faithful reimplementation** (`bench/src/bench/graph/hipporag.py`), not the `hipporag` package, which pins vLLM and OpenAI and does not install here. It omits the LLM triple-filter step (+0.7 recall in the paper's ablation).
5. **Two reader outputs of the hydragraph arm** (fold 0, 2 questions) were seen in a plumbing check before the scored run. Nothing was changed afterwards.
6. **Unparseable reader outputs are scored as "insufficient data"** (disclosed 15 Dec 2026, after scoring; the rule itself is in `bench/src/bench/reader.py` as `FALLBACK_LABEL` since commit `5b45ba5`, before any scored run). This file did not say how a reader answer with no valid label is scored. 33 of 11,076 answers failed to parse (`parse_rate` in `results/summary.json`); 5 of them landed on a question whose gold label is "insufficient data" and so count as correct. On the preregistered H1 test (run 1) this favours the primary arm by one question (`hydragraph` question 242; `hybrid_rerank` has none): scoring every parse failure as wrong gives b = 12, c = 22, difference -0.035, exact McNemar p = 0.12, against b = 12, c = 21, -0.032, p = 0.16 as reported. The conclusion does not change.
7. **Post-hoc, exploratory arm `hydradb_native`, added after the preregistered analysis; not part of H1-H3** (15 Dec 2026, written before any retrieval or reader output of this arm was seen). It answers the question of how HydraDB does with its own built-in retrieval, as a product user would call it, rather than with our graph walk. HydraDB 0.5.0 itself is a property-graph store with no vector or full-text index; its retrieval API is SelfGraph's, so the arm calls SelfGraph `search` (ranked passages, no graph walk or context assembly) against the same local HydraDB 0.5.0 node. Settings were fixed from the SelfGraph client and README (pinned commit `74cf99e`) and are not tuned: `SyncSelfGraph(HydraDBStore(...), namespace="medevidence-native-v2")` with every other constructor argument at its default (`level="balanced"`; the installed client resolves to regex extraction, `default` resolution, BM25 seeds, rerank `off`); ingestion is `insert.text(chunk_text, source_id="chunk:<chunk_id>", facts={"entities": [], "relations": []})` for each of the 1,673 shared 400-word chunks, so SelfGraph applies its default chunking inside each one; the query is `search(question, kinds=["passage"], k=100000)` with seeds and rerank at the graph's defaults. `kinds=["passage"]` is needed because entity hits carry no text for the reader, and `k` covers every passage so that, as in every other arm, the ranked list is packed greedily into the same 6,000-word budget. Each passage hit is mapped back to the shared chunk it came from, first hit wins. The first ingestion attempt (namespace `-v1`) used default extraction; on HydraDB each insert then re-resolved against every stored entity and slowed from 0.2 s to over 10 s per chunk, so it could not finish before the deadline. Passage search reads only stored passages, never extracted entities, so the arm was re-ingested without extraction into `-v2`; no passage hit can differ. The only outputs seen before this change were insert timings and the hit count of one timing query; no retrieval was scored and no reader call made. Reader, prompt, budget and scoring are unchanged, with three runs. The arm is excluded from `results/summary.json`, `RESULTS.md` and the analysis, so no preregistered number or Holm adjustment changes; its result is reported in `results/hydradb_native/SUMMARY.md` whatever it is.
