# Technical walkthrough: video script

Presenter: Adwait Keshari, on camera (picture-in-picture, bottom right) over a screen recording. His own voice, no AI voiceover. Target length 5:40, hard limit 6:00.

Every number spoken below is from `results/summary.json`, `results/analysis.json`, `docs/REPRODUCE.md` or `oss/`. Read them exactly as written here; do not round in our favour.

## Before recording

- Terminal font 18 pt or larger, browser zoom 125%.
- Pre-run slow commands (`make eval`, `/api/parity`, the load test); show their saved output and say so on camera.
- **Demo claims, checked against the live API on 15 Dec 2026; recheck on the day of recording:**
  - Claim A, for `as_of`: the "PJ vs PG · pancreatic fistula" example on `/check` ("Is the overall risk of postoperative pancreatic fistula higher, lower, or the same when comparing Pancreatojejunostomy (PJ) to Pancreatogastrostomy (PG)?"). With no date it lists six studies, 2005 to 2015, verdict *no difference*. With `as_of` 2014-12-31 the two 2015 studies leave the list and the verdict becomes *uncertain effect*.
  - Claim B, for abstention: the same claim with the `as_of` slider at its left end (2004-12-31, the year before the earliest study; checked through the API with 1950-01-01). No study survives the date filter, so the API answers "insufficient data" with cost $0 and no model call. Do not use an off-topic claim for this: retrieval still returns the nearest studies from the pool, and it is the reader, not the API, that abstains.
  - Claim C, a real loss: MedEvidence question 4 (chromoscopy vs conventional endoscopy, lesions detected; gold *higher*), which `hydragraph` answered *uncertain effect* while `hybrid_rerank` answered *higher* (README, "Why the graph system lost").

---

## 0:00 to 0:20 | Hook

**Screen:** Adwait full frame.

**Adwait:**
"I built a claim checker for clinical evidence on HydraDB and SelfGraph. Before I ran it, I wrote down that it would beat the best conventional retriever I could build. It didn't. In the next five minutes I'll show you the test, the result, why it lost, and what the product still does that matters."

## 0:20 to 0:50 | What it does and the benchmark

**Screen:** the README opening paragraph, then the MedEvidence paper's first page (arXiv 2505.22787).

**Adwait:**
"Corroborate takes a claim like 'drug A lowers pain compared with placebo', walks an evidence graph to the trial findings on that comparison, and answers with a verdict, a verbatim quote from each study, the dates, the graph path, or 'insufficient data'.

The test is MedEvidence, from ICLR 2026: 284 questions built from 100 Cochrane reviews. The paper hands the model the right studies. I ran the harder version, all 329 studies pooled, find them yourself, and kept the paper's setting as the ceiling."

## 0:50 to 1:20 | Preregistration

**Screen:** terminal, `git log --format='%h %ad %s' --date=iso -- PREREGISTRATION.md`, highlight `88cebe3 2026-12-14 03:11`. Then `git log --format='%h %ad %s' --date=iso -1 0a89f84` (scored runs, 23:35 the same day). Then the Hypotheses and Deviations sections of `PREREGISTRATION.md`.

**Adwait:**
"This commit froze the protocol before any system ran: dataset checksum, folds grouped by Cochrane review, the arms, one primary hypothesis and the statistics. The scored runs were committed about twenty hours later. Retrieval was tuned only on retrieval recall, never on answer accuracy. Five deviations are logged here, with reasons. The biggest: the reader is Claude Haiku, not Sonnet, to fit a fifty-dollar budget. Every arm uses the same reader."

## 1:20 to 1:45 | The arms

**Screen:** README results table, `hybrid_rerank` and `hydragraph` rows highlighted.

**Adwait:**
"Thirteen arms, three runs each. Same chunks, same prompt, same six-thousand-word evidence budget. The one I had to beat: BM25 plus dense, fused, then a cross-encoder reranker, tuned the same way as mine. Also plain BM25, dense, hybrid, a HippoRAG 2 reimplementation, closed-book as the floor, the oracle as the ceiling, and five ablations of my own system."

## 1:45 to 2:35 | The result and why

**Screen:** README "Preregistered tests" table. Then the "Ceiling and floor" table. Then the graph tally table.

**Adwait:**
"Here's the result. My system: 0.567, plus or minus 0.007 over three runs. The reranker: 0.609, plus or minus 0.009. The preregistered test on run one: a difference of minus 0.032, 95% interval minus 0.076 to plus 0.012, McNemar p 0.16. Not significant. Across all three runs it's minus 0.042, and that interval excludes zero. If anything, mine is slightly worse. The two secondary hypotheses failed too.

Why. First, retrieval was saturated. The oracle, which gets the gold studies handed to it, scored 0.615. The reranker is within 0.006 of that. There was nothing left to win by finding evidence better.

Second, what the graph told the reader hurt. On 133 questions it showed a tally of finding directions, and accuracy was 0.629 with the tally against 0.659 without it. The abstention hint caused 17 false 'insufficient data' answers on run one, against the baseline's 8."

## 2:35 to 3:05 | Ablations and HydraDB vs in-memory

**Screen:** README ablation table, then the "Trust, latency and cost" table with the retrieval latency column highlighted.

**Adwait:**
"The ablations point the same way. Turning graph traversal off, which removes the tally, was my best graph variant at 0.589. Turning vector seeding off dropped to 0.531, so the graph alone doesn't find enough evidence.

And the control: the same algorithm on an in-memory store instead of HydraDB. Byte-identical reader requests, for every question and every run. HydraDB changes speed, not answers. Retrieval p50 was 64 milliseconds, against 1,749 for the reranker on this laptop. Reader cost is about two tenths of a cent per question on Haiku."

## 3:05 to 4:05 | Live demo: quotes, as_of, abstention, and a loss

**Screen:** https://corroborate.vercel.app. Enter Claim A. Expand two study rows, then the graph path. Move `as_of` back to 2014, then to the slider's left end (Claim B). Then show Claim C's two answers from `results/hydragraph/run1.jsonl` and `results/hybrid_rerank/run1.jsonl` (question 4).

**Adwait:**
"This is what the graph is for. A claim, the verdict, and each study with a verbatim quote and its date. Every one of the 4,606 extracted findings has a quote that's an exact span of its source; thirteen that weren't got dropped. This is the path: intervention, comparator, outcome, study, what it found and whether it was significant.

Now `as_of`. I move the date back before the newest trial, and it leaves the list. That's the question a reviewer asks: what did we know when this claim was approved?

And before the first of these trials was published, there is nothing to go on. Insufficient data, no model call, zero studies.

And one it gets wrong. Chromoscopy against conventional endoscopy, lesions detected. Cochrane says higher. The graph's tally read one no difference, one lower, one higher, and my system said uncertain. The reranker said higher. That's the tally effect in one example."

## 4:05 to 4:25 | Parity and load test

**Screen:** terminal, saved output of `curl 'https://<backend>/api/parity?wait=...'` and of `app/loadtest/loadtest.py` (300 requests, concurrency 20).

**Adwait, if both result files exist (fill from them, then delete the fallback):**
"The deployed backend reruns all 284 questions through `/api/parity`: 284 of 284 retrievals and 284 of 284 verdicts match the scored run, zero errors. Load test, 300 requests at concurrency 20: the first run on a fresh deployment lost 40 requests to stalls that never reached our API; the rerun answered all 300, p50 485 milliseconds, p99 764. I am showing you both runs."

**Adwait, fallback if they do not exist:**
"The app has a `/api/parity` endpoint that reruns all 284 questions against the deployed backend and compares retrieval and verdicts with the committed results, and a load-test script. I haven't published production numbers from them yet, so I'm not quoting any."

## 4:25 to 4:50 | Reproduction from a fresh clone

**Screen:** `docs/REPRODUCE.md`, the abridged log block, then the `compare_replay.py` output.

**Adwait:**
"Every model call is cached by a hash of its full request, and the cache is public. From a fresh clone, with no API key, `make eval` replays all thirteen arms in about twelve minutes; a cache miss is an error. My replay matched 11,050 of 11,076 records exactly, and every statistical comparison. The other 26 are one question MedEvidence lists twice. Both copies were in flight at once and the cache kept one answer. That race is fixed now, and the committed results stay as scored."

## 4:50 to 5:10 | Upstream fixes

**Screen:** https://github.com/hydra-db/selfgraph/issues/1597, then /1598, then the before/after tables in `oss/pr-A.md` and `oss/pr-B.md`.

**Adwait:**
"Building on HydraDB, I hit two SelfGraph performance bugs. `check_answerable` reads the whole namespace; one call took 485 seconds on our graph. The fix takes a repeat check at ten thousand relations from about 75 seconds to 2.5. Time-travel reads skip the seed index; the fix takes them from about 8 seconds to under 4, and from 40,004 rows to 14. Both are filed with failing fixtures and fixes ready, waiting for maintainer approval."

## 5:10 to 5:40 | Go-to-market in 30 seconds

**Screen:** one slide: buyer, wedge, price, measured cost, next test.

**Adwait:**
"Who pays: medical reviewers in pharma promotional review, and the agencies that build their reference packs. FDA has sent more than a hundred letters on promotional claims since September 2025. I won't sell this on accuracy; the benchmark says I can't. I'd sell the audit trail: quotes, dates, path, `as_of`, abstention, and replay. Model cost is about two tenths of a cent a check, against a price hypothesis of three dollars. The next build lets the reranker choose the evidence and the graph attach the provenance. That's a hypothesis, and it gets preregistered too."

## 5:40 to 5:55 | Close

**Screen:** Adwait full frame, then end card: `github.com/Adwaitbytes/corroborate`, `corroborate.vercel.app`, "Adwait Keshari".

**Adwait:**
"The preregistration, code, every result file and the cache are in the repo. If a number I said doesn't match what `make eval` prints, that's a bug, and I want to hear about it. Thanks."

---

## Source notes for spoken numbers

| Spoken | Source |
|---|---|
| 0.567 ± 0.007, 0.609 ± 0.009, 0.615, 0.589, 0.531 | `results/summary.json`, `arms.*.accuracy` |
| -0.032, [-0.076, +0.012], p 0.16, 12 / 21 | `results/summary.json`, `comparisons` (hydragraph, all, primary) |
| -0.042, [-0.077, -0.009] | `results/analysis.json`, `primary_vs_baseline` |
| oracle within 0.006 | `results/analysis.json`, `headroom`; README "Ceiling and floor" |
| 133 questions, 0.629 vs 0.659 | `results/analysis.json`, `tally`; `results/ANALYSIS.md`, section 3 |
| 17 vs 8 false abstentions | `results/ANALYSIS.md`, section 2, all run-1 errors by type |
| 64 ms vs 1,749 ms retrieval p50 | `results/ANALYSIS.md`, section 5 |
| about $0.002 per question | `results/summary.json`, `hydragraph.cost_per_question` = 0.00211 |
| 4,606 findings, 13 dropped | `results/analysis.json`, `extraction` |
| 11,050 of 11,076, about 12 minutes | `docs/REPRODUCE.md` |
| 485 s, 75 s to 2.5 s, 8 s to under 4 s, 40,004 to 14 rows | `PREREGISTRATION.md` deviation 3; `oss/pr-A.md`; `oss/pr-B.md` (7.33 to 8.03 s before, 3.49 to 3.72 s after) |
| "More than a hundred letters since September 2025" | [Covington, Nov 2026](https://www.cov.com/news-and-insights/insights/2026/11/fda-advertising-and-promotion-enforcement-activities-update) |
| "$3 price hypothesis" | `docs/GTM.md`, section 8 |
