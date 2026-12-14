# Corroborate: go-to-market

Author: Adwait Keshari. Rewritten 15 Dec 2026 around the scored results. Market sources checked 14 Dec 2026 unless noted.

Every benchmark number in this file comes from `results/summary.json`, `results/analysis.json` or `docs/REPRODUCE.md`. Every market number carries its source link. Anything labelled **ESTIMATE** is an assumption, with the math shown.

---

## 1. One-paragraph summary

Corroborate checks a clinical claim against the trials behind it and returns a verdict with each study, a verbatim quote from it, its publication date and the graph path that links the study to the claim. It says "insufficient data" when nothing in the evidence answers the claim, it can show the verdict as the evidence stood on any past date (`as_of`), and every result replays byte for byte from a cache. The first buyer is the medical reviewer in pharma promotional review (MLR) and the medical-communications agency that builds the reference pack behind each promotional piece. The wedge is a **reference-pack integrity check** that runs before MLR submission and sits next to Veeva PromoMats, not in place of it.

We do not sell this on accuracy. A preregistered test on 284 MedEvidence questions found that our graph retriever did not beat a tuned hybrid retriever with a reranker (section 2). What we sell is the audit trail around the answer: the quote, the date, the path, the abstention and the replay, at about $0.002 of model cost per check.

## 2. What the benchmark showed, and what it means for the product

Full detail: [README](../README.md), [results/RESULTS.md](../results/RESULTS.md), [results/ANALYSIS.md](../results/ANALYSIS.md). Protocol frozen before any system ran: [PREREGISTRATION.md](../PREREGISTRATION.md), commit [`88cebe3`](https://github.com/Adwaitbytes/corroborate/commit/88cebe39e13a8c5af5429665d940ac136cae5337).

| Measure | HydraDB + SelfGraph (`hydragraph`) | Hybrid + reranker (`hybrid_rerank`) | Oracle (gold studies handed over) |
|---|---|---|---|
| Accuracy, 284 questions, mean ± sd of 3 runs | 0.567 ± 0.007 | 0.609 ± 0.009 | 0.615 ± 0.009 |
| Study recall at a 6,000-word budget | 0.932 | 0.945 | 1.000 |
| Citation precision | 0.890 | 0.877 | 1.000 |
| "Insufficient data" precision | 0.601 | 0.766 | 0.775 |
| Retrieval latency p50 / p95, laptop | 64 / 366 ms | 1,749 / 2,391 ms | n/a |
| Model cost per question | $0.0021 | $0.0020 | $0.0011 |

**What the data show, exactly.**

- Preregistered primary test (run 1): difference -0.032, 95% cluster-bootstrap CI [-0.076, +0.012], exact McNemar p = 0.16. The test cannot tell the two apart.
- Exploratory, all three runs: difference -0.042, 95% CI [-0.077, -0.009]. On this view the graph system is slightly worse.
- So the honest summary is: **about 3 to 4 points below the reranker, not shown to be better, and possibly slightly worse.** We do not claim parity on accuracy.
- Retrieval is saturated here. The reranker sits within noise of the oracle (+0.006, 95% CI [-0.040, +0.050]), so no retriever had much room to win with this reader.
- The parts of the graph that spoke to the reader hurt. On the 133 questions where the reader saw a graph tally of finding directions, accuracy was 0.629 with it and 0.659 without it (Δ -0.030, 95% CI [-0.062, -0.006], exploratory). The abstention hint produced 17 false "insufficient data" calls on run 1 against the baseline's 8. Turning graph traversal off (which also removes the tally) scored 0.589 ± 0.018, the best graph variant.
- Neither system ever flipped a direction (said "higher" where the gold answer was "lower") on run 1. The errors are about calibration ("no difference" read as "uncertain"), not about pointing the wrong way.
- HydraDB itself changed latency, not answers: the same retriever on an in-memory store produced byte-identical reader requests for every question and run, with retrieval p50 156 ms in memory against 64 ms on HydraDB.

**What this means for positioning.** A buyer in regulated review does not pay for a 3-point accuracy edge on a public benchmark; they pay to reduce the time it takes to defend a claim and the risk of defending it wrongly. The graph's real contributions are the trust features in section 7. The benchmark says those features must not be fed to the reader as hints. It does not say they are worthless to a human reviewer, and it cannot: that is a product question the 90-day plan tests (section 11).

## 3. What exists today vs roadmap

Buyers in regulated review punish overclaiming, so this list is explicit.

| Capability | Status |
|---|---|
| Verdict per comparison: higher / lower / no difference / uncertain effect / insufficient data | Built, benchmarked on MedEvidence (section 2) |
| Each matched study with a verbatim quote and its publication date | Built. All 4,606 extracted findings carry a quote that is a verbatim span of its source chunk; 13 non-verbatim quotes were dropped at extraction |
| Graph path per study: intervention, comparator, outcome, study (year), finding direction and significance, flipped when a study reports the comparison the other way round | Built |
| `as_of`: the verdict as the evidence stood on a past date | Built |
| Abstention: "insufficient data" returned without calling the model when no study is dated on or before `as_of`; off-topic claims reach the reader, which abstains itself | Built |
| Deterministic replay: every model call cached by a hash of its full request; a fresh clone replays the full evaluation offline | Built, verified (section 7) |
| `/api/parity`: rerun the 284 questions against the deployed backend and compare retrieval and verdicts with the committed results | Built and live: 284 of 284 retrieval and verdict matches on the deployed backend |
| Reranked evidence selection with graph provenance attached (section 9) | Roadmap, a hypothesis to test |
| Claim extraction from a promo PDF or slide deck | Roadmap (days 15 to 45) |
| Retraction and expression-of-concern flags via Crossref + Retraction Watch | Roadmap (days 0 to 30) |
| Open-literature corpus beyond the 329 benchmark studies (PubMed / PMC OA) | Roadmap (days 15 to 60) |
| Immutable audit log export, corpus versioning, validation pack | Roadmap (days 30 to 60) |
| PromoMats export connector | Roadmap (days 60 to 90) |

> **Live production check** (HydraDB running inside the deployed backend on Vercel): `/api/parity` replayed all 284 benchmark questions and matched the committed scored run on 284 of 284 retrievals and 284 of 284 verdicts, with 0 errors ([../results/parity.json](../results/parity.json)). Load test, 300 requests at concurrency 20 ([../results/loadtest.json](../results/loadtest.json)): the first run on a freshly deployed backend completed 260 of 300 (40 failed as connection errors or timeouts that never reached the API; p50 707 ms, p95 7,993 ms, p99 9,629 ms over successes). The rerun completed 300 of 300 with 0 errors (p50 485 ms, p95 633 ms, p99 764 ms). The web app now retries a stalled call once after 30 s.

## 4. Ideal customer profile and buyer titles

### Primary: pharma promotional review (MLR) and the agencies that feed it

| | Pharma MLR | Medical-communications agency |
|---|---|---|
| **Account** | Mid-size biopharma running Veeva PromoMats; large pharma second | Scientific and medical-communications agencies building promotional and publication content for pharma clients |
| **User** | Medical reviewer, scientific content lead | Medical writer, editorial QC lead |
| **Economic buyer** | Director of Medical Review, Head of Promotional Review, Head of Medical Affairs Operations | Scientific Director, Head of Medical Writing |
| **Influencer / gatekeeper** | Regulatory ad-promo lead, PromoMats owner in marketing operations, IT validation lead | Client services lead (bills the work through to pharma) |
| **Trigger** | An OPDP letter in their therapeutic area, a launch with a heavy content calendar, low first-pass approval | A client complaint about a reference, a new launch account |
| **Why they buy fast or slow** | Slow: validation, procurement, security review | Faster: shorter procurement, cost passes through to the client |

The agency is the co-primary target because the buying cycle is shorter and the agency is the party blamed for a bad reference.

Account count, for sizing: Veeva reported **300+ emerging and mid-size biopharma customers on Vault PromoMats** in 2022 ([Veeva](https://www.veeva.com/resources/more-than-300-fast-growing-biopharmas-set-the-stage-for-launch-success-with-veeva-vault-promomats/)).

**ESTIMATE, serviceable market for the claim-check module (US/EU pharma only):** 300 mid-size accounts × $40k ACV = $12M, plus 50 large pharma × $250k = $12.5M, total about **$25M ARR**. Both ACVs are assumptions anchored on the pricing tiers in section 8. Agencies and Medical Information teams widen it, and they are not counted.

### Secondary: publisher research-integrity teams

| | |
|---|---|
| **Buyer titles** | Head of Research Integrity, Publishing Ethics Manager |
| **Use** | Check whether a submitted manuscript's claims about prior trials match what those trials found, at submission |
| **Evidence of budget** | Publishers fund the STM Integrity Hub, used by 35+ publishers and screening about 125k papers a month, flagging about 1,000 ([Times Higher Education](https://www.timeshighereducation.com/news/unseen-efforts-catch-paper-mill-outputs-bear-fruit)). More than 10,000 papers were retracted in 2023 ([Nature](https://media.nature.com/original/magazine-assets/d41586-023-03974-8/d41586-023-03974-8.pdf)). |
| **Why second** | Existing tools flag paper-level fraud signals; checking a citing claim against the cited evidence is a different job. The buying unit is smaller and slower than pharma. |

Not targeted now: clinicians (free, ad-funded incumbents, see section 6), science journalists (no budget), grant funders (slow procurement).

## 5. The pain, with sources

1. **Enforcement on promotional claims is rising.** Since September 2025 FDA has issued more than 100 warning and untitled letters on promotional claims, and 2026 is on pace for more than 50 letters against 5 in all of 2024 ([Covington, Nov 2026](https://www.cov.com/news-and-insights/insights/2026/11/fda-advertising-and-promotion-enforcement-activities-update); [AGG](https://www.agg.com/news-insights/publications/dont-stop-me-now-fda-opdp-signals-heightened-scrutiny-through-recent-wave-of-untitled-letters-targeting-dtc-ads/)). OPDP judges the "net impression" of a piece, so a claim can be literally true and still misleading ([AGG](https://www.agg.com/news-insights/publications/gimme-shelter-opdps-2026-letters-show-theres-no-shelter-from-fda-scrutiny-targeting-dtc-ads-that-obscure-risk/)).
2. **Medical and legal review is the bottleneck.** The average MLR job takes 14.8 days. First-circulation approval is 66.7% for Medical and 55.7% for Legal, the lowest of the reviewer groups ([Vodori 2025](https://www.vodori.com/blog/how-your-medical-legal-regulatory-review-compares-in-2025)).
3. **Volume keeps rising.** Veeva reports biopharma content volume rising year over year ([Veeva](https://www.veeva.com/?p=103766)). One outsourcer alone reports reviewing 6,000+ assets a year ([Freyr](https://freyrsolutions.com/regulatory-medical-review-of-ad-promo-material)).
4. **The labour is expensive.** Freelance medical writing runs about $113/hour and editing about $93/hour ([AMWA 2019 salary survey](https://info.amwa.org/hubfs/Offers/Salary-Survey-Infographics/salary_survey_infographics_2019.pdf)).
5. **General AI research tools fail the specific checks a reviewer needs.**
   - Cited sources do not support the answer: 50 to 90% of LLM responses were not fully supported, and sometimes contradicted, by their own cited sources, even with retrieval ([Stanford HAI on SourceCheckup](https://hai.stanford.edu/news/generating-medical-errors-genai-and-erroneous-medical-references)).
   - Retracted papers get cited without a flag. In a 21-paper test, Consensus cited 18, Ai2 ScholarQA 17, Perplexity 11 and Elicit 5 ([MIT Technology Review, Sept 2025](https://www.technologyreview.com/2025/09/23/1123897/ai-models-are-using-material-from-retracted-scientific-papers)).
   - Results change between runs ([Retraction Watch, Nov 2025](https://retractionwatch.com/2025-11-19/ai-unreliable-identifying-retracted-research-papers-study/)). Regulated review needs the same answer twice.

Our own benchmark adds a fact to item 5 rather than escaping it: the reader model gives the same label in all three runs on only 86% of questions for our system and 85% for the reranker baseline (`results/ANALYSIS.md`, section 6). That is why replay from a cache, not re-asking the model, is the reproducibility mechanism we sell.

**ESTIMATE, value of one claim check:** assume 20 to 30 minutes of writer or reviewer time to find the reference, read the relevant section and check that nothing newer contradicts it. At $113/hour that is **$38 to $57 per claim**. Assume 10 to 20 claims per piece: **$380 to $1,130 of labour per piece** before any rework cycle. Both inputs are assumptions to validate in the first 20 discovery calls (section 11).

## 6. Incumbents and where they stop

| Tool | Public price | What it does well | Where it stops for claim substantiation |
|---|---|---|---|
| **scite** | Basic $20/mo, Pro $50/mo, Team $50/seat/mo ([scite pricing](https://scite.ai/pricing.md)) | Classifies citation statements as supporting or contrasting | Works at the citation-statement level. It does not group the trials on one intervention, comparator and outcome into a single verdict, and gives no abstention verdict. |
| **Consensus** | Pro about $12/mo annual, Deep $45/mo annual ([Consensus help center](https://intercom.help/consensus-d118a252369c/en/articles/10087865-subscription-plans)) | Fast consensus-style answers over papers | Cited 18 of 21 retracted papers in the MIT Technology Review test, 5 after adding retraction feeds ([MIT TR](https://www.technologyreview.com/2025/09/23/1123897/ai-models-are-using-material-from-retracted-scientific-papers)). |
| **Elicit** | Pro $49/user/mo, Scale $229/user/mo, Enterprise custom ([Elicit pricing](https://elicit.com/pricing)) | Structured extraction tables across papers for systematic reviews | Built for the reviewer doing the synthesis, not a per-claim verdict with audit trail. |
| **OpenEvidence** | Free to verified US clinicians, funded by pharma advertising ([Sacra](https://sacra.com/c/openevidence/)) | Clinician Q&A at point of care | Built for clinicians, not enterprise claim audit. An independent study found it the best of five tools but still producing hallucinations ([Healio, Nov 2026](https://www.healio.com/news/rheumatology/20261112/no-platform-is-errorfree-study-of-five-ai-tools-shows-all-require-clinician-oversight)). |
| **Perplexity** | Enterprise Pro $40/seat/mo, Enterprise Max $325/seat/mo ([Perplexity help](https://intercom.help/perplexity-ai/en/articles/10352986-pricing-and-payment-for-enterprise-pro)) | General web answers with citations | General web, no trial-level structure. Cited 11 of 21 retracted papers ([MIT TR](https://www.technologyreview.com/2025/09/23/1123897/ai-models-are-using-material-from-retracted-scientific-papers)). |
| **Veeva PromoMats, Claims Agent, Falcon MLR** | Not public (enterprise) | System of record for MLR. Claims Agent maps claims to supporting references; Falcon MLR reads labels and references to verify claims ([Veeva claims management](https://www.veeva.com/products/veeva-promomats/claims-management/), [Falcon MLR](https://www.veeva.com/products/veeva-falcon-mlr/)) | Its job is linking a claim to the references in the pack. It is not an adversarial check of whether other comparable trials, newer or older, point the other way. |

**Pricing gap:** research assistants sit at $12 to $50 per seat per month. None publishes a price per verified claim with an audit trail. That is our pricing frame.

**What our benchmark does and does not say about incumbents.** We did not test any product above. Our baselines are open retrieval methods (BM25, dense, hybrid, hybrid with a cross-encoder reranker, a HippoRAG 2 reimplementation). The lesson that transfers is narrow: on this benchmark a well-tuned conventional retriever is already close to the ceiling, so a new entrant cannot win on "better retrieval" alone, and neither can we.

**Platform risk:** Veeva owns the workflow and could build this. Mitigation: integrate rather than compete (export into PromoMats as an attached evidence report), and stay deeper on cross-study grouping, `as_of`, abstention and replay than in-document linking needs to be.

## 7. Trust requirements and how we meet them

This is the product. Each row states what is built and what was measured.

| Requirement | What we ship | Evidence |
|---|---|---|
| Quote-level citation | Each study shown with a verbatim quote, study ID and publication date. No paraphrased evidence. | 4,606 of 4,606 kept quotes verbatim in their source chunk (case and whitespace normalised); 13 dropped at extraction (`results/ANALYSIS.md`, section 3) |
| Citation precision | The studies the reader cites are the relevant ones | 0.890 for `hydragraph`, 0.877 for `hybrid_rerank`, 1.000 for the oracle (means of 3 runs; descriptive, not tested) |
| Abstention | "Insufficient data" is a verdict. The API returns it without a model call when no retrieved study survives the date filter. In the pooled corpus retrieval always returns the nearest studies, so an off-topic claim reaches the reader, which answers "insufficient data" itself. | Measured: insufficient-data precision 0.601 (ours) vs 0.766 (baseline). Our abstention **hint** to the reader made it over-abstain; section 9 removes that hint |
| Point-in-time view | `as_of` drops studies published after the date, in the SelfGraph reads and in the dense fill | Built; studies loaded with publication date as SelfGraph event time |
| Graph path | Intervention, comparator, outcome, study (year), finding direction and significance, oriented to the claim | Built (`app/api/src/corroborate_api/core.py`, `bench/src/bench/graph/retriever.py`) |
| Reproducibility | Every model call cached by a hash of its full request; offline replay fails on any cache miss | Fresh-clone replay on 14 to 15 Dec 2026: 11,050 of 11,076 records identical outside timing fields, every preregistered comparison identical. The other 26 records are one duplicated MedEvidence question (ids 228 and 229) that hit a cache race, since fixed ([docs/REPRODUCE.md](REPRODUCE.md)) |
| Storage does not change answers | Same retriever on HydraDB and in memory | Byte-identical reader requests for every question and run |
| Retraction status | Crossref + Retraction Watch join per cited DOI ([Crossref](https://www.crossref.org/blog/news-crossref-and-retraction-watch/)) | Roadmap. Corroborate does not flag retracted studies today |
| Audit trail | Time-stamped log per check: user, input, corpus version, model version, graph path, output | Roadmap |
| Confidentiality | No training on customer drafts, SSO, single-tenant option, SOC 2 readiness | Roadmap |

**21 CFR Part 11 caveat.** Part 11 governs electronic records and signatures that FDA regulations require ([eCFR, 21 CFR Part 11](https://www.ecfr.gov/current/title-21/chapter-I/subchapter-A/part-11)). Corroborate is positioned as **decision support**: the reviewer makes the call and the system of record (PromoMats) holds the regulated record. If a customer attaches our report to an approval record, Part 11 controls (audit trail, validation, e-signature) may apply to that use. We will not claim Part 11 compliance until we have a validation pack and a customer's quality team has reviewed it. HIPAA is mostly out of scope: we process published literature and promotional copy, not patient data.

## 8. Pricing and unit economics

### Tiers

| Tier | Price | Includes | Who |
|---|---|---|---|
| **Researcher** | $49/user/month | 100 claim checks/month | HEOR analysts, systematic reviewers, writers. Priced at Elicit Pro parity ([Elicit](https://elicit.com/pricing)). |
| **Team** | $25k/year floor | 10,000 claim checks, then $3/claim | Med-comms agencies, mid-size biopharma medical review |
| **Enterprise** | $100k to $250k/year | Validation pack, SSO, single tenant, audit export, PromoMats connector | Large pharma |
| **Integrity API** | $0.25 to $1 per manuscript (ESTIMATE, to test) | Per-submission citation check | Publisher integrity teams |

**Why $3 a claim:** against an ESTIMATED $38 to $57 of labour per claim (section 5), the buyer's return is more than 10× even if we only save half the time. The price rests on time saved and the audit trail, not on an accuracy lead we do not have.

### Our cost per claim, measured

Measured on the benchmark run, `hydragraph` arm, means over 3 runs × 284 questions (`results/summary.json`). Reader model `claude-haiku-5-5` at $0.10 per million input tokens and $0.50 per million output tokens (`bench/src/bench/pricing.py`).

```
input tokens per question   = 17,767
output tokens per question  =    671
reader cost                 = 17,767 × $0.10/1e6 + 671 × $0.50/1e6
                            = $0.00178 + $0.00034 = $0.0021 per question   (summary.json: 0.00211)
retrieval model cost        = $0                    # no LLM in retrieval; local embedding model
ingest, one-off             = $1.92 for 329 studies (1,673 Haiku calls, 3.25M in / 3.19M out tokens)
                            = $0.0058 per study, $0.0068 per benchmark question amortised
```

The reranker baseline costs the same to read ($0.0020 per question, 16,742 input and 598 output tokens), because the reader's input tokens dominate cost for every retrieval arm. The cost argument is "cheap", not "cheaper than the alternative".

**ESTIMATE, infrastructure per check.** Vercel Container Runtime rates recorded in `infra/vercel/DECISION.md`: Active CPU $0.128 per hour, memory $0.0106 per GB-hour. Assume 1 s of CPU and 3 s in flight on a 4 GB instance: `1/3600 × 0.128 + 3/3600 × 4 × 0.0106 = $0.000036 + $0.000035 ≈ $0.0001` per check.

**ESTIMATE, cost per real claim.** One MedEvidence question is one comparison. A promotional claim may need one to three comparisons. With Haiku:

```
cost_per_claim = comparisons × (reader + infra)
               = 1 to 3 × ($0.0021 + $0.0001) = $0.0022 to $0.0066
```

If a customer requires a stronger reader, the same token counts at the Sonnet rate in `pricing.py` ($2.00 / $10.00 per million) give `17,767 × 2/1e6 + 671 × 10/1e6 = $0.0423` per comparison, so $0.042 to $0.127 per claim. We have not benchmarked Sonnet; this is a cost line only.

### Gross margin on model and infrastructure cost

```
gross_margin = (price_per_claim - cost_per_claim) / price_per_claim
```

| Tier, effective price per claim | Haiku, 1 comparison ($0.0022) | Haiku, 3 comparisons ($0.0066) | Sonnet-rate, 3 comparisons ($0.127, ESTIMATE) |
|---|---|---|---|
| Overage, $3.00 | 99.9% | 99.8% | 95.8% |
| Team at full use, $2.50 (`$25,000 / 10,000`) | 99.9% | 99.7% | 94.9% |
| Researcher at full use, $0.49 (`$49 / 100`) | 99.6% | 98.7% | 74.1% |

Model and hosting cost is not what decides margin here. **ESTIMATE, what does:** corpus ingest at scale (at $0.0058 per study, a 10,000-study therapeutic-area corpus is about $58 to extract once with Haiku), human QA of extraction on design-partner corpora, and validation and support for enterprise customers. Those costs sit outside the table and are the reason the Enterprise tier is priced at $100k and up.

**Cost trap to avoid:** OpenAlex semantic search costs $1 per call ([OpenAlex pricing](https://help.openalex.org/access/pricing/)). Calling it per claim would wipe out the margin. We ingest the CC0 snapshot into our own graph once instead.

## 9. Product roadmap the evidence supports

The benchmark gives three findings that change the build plan. Each item below is a hypothesis with a test, not a result.

1. **Select evidence with the reranker, use the graph for structure.** The reranker chose evidence best (0.609, within noise of the oracle). The graph's value is the path, the dates, the quote and the grouping by comparison. Proposed design: `hybrid_rerank` picks the passages the reader sees; after the reader answers, the graph attaches path, quote, date and `as_of` to each cited study. If the graph never touches the reader's input, the reader request is identical to the baseline's and accuracy is the baseline's by construction. **Test:** rerun the benchmark with this arm and confirm byte-identical reader requests to `hybrid_rerank`; then measure the share of cited studies the graph can attach a path and quote to (target at least 0.90, unmeasured today).
2. **Show the tally to the human, not the model.** The direction tally lowered accuracy when the reader saw it (Δ -0.030 on 133 questions, exploratory). It is still useful to a reviewer as a list of what each study found. **Test:** in design-partner sessions, record whether reviewers change a verdict after reading the per-study list, and whether the change agrees with their final decision.
3. **Abstain from structure, not from a hint.** The abstention note made the reader abstain on answerable questions (17 false abstentions vs 8). The API's hard abstention (no retrieved study dated on or before `as_of`) does not involve the reader; today, off-topic claims still do. **Test:** on MedEvidence, measure insufficient-data precision and recall of the hard rule alone against the reranker reader's 0.766 / 0.746.
4. **Latency budget.** Reranking costs 1,749 ms p50 of retrieval on a laptop against 64 ms for the graph retriever. End-to-end latency is dominated by the reader call (about 3 s p50) either way. **Test:** load-test the combined design on the deployed backend before offering it.
5. **A harder corpus.** All systems searched only the 329 studies the benchmark cites, so nearly everything retrieved was on topic. Real reference checking runs over the open literature, where completeness and dates matter more. **Test:** a preregistered rerun on a corpus that adds off-topic and newer PubMed studies, with the same arms.

Any new benchmark claim is preregistered before it is scored, as this one was.

## 10. The wedge: reference-pack integrity check

**Input:** a promotional piece and the references the agency attached.
**Output, per claim:** a verdict, each matched study (including ones not in the pack), verbatim quotes, publication dates, the graph path, and a status against the claim:

- **Consistent:** the evidence points the way the claim says.
- **Inconsistent:** the evidence points another way, or a study outside the pack disagrees.
- **Overstated:** the claim says "higher" where the evidence says "uncertain effect".
- **Insufficient data:** we abstain and say why.

The verdict is a draft for the reviewer. On our benchmark the reader matched the Cochrane authors' conclusion about 6 times in 10 at best (oracle 0.615), and the commonest disagreement was "no difference" against "uncertain effect". The reviewer's time goes to checking our quotes and dates, which is faster than finding them.

**Where it runs:** at the agency or brand team, before MLR submission. The goal is to raise Medical first-circulation approval, currently 66.7% ([Vodori](https://www.vodori.com/blog/how-your-medical-legal-regulatory-review-compares-in-2025)).

**Why it complements PromoMats:** Claims Agent links a claim to a reference. We show what the other comparable trials say and when they were published. Our report is exported as a document that attaches to the PromoMats job, so the reviewer's workflow does not change.

## 11. Distribution channels

1. **Founder-led sales to med-comms agencies.** Shortest procurement, direct pain, cost passes through to the pharma client. Adwait runs the first 20 conversations himself.
2. **Medical reviewers through professional societies.** DIA, MAPS (Medical Affairs Professional Society), ISMPP (medical publications), AMWA and EMWA (medical writing). Event dates to be checked per society.
3. **Veeva technology partner program.** A PromoMats export connector makes us a second check inside the existing workflow.
4. **The open benchmark, including the null result.** The preregistration, code, every result file and the replay cache are public. A buyer's quality team can rerun every number offline. A vendor that publishes where it lost is easier to believe on where it did not.
5. **Publisher integrations.** Peer-review platforms already integrate integrity signals, for example Silverchair with Clear Skies ([Silverchair](https://www.silverchair.com/news/clear-skies-and-silverchair-partner-to-integrate-papermill-detection-and-journal-integrity-metrics-into-peer-review-workflows/)). The same path fits a citation check.

## 12. 90-day plan with falsifiable milestones

Each milestone has a pass line. If a line is missed, the listed decision follows.

| Days | Milestone | Pass line | If missed |
|---|---|---|---|
| 0 to 14 | Discovery | 20 calls held: 10 agency scientific directors, 6 pharma medical reviewers, 4 integrity editors. At least 8 of 16 pharma and agency contacts say reference checking takes 15+ minutes a claim, and at least 8 say a per-study quote, date and path list would change how they check. | If fewer than 8 on time, the value-per-claim math is wrong: reprice per piece or move the primary ICP to Medical Information. If fewer than 8 on the audit trail, the trust positioning is wrong: stop and re-scope before building more. |
| 0 to 21 | Reranker-plus-provenance arm (section 9, item 1) | Preregistered before scoring. Reader requests byte-identical to `hybrid_rerank` for all 284 questions, and a path plus verbatim quote attached to at least 90% of cited studies | If under 90%, the graph cannot back the reranker's citations; ship quotes and dates only and drop the path from the pitch. |
| 0 to 30 | Retraction join and claim extraction | Crossref + Retraction Watch join live; claim extraction from PDF returns at least 90% of claims a human marks on 10 sample pieces | Ship without extraction (manual claim entry) and say so to design partners. |
| 0 to 30 | Golden set | 300 labelled claims from public promotional-style statements; precision, recall and abstention precision per verdict published, with the same CI method as MedEvidence | No pilot pitch until this exists. |
| 0 to 30 | Production parity and load test | `results/parity.json` and `results/loadtest.json` committed from the deployed backend: retrieval and verdict matches out of 284, and 300 requests at concurrency 20 with error count and p50 / p95 / p99 | Met on 15 Dec 2026: parity 284/284; load test first run 260/300, rerun 300/300. |
| 15 to 45 | Design partners | 3 unpaid design partners (2 agencies, 1 mid-size biopharma) running real reference packs under NDA, weekly accuracy review | If fewer than 2 agree, the wedge is wrong: test the publisher-integrity ICP next. |
| 30 to 60 | Trust pack | Audit log export, corpus versioning, intended-use statement, risk assessment, draft validation summary | Enterprise tier is not offered until done. |
| 45 to 75 | Paid pilots | 2 paid pilots at $10k to $15k for 3 months, each with an agreed metric (hours saved per piece or Medical first-circulation approval) | If zero convert, keep the free design partners and find out whether the blocker is price, trust or workflow. |
| 60 to 90 | Integration and pipeline | PromoMats export working; Veeva partner application filed; 10 qualified opportunities; 1 ISMPP or DIA abstract submitted | Push the connector to the next quarter; keep the standalone report. |

**North-star metric:** verdicts accepted unchanged by the reviewer, as a share of verdicts issued. Supporting metrics: minutes per claim checked, quotes the reviewer had to correct, abstention precision.

## 13. Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| Buyers expect an accuracy lead and we do not have one | Known | Lead with the measured result and the audit trail; never quote an accuracy number without its baseline and CI. |
| Reviewers do not value the path and quotes enough to pay | Medium | The day 0 to 14 discovery pass line tests this before more build. |
| Veeva builds a cross-study check into PromoMats | Medium | Integrate early, stay deeper on cross-study grouping, `as_of`, abstention and replay; be the neutral second check an agency can bring to any client. |
| Benchmark results do not transfer to real promotional claims | High | The golden set (days 0 to 30) measures it before any paid pilot. |
| Buyers treat AI output as a regulated record and require validation before any use | High in large pharma | Lead with agencies and mid-size biopharma; position as decision support; build the validation pack before the enterprise tier. |
| Corpus coverage: a missing trial gives a wrong verdict | High outside the benchmark | Show the study count and the corpus snapshot on every verdict; abstain when coverage is thin; ingest PubMed/PMC OA and ClinicalTrials.gov. |
| Claim extraction errors upstream of the check | Medium | Reviewer confirms extracted claims before checking; measure extraction recall on the golden set. |
| Price resistance at $3 per claim | Medium | The Team floor bundles 10k checks; test per-piece pricing in discovery. |
| Single founder | High | Design partners chosen for fast feedback; scope held to one wedge for 90 days. |
