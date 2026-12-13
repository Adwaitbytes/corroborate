# Technical walkthrough: video script

Presenter: Adwait Keshari, on camera (picture-in-picture, bottom right) over a screen recording. His own voice, no AI voiceover. Target length 5:30, hard limit 6:00.

## Placeholders

Fill from `results/` and the load test before recording. If a result goes the other way, change the line that reads it out; do not change the order of the video.

| Placeholder | Meaning |
|---|---|
| `{{ACC_OURS}}`, `{{SD_OURS}}` | Arm 7 accuracy, mean and sd over 3 runs |
| `{{ACC_BASELINE}}`, `{{SD_BASELINE}}` | Arm 5 accuracy, mean and sd |
| `{{DELTA}}`, `{{DELTA_CI}}`, `{{MCNEMAR_P}}` | Primary comparison |
| `{{ACC_MULTI_OURS}}`, `{{ACC_MULTI_BASELINE}}`, `{{ACC_SINGLE_OURS}}`, `{{ACC_SINGLE_BASELINE}}` | H2 slices |
| `{{RECALL_OURS}}`, `{{RECALL_BASELINE}}` | H3 |
| `{{ACC_CLOSED}}`, `{{ACC_ORACLE}}`, `{{ACC_HIPPORAG}}` | Other arms |
| `{{ACC_GRAPH_OFF}}`, `{{ACC_AGG_OFF}}`, `{{ACC_SEED_OFF}}`, `{{ACC_ABSTAIN_OFF}}`, `{{ACC_INMEM}}` | Ablations |
| `{{INSUFF_PRECISION}}`, `{{INSUFF_RECALL}}` | Abstention quality |
| `{{COST_PER_Q}}`, `{{P50}}`, `{{P95}}`, `{{P99}}` | Cost and latency |
| `{{LOAD_N}}`, `{{LOAD_ERRORS}}` | Load test: requests at concurrency 20, error count |
| `{{PARITY_MATCH}}` | Parity run: questions where live verdict equals benchmark verdict, out of 284 |
| `{{DEMO_CLAIM}}` | The demo claim, picked so that moving `as_of` before its newest study really changes the verdict (verify before recording); chosen from a multi-study question the system got right and the baseline got wrong (and one it got wrong, for honesty) |
| `{{DEMO_URL}}` | Deployed app |

Recording notes:
- Terminal font 18pt or larger, browser zoom 125%.
- Pre-run the slow commands; show their saved output and say so on camera.
- Read numbers exactly as the results file prints them.

---

## 0:00 to 0:25 | Hook

**Screen:** Adwait full frame, then cut to the Corroborate app with a claim already entered.

**Adwait:**
"Most retrieval systems answer an evidence question by finding a passage that looks right. But 'is drug A better than drug B' is not a passage question. You need every trial that compared them, counted. I built Corroborate on HydraDB and SelfGraph to do that, and in the next five minutes I'll show you how I tested it, where it wins, where it doesn't, and the live system."

## 0:25 to 1:05 | Benchmark choice and why it is fair

**Screen:** `PREREGISTRATION.md`, Data section. Then the MedEvidence paper's first page (arXiv 2505.22787).

**Adwait:**
"The benchmark is MedEvidence, from ICLR 2026. 284 questions built from 100 Cochrane systematic reviews. The gold answer is what the review authors concluded: higher, lower, no difference, uncertain, or insufficient data.

I picked it for three reasons. Every gold label is public, so I score all 284, not a subset I chose. 155 questions need two to eleven studies, so it actually tests aggregation. And 81 questions have an uncertain or insufficient answer, so a system that always commits gets punished.

The paper hands models the right studies. I ran the harder version: all 329 studies pooled, find them yourself. The paper's setting is my ceiling arm."

## 1:05 to 1:35 | Preregistration commit

**Screen:** terminal, `git log --format='%H %ad %s' --date=iso -- PREREGISTRATION.md`, highlighting commit `88cebe3`. Then `git log --oneline` showing it precedes any system code. Then the Folds section of the file.

**Adwait:**
"Before any system touched the data, I committed this. Dataset checksum, the loader refuses any other bytes. Folds grouped by Cochrane review, so questions from the same review never split across tuning and test. Retrieval settings tuned only on retrieval recall in the other four folds, never on answer accuracy. One primary hypothesis: we beat the best baseline on all 284. Any change after this commit shows in git history, and the Deviations section lists it."

## 1:35 to 2:05 | The arms

**Screen:** a table slide (from the README) listing the 8 arms, primary baseline and primary system highlighted.

**Adwait:**
"Eight arms. Same chunks, same reader model, same prompt, same six-thousand-word evidence budget for all of them. Closed-book, to measure memorisation. BM25. Dense. Hybrid. Then the one I have to beat: hybrid plus a cross-encoder reranker, tuned the same way. HippoRAG 2 on the same extracted facts, so it's a fair graph-vs-graph comparison. Ours. And the oracle ceiling."

## 2:05 to 2:50 | Results and statistics

**Screen:** results table from `make eval` output. Then the bar chart with CIs for the multi-study and single-study slices.

**Adwait:**
"On all 284 questions: Corroborate {{ACC_OURS}}, plus or minus {{SD_OURS}} over three runs. The tuned hybrid with reranker: {{ACC_BASELINE}}, plus or minus {{SD_BASELINE}}. Difference {{DELTA}} points. Paired bootstrap 95% interval {{DELTA_CI}}, resampling whole Cochrane reviews. Exact McNemar p {{MCNEMAR_P}}.

The preregistered prediction was a tie on single-study questions and a gain on multi-study. Single-study: {{ACC_SINGLE_OURS}} vs {{ACC_SINGLE_BASELINE}}. Multi-study: {{ACC_MULTI_OURS}} vs {{ACC_MULTI_BASELINE}}. Study recall at the same budget: {{RECALL_OURS}} vs {{RECALL_BASELINE}}.

For scale: closed-book gets {{ACC_CLOSED}}, HippoRAG 2 {{ACC_HIPPORAG}}, and the oracle ceiling is {{ACC_ORACLE}}."

*(If H1 fails, replace the first paragraph with: "The primary hypothesis was not supported. Here is the number, and here is what the slices say about why.")*

## 2:50 to 3:20 | Ablations

**Screen:** ablation table, one row per switch.

**Adwait:**
"Ablations isolate each part. Graph traversal off: {{ACC_GRAPH_OFF}}. Finding aggregation off: {{ACC_AGG_OFF}}. Vector seeding off: {{ACC_SEED_OFF}}. Abstention check off: {{ACC_ABSTAIN_OFF}}, and here watch the insufficient-data class, because that's where it should move."

## 3:20 to 3:40 | Graph vs in-memory control

**Screen:** the in-memory row next to the HydraDB row, plus latency columns.

**Adwait:**
"And the control I care most about: the identical algorithm on a plain in-memory store. {{ACC_INMEM}}. I expected this to be close, and I'm saying so directly: if it matches, the accuracy comes from modelling evidence as a graph, not from the database. What HydraDB and SelfGraph add is what the product needs: time-aware reads, provenance on every fact, answerability checks, and one durable store that serves both the benchmark and the live app."

## 3:40 to 4:35 | Live demo, including as_of and abstention

**Screen:** `{{DEMO_URL}}`. Type `{{DEMO_CLAIM}}`. Verdict card appears. Expand the study list, then the graph path panel. Drag the `as_of` slider back. Then enter a claim with no supporting studies in the corpus.

**Adwait:**
"Here's a claim from a multi-study question. The verdict, then every study on this comparison, with the quote each one rests on and its date. This panel is the graph path: the intervention, comparator and outcome nodes, and each Finding.

Now `as_of`. I move the date back before the newest trial. The study drops out of the set and the verdict changes from what it is today to what it was then. That's the question a reviewer asks: is this claim still current?

And this claim has nothing in the corpus that compares these two things. It says insufficient data, tells you why, and shows zero studies. Abstention precision on the benchmark is {{INSUFF_PRECISION}}, recall {{INSUFF_RECALL}}.

One it gets wrong, so you can see the failure mode: [show the chosen error and its category from the error taxonomy]."

## 4:35 to 4:55 | /api/parity and the load test

**Screen:** terminal, `curl {{DEMO_URL}}/api/parity` (saved output, since it reruns all 284). Then the load test summary.

**Adwait:**
"The benchmark and the live app use the same data. `/api/parity` reruns all 284 questions against the deployed HydraDB. {{PARITY_MATCH}} of 284 match the benchmark verdict. Load test: {{LOAD_N}} requests at concurrency 20, {{LOAD_ERRORS}} errors, p50 {{P50}}, p95 {{P95}}, p99 {{P99}}. Online cost is {{COST_PER_Q}} per question."

## 4:55 to 5:15 | Limitations

**Screen:** Limitations section of the README.

**Adwait:**
"Limits, plainly. 284 questions is small, which is why every test is paired. 329 studies is a small corpus; the open literature is where coverage gaps will hurt. The gold labels are Cochrane judgement calls. Extraction is done by an LLM, and its errors are counted in the taxonomy. And retraction checking is not built yet."

## 5:15 to 5:45 | Who pays for this (GTM in 30 seconds)

**Screen:** one slide: ICP, wedge, price, cost per claim.

**Adwait:**
"Who needs this: medical reviewers in pharma promotional review, and the agencies that build their reference packs. FDA has sent more than a hundred letters on promotional claims since September 2025, and medical reviewers approve only two-thirds of pieces on first pass. The wedge is a reference-pack integrity check that runs before review and attaches to Veeva PromoMats. The pricing hypothesis is three dollars a claim against roughly forty to fifty dollars of a writer's time, and the measured cost per question is {{COST_PER_Q}}. Next ninety days: twenty discovery calls and three design partners.

Code, preregistration and every result file are in the repo. Thanks."

**Screen:** end card: repo URL `github.com/Adwaitbytes/corroborate`, demo URL, "Adwait Keshari".

---

## Source notes for spoken numbers

- "More than a hundred letters since September 2025": [Covington, Nov 2026](https://www.cov.com/news-and-insights/insights/2026/11/fda-advertising-and-promotion-enforcement-activities-update).
- "Two-thirds on first pass" (66.7% Medical first-circulation approval): [Vodori 2025](https://www.vodori.com/blog/how-your-medical-legal-regulatory-review-compares-in-2025).
- "Forty to fifty dollars of a writer's time": ESTIMATE, 20 to 30 minutes at $113/hour ([AMWA 2019](https://info.amwa.org/hubfs/Offers/Salary-Survey-Infographics/salary_survey_infographics_2019.pdf)) gives $38 to $57. Say "roughly" on camera.
- MedEvidence facts: [arXiv 2505.22787](https://arxiv.org/abs/2505.22787) and the pinned dataset in `PREREGISTRATION.md`.
