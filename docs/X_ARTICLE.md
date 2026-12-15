# X article

Author: Adwait Keshari. Every number below is taken from `results/summary.json`, `results/RESULTS.md`, `results/ANALYSIS.md`, `results/AUDIT.md`, `results/parity.json`, `results/loadtest.json`, `docs/REPRODUCE.md`, `PREREGISTRATION.md` and `SUBMISSION.md`. Recheck them against those files if anything is regenerated. Image slots point at files that exist in the repo. X does not take SVG uploads: export `docs/assets/efficiency.svg` to PNG before posting.

---

**Headline:** I bet a graph would beat RAG. I preregistered the bet. It lost.

**Subhead:** A preregistered test of HydraDB + SelfGraph against a tuned hybrid retriever on 284 MedEvidence questions: the null result, why it happened, and why the product still matters.

[IMAGE: docs/assets/banner-light.png]

---

I bet a knowledge graph would answer medical evidence questions more accurately than a well-tuned retriever. Before running a single system, I wrote the bet down, committed it to git, and fixed the statistics I would use to judge it.

It lost.

This is what I learned, what the graph still does that a vector index cannot, and why I am still building on it.

## The bet

A claim like "drug A lowers pain compared with placebo" is not answered by one passage. It is answered by every trial that compared A with placebo on pain, and by what each one found.

So for the HydraDB hackathon I built Corroborate. It parses a claim into intervention, comparator and outcome, walks an evidence graph stored in HydraDB through SelfGraph, and returns a verdict with a verbatim quote from each study, the study dates, the graph path, and an explicit "insufficient data" when nothing answers the claim.

My bet was that this structure would also make answers more accurate.

## The fair test

The benchmark is MedEvidence (ICLR 2026, [arXiv 2505.22787](https://arxiv.org/abs/2505.22787)): 284 questions built from 100 Cochrane reviews, five possible answers taken from the review authors' conclusions. The paper hands the model the relevant studies. I ran the harder version: all 329 studies pooled, and every system has to find the right ones itself.

The [preregistration](https://github.com/Adwaitbytes/corroborate/blob/main/PREREGISTRATION.md) was committed at 03:11 IST on 14 Dec 2026 (commit [`88cebe3`](https://github.com/Adwaitbytes/corroborate/commit/88cebe39e13a8c5af5429665d940ac136cae5337)). The scored runs landed that evening. It fixes the dataset checksum, five folds grouped by Cochrane review, the arms, one primary hypothesis and the tests.

Retrieval settings were tuned only on study recall in cross-fit folds, never on answer accuracy. Every arm got the same chunks, the same 6,000-word evidence budget, the same frozen prompt and the same reader, Claude Haiku.

The baseline was the strongest I could build: BM25 and dense retrieval fused, then reranked with a cross-encoder. Alongside it ran BM25, dense, hybrid, a HippoRAG 2 reimplementation, closed-book, an oracle, and five ablations of my system. Thirteen arms, three runs each.

[IMAGE: docs/screenshots/check-verdict-light.png]

## The result

The primary hypothesis failed.

Two numbers get confused here, so I label them every time. The preregistered test uses **run 1**. The table below uses the **mean of three runs**.

- **Preregistered test, run 1:** graph 0.567, reranked hybrid 0.599. Difference -0.032, 95% cluster-bootstrap CI [-0.076, +0.012], exact McNemar p = 0.16. 12 questions only mine got right, 21 only the baseline's. Not significant.
- **Exploratory, mean of three runs:** 0.567 against 0.609. Difference -0.042, CI [-0.077, -0.009]. If anything, the graph is slightly worse.

Both secondary hypotheses failed too. I predicted the graph would gain most on the 155 questions that need several studies. It was even there (-0.006) and lost on single-study questions (-0.062, Holm-adjusted p 0.42). I predicted higher study recall. It got 0.932 against 0.945.

| arm | accuracy, mean ± sd of 3 runs | retrieval p50 | on accuracy-latency frontier |
|---|---|---|---|
| oracle (gold studies handed over) | 0.615 ± 0.009 | 0.0 ms | ceiling |
| hybrid + reranker | 0.609 ± 0.009 | 1,749.0 ms | yes |
| BM25 | 0.592 ± 0.013 | 0.5 ms | yes |
| hybrid, no reranker | 0.581 ± 0.004 | 0.4 ms | yes |
| HydraDB + SelfGraph | 0.567 ± 0.007 | 64.5 ms | no |
| closed-book | 0.378 ± 0.013 | 0.0 ms | floor |

## It is not on the efficiency frontier either

I hoped the graph might at least buy accuracy cheaply. It does not.

Plot accuracy against retrieval latency and the graph sits off the frontier. BM25, hybrid, dense and HippoRAG 2 are each both more accurate and faster at retrieval. The reranker is the most accurate, at about 27 times the graph's retrieval latency. Many of these gaps are about one run-to-run sd, so the frontier ranks means, not settled differences. This chart is post-hoc and descriptive.

Online cost does not separate them: about $0.002 per question for every retrieval arm, all of it the reader call. The graph adds a one-time extraction of $1.92.

[IMAGE: docs/assets/efficiency.svg]

## Why it lost

**Retrieval was already saturated.** The oracle, which hands the reader the gold studies, scored 0.615. The reranker scored 0.609, within noise of it (+0.006, CI [-0.040, +0.050]). The reranker is worth 23 points over closed-book (0.378). Better retrieval than a good reranker buys almost nothing with this reader. There was no room to win on finding evidence.

**The graph's notes to the reader hurt.** Cross-fit tuning let the graph contribute only its single best-matched study, with dense retrieval filling the rest. So my system saw nearly the same passages as a dense retriever, plus two notes: a tally of finding directions ("3 studies: 1 no difference, 1 lower, 1 higher") and an abstention hint.

On the 133 questions with a tally, accuracy was 0.629 with it and 0.659 without it (exploratory, CI [-0.062, -0.006]). The tally counts every extracted finding, including secondary time points, so it looks more conflicted than the Cochrane synthesis. The abstention hint fired on 150 questions and produced 17 false "insufficient data" answers on run 1, against the baseline's 8. Turning graph traversal off, which removes the tally, was my best graph variant at 0.589.

**The errors are calibration, not direction.** Neither system ever answered "higher" where the gold said "lower". The biggest group of disagreements is "no difference" read as "uncertain effect". A missing relevant study explains only 7 of my 21 losses.

## What I disclosed after the fact

The preregistration logs seven deviations, each with a reason and a timestamp. The one I want to call out is deviation 6, because I disclosed it after scoring.

The protocol never said how to score a reader answer with no valid label. The code, committed before any scored run, scored it as "insufficient data". That happened on 33 of 11,076 answers. On the H1 test it helps my system by one question. Scoring every parse failure as wrong gives b / c = 12 / 22 and p = 0.12, against 12 / 21 and p = 0.16 as reported. The conclusion does not change, but you should not have to trust me on that.

## What the graph still does

None of this improves accuracy. It is what a reviewer sees, and it is in the product today.

- **A path per study:** intervention, comparator, outcome, study and year, finding direction and significance.
- **Verbatim quotes.** Every stored finding carries an exact span of its source text.
- **Time travel.** Studies are stored with their publication date as SelfGraph event time, so `as_of` shows what the evidence said on any past date.
- **Hard abstention.** When no study is dated on or before the `as_of` date, the API says "insufficient data" without calling the model.

A vector index with date metadata can filter passages by date. It does not say which trial finding a passage supports, in which direction, or that two differently worded interventions are the same node.

[IMAGE: docs/screenshots/as-of-2006-light.png]

## I audited the claims I make about trust

Saying "no leaks" is cheap, so I checked it. A post-hoc audit replays every study the graph returned for every question through the production `ClaimChecker`, at a grid of cutoff dates plus the day of and the day before each study's date.

- **7,208 as-of checks, 0 leaks.** No study dated after the cutoff came back. None was wrongly dropped.
- **975 abstentions, all 975 without a model call.**
- **4,606 of 4,606 finding quotes are verbatim** in their source chunk. 13 non-verbatim quotes were dropped at extraction.
- **18,327 graph edges, 0 unresolved.**

The audit runs in `make verify`, with no API key. It does not re-run HydraDB retrieval, and it does not cover synonym edges.

## HydraDB changed speed, not answers

The same retriever on an in-memory store produced byte-identical reader requests for every question and run. Retrieval p50 was 64 ms on HydraDB against 156 ms in memory, on my laptop.

## HydraDB's own retrieval did better than my graph walk

This part is post-hoc and exploratory, added after the preregistered analysis and outside H1 to H3. I wanted to know how HydraDB does when called the way a product user would call it, so I ran SelfGraph's built-in `search` on the same HydraDB 0.5.0 node at its default settings, untuned, with the same chunks, budget, reader and scoring.

- **Accuracy 0.602 ± 0.016** over three runs, against 0.609 ± 0.009 for the reranked hybrid and 0.567 ± 0.007 for my graph walk.
- **Against the reranker (run 1): +0.021**, 95% CI [-0.023, +0.064], McNemar p = 0.405. It does not beat it.
- **Against my graph walk (run 1): +0.053**, 95% CI [+0.004, +0.105], McNemar p = 0.0135. A single uncorrected test, not a preregistered one.
- Study recall 0.895, the lowest of the three. Retrieval p50 968.2 ms.

So the default HydraDB path was more accurate than the custom graph retriever I built on top of it. Full table: `results/hydradb_native/SUMMARY.md`.

## You can check all of it

Every model call is cached by a hash of its full request, and the cache is public. From a fresh clone, `make eval` replays all 13 arms × 3 runs offline in about 12 minutes, with no API key. My recorded replay matched 11,050 of 11,076 records exactly and every statistical comparison. The other 26 come from one question MedEvidence lists twice.

The live product runs the same thing. Its `/api/parity` endpoint replays all 284 questions through HydraDB inside the deployed backend: 284 of 284 retrievals and verdicts match the scored run. A 300-request load test at concurrency 20 answered all 300 on the rerun (p50 485 ms, p99 764 ms). The first run on a fresh deployment lost 40 requests to platform stalls, and that run is published too.

[IMAGE: docs/screenshots/parity-done-light.png]

## Fixes sent upstream

Building on HydraDB surfaced two SelfGraph performance problems. I filed both with failing fixtures and fixes.

- `check_answerable` reads the whole namespace on HydraDB. One call took 485 s on my graph. The fix takes a repeat check at 10,000 relations from about 75 s to 2.5 s.
- Time-travel reads skip the seed index. At 10,000 entities the fix takes `as_of` searches from 7.3 to 8.0 s down to 3.5 to 3.7 s, and from 40,004 rows read to 14.

A maintainer reproduced and approved both issues. The fixes are open as PRs [#1623](https://github.com/hydra-db/selfgraph/pull/1623) and [#1624](https://github.com/hydra-db/selfgraph/pull/1624), awaiting review, not merged.

## Why the product still matters

A medical reviewer in pharma promotional review does not pay for a 3-point accuracy edge on a public benchmark. They pay to defend a claim faster, and to avoid defending it wrongly.

That is what [/for-teams](https://corroborate.vercel.app/for-teams) lays out: the first users are medical reviewers and the medical-communications agencies that build the reference pack behind each promotional piece. The wedge is a reference-pack integrity check before review. It shows the quote, the date, the path and what the other comparable trials say. Model cost is about $0.002 per check.

I do not sell it on accuracy. The benchmark says I cannot.

## What I would do next

1. Let the reranker choose the evidence and let the graph attach path, quote and date to whatever the reader cites. That is a hypothesis, to be preregistered and tested.
2. Show the tally to the human, not the model.
3. Abstain from structure, not from a hint.
4. Rerun on a harder, open-literature corpus where completeness and dates matter more.

I expected to write a different post. This one is more useful.

Live: https://corroborate.vercel.app
For teams: https://corroborate.vercel.app/for-teams
Code and every result file: https://github.com/Adwaitbytes/corroborate
Preregistration: https://github.com/Adwaitbytes/corroborate/blob/main/PREREGISTRATION.md
Results: https://github.com/Adwaitbytes/corroborate/blob/main/results/RESULTS.md
SelfGraph PRs: https://github.com/hydra-db/selfgraph/pull/1623 and https://github.com/hydra-db/selfgraph/pull/1624

Adwait Keshari

---

## Posting checklist

- [ ] Export `docs/assets/efficiency.svg` to PNG for upload
- [ ] Recheck every number against the result files if anything is regenerated
- [ ] Recheck PRs #1623 and #1624 in case either merged
- [ ] Confirm https://corroborate.vercel.app and /for-teams load
