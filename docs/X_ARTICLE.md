# X article

Author: Adwait Keshari. Status: ready to post. Every number below is taken from `results/summary.json`, `results/analysis.json`, `docs/REPRODUCE.md` and `oss/`; recheck them against those files if anything is regenerated. The article body, headline to sign-off, is under 1,300 words.

---

**Headline:** We built a graph to check medical claims. It lost to a reranker. Here is everything we learned.

**Subhead:** A preregistered test of HydraDB + SelfGraph against a tuned hybrid retriever on 284 MedEvidence questions, the null result, why it happened, and what the graph still does that a vector index cannot.

---

## The pitch

A claim like "drug A lowers pain compared with placebo" is not answered by one passage. It is answered by every trial that compared A with placebo on pain, and by what each of them found. So I built Corroborate for the HydraDB hackathon. It parses a claim into intervention, comparator and outcome, walks an evidence graph stored in HydraDB through SelfGraph to the trial findings on that comparison, and answers with a verdict, a verbatim quote from each study, the study dates, the graph path, and an explicit "insufficient data" when nothing answers the claim.

My bet was that this structure would also make answers more accurate than a strong conventional retriever. I wrote the bet down before testing it.

## The fair test

The benchmark is MedEvidence ([ICLR 2026, arXiv 2505.22787](https://arxiv.org/abs/2505.22787)): 284 questions built from 100 Cochrane systematic reviews, with five possible answers (higher, lower, no difference, uncertain effect, insufficient data) taken from the review authors' conclusions. The paper hands the model the relevant studies. I ran the harder version: all 329 studies pooled, and every system has to find the right ones itself. The paper's setting became my ceiling arm.

Before any system ran, I committed a [preregistration](https://github.com/Adwaitbytes/corroborate/blob/main/PREREGISTRATION.md) (commit [`88cebe3`](https://github.com/Adwaitbytes/corroborate/commit/88cebe39e13a8c5af5429665d940ac136cae5337), 14 Dec 2026, 03:11 IST; the scored runs landed in [`0a89f84`](https://github.com/Adwaitbytes/corroborate/commit/0a89f846a1aab2f796086f08949faa117a40b7b5) that evening). It fixes the dataset checksum, five folds grouped by Cochrane review, the arms, one primary hypothesis and the statistics. Retrieval settings were tuned only on retrieval recall in held-out folds, never on answer accuracy. Every arm used the same chunks, the same 6,000-word evidence budget, the same frozen prompt and the same reader, Claude Haiku. Five deviations are logged in the file with reasons, including switching the reader from Sonnet to Haiku to fit a $50 budget.

The baseline I had to beat was the strongest I could build: BM25 and dense retrieval fused, then reranked with a cross-encoder (`bge-reranker-v2-m3`), tuned the same way. Alongside it: BM25, dense, hybrid without the reranker, a HippoRAG 2 reimplementation, closed-book, the oracle, and five ablations of my system. Thirteen arms, three runs each.

## The result

The primary hypothesis failed.

Accuracy over all 284 questions, mean ± sd of three runs: HydraDB + SelfGraph **0.567 ± 0.007**, hybrid + reranker **0.609 ± 0.009**. The preregistered test on run 1 gives a difference of **-0.032**, 95% cluster-bootstrap CI **[-0.076, +0.012]**, exact McNemar **p = 0.16** (12 questions only mine got right, 21 only the baseline's). Across all three runs, an exploratory comparison gives -0.042, CI [-0.077, -0.009]. If anything the graph is slightly worse.

The two secondary hypotheses failed too. I predicted the graph would gain most on the 155 questions that need several studies; it was even there (-0.006) and lost on single-study questions (-0.062, Holm-adjusted p 0.42). I predicted higher study recall; it was 0.932 against 0.945.

## Why it lost

**Retrieval was already saturated.** The oracle arm, which hands the reader the gold studies, scored 0.615. The reranker scored 0.609. The difference is +0.006, CI [-0.040, +0.050]. Retrieval of any kind is worth 23 points over closed-book (0.378), but better retrieval than a good reranker buys almost nothing with this reader on this benchmark. There was no room to win on finding evidence.

**The graph's notes to the reader hurt.** Cross-fit tuning chose to let the graph contribute only its single best-matched study, with dense retrieval filling the rest. So my system saw nearly the same passages as a dense retriever and differed mainly in two notes it passed the reader: a tally of finding directions ("3 studies: 1 no difference, 1 lower, 1 higher") and an abstention hint when question terms had no graph match. On the 133 questions with a tally, accuracy was 0.629 with it and 0.659 without it (Δ -0.030, CI [-0.062, -0.006], exploratory). The tally counts every extracted finding, including secondary time points, so it looks more conflicted than the Cochrane synthesis. The abstention hint fired on 150 questions and produced 17 false "insufficient data" answers against the baseline's 8. The ablation agrees: turning graph traversal off, which removes the tally, was my best graph variant at 0.589.

**The errors are calibration, not direction.** In the 33 questions where exactly one system was right, the biggest group is "no difference" read as "uncertain effect". Neither system ever answered "higher" where the gold said "lower". A missing relevant study explains only 7 of my 21 losses.

## What the graph still does

None of this improves accuracy. It is what a reviewer sees, and it is in the product today.

- **A path per study:** intervention, comparator, outcome, study and year, finding direction and significance, flipped when a study reports the comparison the other way round.
- **Verbatim quotes.** All 4,606 extracted findings carry a quote that is an exact span of its source text; 13 that were not got dropped.
- **Time travel.** Studies are stored with their publication date as SelfGraph event time, so `as_of` shows what the evidence said on any past date.
- **Hard abstention.** When no study is dated on or before the `as_of` date, the API says "insufficient data" without calling the model. An off-topic claim still retrieves the nearest studies from the pool, so it goes to the model, which answers "insufficient data" itself.

A vector index with date metadata can filter passages by date. It does not say which trial finding a passage supports, in which direction, or that two differently worded interventions are the same node.

HydraDB itself changed speed, not answers. The same retriever on an in-memory store produced byte-identical reader requests for every question and run. Retrieval p50 was 64 ms on HydraDB against 1,749 ms for the reranker on my laptop. Reader cost is about $0.002 per question on Haiku for every retrieval arm; extracting the graph cost $1.92 once.

## You can check all of it

Every model call is cached by a hash of its full request, and the cache is public. From a fresh clone, `make eval` replays all 13 arms × 3 runs offline in about 12 minutes, with no API key; a cache miss is an error. My recorded replay matched 11,050 of 11,076 records exactly and every statistical comparison. The other 26 are one question MedEvidence lists twice: both copies were sent at once and a cache race kept one answer. That race is now fixed, and the committed results stay as scored.

The live product runs the same thing. Its `/api/parity` endpoint replays all 284 questions through HydraDB inside the deployed backend: 284 of 284 retrievals and verdicts match the scored run. A 300-request load test at concurrency 20 answered all 300 on the rerun (p50 485 ms, p99 764 ms); the first run on a fresh deployment lost 40 requests to platform stalls that never reached the API, and that run is published too.

## Fixes sent upstream

Building on HydraDB surfaced two SelfGraph performance problems, filed with failing fixtures and ready fixes. `check_answerable` reads the whole namespace on HydraDB; one call took 485 s on our graph, and the fix takes a repeat check at 10,000 relations from about 75 s to 2.5 s ([#1597](https://github.com/hydra-db/selfgraph/issues/1597)). Time-travel reads skip the seed index; at 10,000 entities the fix takes `as_of` and `known_at` searches from 7.3 to 8.0 s down to 3.5 to 3.7 s, and from 40,004 rows read to 14 ([#1598](https://github.com/hydra-db/selfgraph/issues/1598)). A HydraDB maintainer reproduced and approved both; the fixes are open as PRs [#1623](https://github.com/hydra-db/selfgraph/pull/1623) and [#1624](https://github.com/hydra-db/selfgraph/pull/1624), awaiting review.

## What I would do next

1. Let the reranker choose the evidence and let the graph attach path, quote and date to whatever the reader cites. If the graph never touches the reader's input, accuracy equals the baseline's by construction. That is a hypothesis to test, not a result.
2. Show the tally to the human, not the model.
3. Abstain from structure, not from a hint.
4. Rerun on a harder, open-literature corpus where completeness and dates matter more, preregistered again.

I expected to write a different post. This one is more useful.

Code, preregistration and every result file: https://github.com/Adwaitbytes/corroborate
Live demo: https://corroborate.vercel.app

Adwait Keshari

---

## Image and table plan

| # | Placement | Asset | Source | Notes |
|---|---|---|---|---|
| 1 | Header image | Screenshot of the live demo: a verdict card with two study rows expanded (quote, date, graph path) | https://corroborate.vercel.app, real capture | No generated imagery. Crop to 1500 × 500 for the X header. |
| 2 | After "The fair test" | Screenshot of `git log --format='%h %ad %s' --date=iso -- PREREGISTRATION.md` in a terminal, highlighting `88cebe3` | Repo | Shows the protocol predates scoring. |
| 3 | After "The result" | Dot-and-whisker chart: accuracy mean ± sd for oracle, hybrid_rerank, bm25, hybrid, hipporag2, dense, hydragraph, closed_book, with hydragraph highlighted in the accent colour and the rest neutral | `results/summary.json` | Sorted by accuracy. Caption: "284 questions, 3 runs. Preregistered H1 not supported." |
| 4 | After "The result" | Table image of the H1 row: Δ -0.032, CI [-0.076, +0.012], b / c 12 / 21, McNemar p 0.163 | `results/RESULTS.md` | Plain table, same type as the chart. |
| 5 | In "Why it lost" | Two-bar chart: tally questions (n = 133), hydragraph 0.629 vs aggregation off 0.659, with the CI of the difference in the caption | `results/analysis.json` (`tally`) | Label "exploratory" on the chart. |
| 6 | In "What the graph still does" | Screen recording GIF, 6 s: dragging `as_of` back so a later study drops out; then a claim returning "insufficient data" | Live demo | Real capture only. |
| 7 | In "You can check all of it" | Terminal screenshot of the replay log tail: "39 of 39 arm-runs ... (0 live calls)" and the `compare_replay.py` summary | `docs/REPRODUCE.md` | Crop to the lines quoted in that file. |

Chart style: one typeface, neutral greys for baselines, one accent for `hydragraph`, error bars visible, y-axis starting at 0.3 with the break marked, direct labels instead of a legend.

## Posting checklist

- [ ] Recheck every number against `results/summary.json` and `results/analysis.json`
- [ ] Confirm https://corroborate.vercel.app loads and the `as_of` and abstention examples in image 6 still behave as shown
- [x] Production numbers added under "You can check all of it" (parity 284/284; load test first run 260/300, rerun 300/300)
- [x] #1597 and #1598 approved (15 Dec 2026); PRs #1623 and #1624 open. Recheck before posting in case either merged
- [ ] Add the walkthrough video link once uploaded
