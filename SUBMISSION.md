# Submission answers

Author: Adwait Keshari. Paste-ready answers for the HydraDB hackathon submission form. Every number is from `results/summary.json`, `results/analysis.json`, `results/parity.json`, `results/loadtest.json`, `results/hydradb_native/summary.json` or `docs/REPRODUCE.md`.

---

## Project name

Corroborate

## One-line description

Checks a clinical claim against the trials behind it, with verbatim quotes, study dates, the graph path, an as-of date and an honest "insufficient data", on HydraDB and SelfGraph.

## Description (150 words)

Corroborate checks a clinical claim such as "drug A lowers pain compared with placebo" against the trials behind it. It parses the claim into intervention, comparator and outcome, walks a SelfGraph evidence graph stored in HydraDB to the trial findings on that comparison, and answers with a verdict, a verbatim quote and date for each study, the graph path, and "insufficient data" when nothing answers the claim. An as-of date shows what the evidence said at any point in time.

We tested it on all 284 MedEvidence questions under a protocol frozen before any system ran. The primary hypothesis failed: 0.567 accuracy against 0.609 for a tuned hybrid retriever with a reranker (preregistered difference -0.032, 95% CI [-0.076, +0.012], McNemar p = 0.16). We report why, with ablations, an error taxonomy, production parity of 284 of 284, an offline replay of every number, and two SelfGraph performance fixes.

## Description (500 words)

Corroborate checks a clinical claim against the trials behind it. It parses a claim such as "drug A lowers pain compared with placebo" into intervention, comparator and outcome, walks a SelfGraph evidence graph stored in HydraDB to the trial findings on that comparison, and answers with one of five verdicts: higher, lower, no difference, uncertain effect, or insufficient data. Each study comes with a verbatim quote, its publication date and the graph path to the finding. An as-of date shows the verdict as the evidence stood on any past date. When no study matches, the API says "insufficient data" without calling the model.

The graph was built once from 329 studies: one Claude Haiku call per chunk extracted 4,606 findings, each with a quote that is an exact span of its source text for $1.92. Studies are stored with their publication date as SelfGraph event time.

We tested it on MedEvidence (ICLR 2026): 284 questions from 100 Cochrane systematic reviews, in the harder open-corpus setting where every system must find the relevant studies in a pooled corpus. The protocol, hypotheses and statistics were committed to git before any system ran. Retrieval was tuned only on retrieval recall in folds grouped by Cochrane review, never on answer accuracy. All 13 arms share the same chunks, evidence budget, frozen prompt and reader model, three reader runs each: closed-book, BM25, dense, hybrid, hybrid with a cross-encoder reranker (the primary baseline), a HippoRAG 2 reimplementation, our system, an oracle ceiling, and five ablations including the same algorithm on an in-memory store.

The preregistered primary hypothesis was not supported. Accuracy was 0.567 ± 0.007 for our system and 0.609 ± 0.009 for the reranker baseline. The preregistered run-1 test gives a difference of -0.032, 95% cluster-bootstrap CI [-0.076, +0.012], exact McNemar p = 0.16. Over all three runs it is -0.042 [-0.077, -0.009]. Retrieval is saturated: the reranker is within noise of the oracle that is handed the gold studies (0.615). And the graph's notes to the reader hurt: on 133 questions with a tally of finding directions, accuracy was 0.629 with the tally and 0.659 without it. Turning graph traversal off was the best graph variant (0.589). Post-hoc and exploratory: HydraDB's own search at defaults scored 0.602 ± 0.016, close to the reranker without beating it.

HydraDB changed speed, not answers. The in-memory control produced byte-identical reader requests for every question and run. Graph retrieval took 64 ms at p50, against 1,749 ms for the reranker. Reader cost is about $0.002 per question.

The deployed backend replays all 284 questions with the same studies and the same verdict (284 of 284). A load test of 300 requests at concurrency 20 lost 40 on a fresh deployment before they reached the API; the rerun answered all 300, p95 633 ms. A fresh clone replays every number offline from a public cache: 11,050 of 11,076 records and every statistical comparison identical. Building on HydraDB surfaced two SelfGraph performance bugs, now approved issues with open fix PRs.

## Track

Medical

## Benchmark

MedEvidence (ICLR 2026, [arXiv 2505.22787](https://arxiv.org/abs/2505.22787)), Hugging Face `clcp/med-evidence` at revision `844757da1b09818b84fed23207c6764fbb08cc11`, file SHA-256 checked by the loader. All 284 questions, open-corpus setting (329 studies pooled), folds grouped by Cochrane review. Protocol: [PREREGISTRATION.md](https://github.com/Adwaitbytes/corroborate/blob/main/PREREGISTRATION.md), frozen in commit [`88cebe3`](https://github.com/Adwaitbytes/corroborate/commit/88cebe39e13a8c5af5429665d940ac136cae5337).

## Results summary

The preregistered primary hypothesis (HydraDB + SelfGraph more accurate than hybrid retrieval with a cross-encoder reranker) is **not supported**.

- Accuracy, 284 questions, mean ± sd of 3 runs: HydraDB + SelfGraph 0.567 ± 0.007; hybrid + reranker 0.609 ± 0.009; oracle ceiling 0.615 ± 0.009; closed-book floor 0.378 ± 0.013.
- Preregistered test (run 1): difference -0.032, 95% cluster-bootstrap CI [-0.076, +0.012], exact McNemar p = 0.16 (b / c = 12 / 21).
- Exploratory, mean of 3 runs: -0.042, 95% CI [-0.077, -0.009].
- H2 (bigger gain on multi-study questions) and H3 (higher study recall, 0.932 vs 0.945) not supported.
- Why: the reranker is within noise of the oracle (+0.006, 95% CI [-0.040, +0.050]), and the graph tally shown to the reader lowered accuracy on the 133 questions where it appeared (0.629 vs 0.659, exploratory). Graph traversal off scored 0.589 ± 0.018.
- Post-hoc, exploratory, not part of H1-H3 (deviation 7): HydraDB's built-in retrieval (SelfGraph `search` at its defaults, untuned) scored 0.602 ± 0.016 over 3 runs, study recall 0.895, retrieval p50 968.2 ms. Run 1 against the reranker: +0.021, 95% CI [-0.023, +0.064], McNemar p 0.405, so it does not beat it; against our graph walk: +0.053 [+0.004, +0.105], p 0.0135, single uncorrected tests. Details: [results/hydradb_native/SUMMARY.md](https://github.com/Adwaitbytes/corroborate/blob/main/results/hydradb_native/SUMMARY.md).
- HydraDB vs in-memory store: byte-identical reader requests; retrieval p50 64 ms (HydraDB) vs 156 ms (in memory) vs 1,749 ms (reranker).
- Cost: $0.0021 per question on `claude-haiku-5-5` (17,767 input and 671 output tokens); graph ingest $1.92 once.
- Production: parity 284 of 284 (same studies, same verdict); load test 300 requests at concurrency 20, first run 260 of 300 answered (40 never reached the API), rerun 300 of 300 with p50 485 ms, p95 633 ms, p99 764 ms.

Full tables: [results/RESULTS.md](https://github.com/Adwaitbytes/corroborate/blob/main/results/RESULTS.md), [results/ANALYSIS.md](https://github.com/Adwaitbytes/corroborate/blob/main/results/ANALYSIS.md).

## Deployed URL

https://corroborate.vercel.app

(API: https://corroborate-backend.vercel.app/api/check; parity: https://corroborate-backend.vercel.app/api/parity)

## Repository URL

https://github.com/Adwaitbytes/corroborate

## Harness folder

`bench/` (the evaluation harness: retrievers, graph build and retriever, reader, cache, statistics, report). Results in `results/`, protocol in `PREREGISTRATION.md`.

## Reproduce command

```sh
git clone https://github.com/Adwaitbytes/corroborate && cd corroborate
make data cache hydra-up graph-load eval   # offline replay of all 13 arms x 3 runs, no API key
make verify                                # lint, types, tests, README numbers, results rebuilt; ends in VERIFY PASS
```

Needs `uv`, `zstd` and Docker. A recorded fresh-clone run and its field-by-field diff are in [docs/REPRODUCE.md](https://github.com/Adwaitbytes/corroborate/blob/main/docs/REPRODUCE.md): 11,050 of 11,076 records identical and every statistical comparison identical. The 26 that differ are one question MedEvidence lists twice, which hit a cache race that is now fixed.

## Technical walkthrough video

https://github.com/Adwaitbytes/corroborate/releases/download/videos-v1/corroborate-walkthrough-face.mp4

3:51, presented on camera by Adwait Keshari in their own voice, from a script drafted with Claude Code. All product footage is real screen recording of the app, the harness and the result files. Captions follow the script.

## Launch video

https://github.com/Adwaitbytes/corroborate/releases/download/videos-v1/corroborate-launch.mp4

87 s, with an AI voiceover (Gemini TTS, voice Despina). Square cut: https://github.com/Adwaitbytes/corroborate/releases/download/videos-v1/corroborate-launch-square.mp4. Both videos: https://github.com/Adwaitbytes/corroborate/releases/tag/videos-v1

## X article

Launch thread on X (9 posts): https://x.com/AdwaitKeshari/status/2132631230265102797

Post tagging @hydra_db (the link in the form): https://x.com/AdwaitKeshari/status/2132773924106801351

Full article: [docs/X_ARTICLE.md](https://github.com/Adwaitbytes/corroborate/blob/main/docs/X_ARTICLE.md).

## SelfGraph contribution

Two performance bugs found while building on HydraDB, each filed with a failing fixture, measurements and a fix. Both issues are approved by a maintainer; both PRs are open and awaiting review, not merged.

- `check_answerable` reads every entity and relation in the namespace on HydraDB. One call took 485 s on our graph. The fix answers repeat checks from an in-memory index: at 10,000 relations, about 75 s to 2.5 s. Issue [#1597](https://github.com/hydra-db/selfgraph/issues/1597), PR [#1623](https://github.com/hydra-db/selfgraph/pull/1623).
- `search` and `retrieve` with `as_of` or `known_at` skip the seed index. At 10,000 entities the fix takes them from 7.3 to 8.0 s down to 3.5 to 3.7 s, and from 40,004 rows read to 14. Issue [#1598](https://github.com/hydra-db/selfgraph/issues/1598), PR [#1624](https://github.com/hydra-db/selfgraph/pull/1624).

A third problem (evidence upserts timing out during bulk load) was already covered upstream, so it was not filed again. Details: [oss/FILED.md](https://github.com/Adwaitbytes/corroborate/blob/main/oss/FILED.md).

## Go-to-market summary

The first buyer is the medical reviewer in pharma promotional (MLR) review, and the medical-communications agency that builds the reference pack behind each promotional piece. FDA has issued more than 100 warning and untitled letters on promotional claims since September 2025 ([Covington, Nov 2026](https://www.cov.com/news-and-insights/insights/2026/11/fda-advertising-and-promotion-enforcement-activities-update)), and Medical first-circulation approval is 66.7% ([Vodori 2025](https://www.vodori.com/blog/how-your-medical-legal-regulatory-review-compares-in-2025)). The wedge is a reference-pack integrity check that runs before MLR submission and attaches to Veeva PromoMats.

We do not sell on accuracy; the benchmark says we cannot. We sell the audit trail: verbatim quotes, dates, the graph path, as-of, abstention and deterministic replay. Model cost is about $0.002 per check on Haiku against a price hypothesis of $3 per claim (Team tier $25k a year for 10,000 checks). The roadmap the evidence supports: let the reranker choose the evidence and the graph attach the provenance, a hypothesis to be preregistered and tested. The 90-day plan has falsifiable milestones: 20 discovery calls, 3 design partners, 2 paid pilots. Full plan: [docs/GTM.md](https://github.com/Adwaitbytes/corroborate/blob/main/docs/GTM.md).

## Team

Adwait Keshari (solo). GitHub: [Adwaitbytes](https://github.com/Adwaitbytes).

## AI tools used

- **Claude Code (Anthropic)** was used throughout as a coding and writing assistant: harness and app code, tests, analysis scripts, documentation, and these form answers. Every number was checked against the committed result files, and `make verify` checks every README number automatically.
- **Claude Haiku (`claude-haiku-5-5`)** is part of the system under test: it extracts findings from study text once at ingest and is the frozen reader model for every benchmark arm. Every call is cached and published, so the evaluation replays without an API key.
- **Gemini TTS (Google)**, voice Despina, voiced the launch film. The voiceover is AI.
- **Tabi (Mistral Voxtral)** produced the narration of an [earlier walkthrough cut](https://github.com/Adwaitbytes/corroborate/releases/download/videos-v1/corroborate-walkthrough.mp4) as an AI clone of the author's voice. The submitted walkthrough uses the author's own voice and camera.
- Open models: Qwen3-Embedding-0.6B (embeddings) and `BAAI/bge-reranker-v2-m3` (the baseline's cross-encoder reranker).
