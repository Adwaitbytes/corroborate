# Corroborate: go-to-market

Author: Adwait Keshari. Written 14 Dec 2026. Sources checked the same day unless noted.

## Placeholders in this file

Benchmark results do not exist yet. Every `{{...}}` value below is filled from `results/` after the scored run, never by hand.

| Placeholder | Meaning | Source once filled |
|---|---|---|
| `{{ACC_OURS}}` | Arm 7 accuracy, 284 questions, mean of 3 runs | `results/summary` |
| `{{ACC_BASELINE}}` | Arm 5 (hybrid + reranker) accuracy | `results/summary` |
| `{{DELTA_CI}}` | Paired bootstrap 95% CI of the difference, clustered by review | `results/stats` |
| `{{ACC_MULTI_OURS}}`, `{{ACC_MULTI_BASELINE}}` | Accuracy on the 155 multi-study questions | `results/stats` |
| `{{INSUFF_PRECISION}}` | Precision of our "insufficient data" verdict | `results/stats` |
| `{{COST_PER_Q}}` | Measured online USD cost per question (reader + retrieval), arm 7 | `results/cost` |
| `{{INGEST_COST}}` | One-off extraction and load cost for the 329-study corpus | `results/cost` |
| `{{P50}}`, `{{P95}}` | Live API latency per claim | load test output |
| `{{GROSS_MARGIN}}` | Computed from the formula in section 7 | derived |

Labelled **ESTIMATE** means an assumption with the math shown. Everything else carries a source link.

---

## 1. One-paragraph summary

Corroborate checks a clinical claim against every study that compared the same two treatments on the same outcome, and returns a verdict with the studies, verbatim quotes, study dates and the graph path that produced it. It says "insufficient data" when the evidence does not support a call. The first buyer is the medical reviewer in pharma promotional review (MLR) and the medical-communications agency that builds the reference pack behind each promotional piece. The wedge is a **reference-pack integrity check** that runs before MLR submission and sits next to Veeva PromoMats, not in place of it.

## 2. What exists today vs roadmap

Buyers in regulated review punish overclaiming, so this list is explicit.

| Capability | Status |
|---|---|
| Verdict per comparison: higher / lower / no difference / uncertain effect / insufficient data | Built, benchmarked on MedEvidence |
| Every study on the comparison, with verbatim quotes and publication dates | Built |
| Graph path (Study, Finding, Intervention, Comparator, Outcome) per verdict | Built |
| `as_of` control: the verdict as the evidence stood on a past date | Built |
| Abstention ("insufficient data") as a first-class verdict | Built |
| `/api/parity`: rerun the full benchmark against the live deployment | Built |
| Claim extraction from a promo PDF or slide deck | Roadmap (days 15 to 45) |
| Retraction and expression-of-concern flags via Crossref + Retraction Watch | Roadmap (days 0 to 30) |
| Open-literature corpus beyond the 329 benchmark studies (PubMed / PMC OA) | Roadmap (days 15 to 60) |
| Immutable audit log export, corpus versioning, validation pack | Roadmap (days 30 to 60) |
| PromoMats export connector | Roadmap (days 60 to 90) |

## 3. Ideal customer profile and buyer titles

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

**ESTIMATE, serviceable market for the claim-check module (US/EU pharma only):** 300 mid-size accounts × $40k ACV = $12M, plus 50 large pharma × $250k = $12.5M, total about **$25M ARR**. Both ACVs are assumptions anchored on the pricing tiers in section 6. Agencies and Medical Information teams widen it, and they are not counted.

### Secondary: publisher research-integrity teams

| | |
|---|---|
| **Buyer titles** | Head of Research Integrity, Publishing Ethics Manager |
| **Use** | Check whether a submitted manuscript's claims about prior trials match what those trials found, at submission |
| **Evidence of budget** | Publishers fund the STM Integrity Hub, used by 35+ publishers and screening about 125k papers a month, flagging about 1,000 ([Times Higher Education](https://www.timeshighereducation.com/news/unseen-efforts-catch-paper-mill-outputs-bear-fruit)). More than 10,000 papers were retracted in 2023 ([Nature](https://media.nature.com/original/magazine-assets/d41586-023-03974-8/d41586-023-03974-8.pdf)). |
| **Why second** | Existing tools flag paper-level fraud signals; checking a citing claim against the cited evidence is a different job. The buying unit is smaller and slower than pharma. |

Not targeted now: clinicians (free, ad-funded incumbents, see section 4), science journalists (no budget), grant funders (slow procurement).

## 4. The pain, with sources

1. **Enforcement on promotional claims is rising.** Since September 2025 FDA has issued more than 100 warning and untitled letters on promotional claims, and 2026 is on pace for more than 50 letters against 5 in all of 2024 ([Covington, Nov 2026](https://www.cov.com/news-and-insights/insights/2026/11/fda-advertising-and-promotion-enforcement-activities-update); [AGG](https://www.agg.com/news-insights/publications/dont-stop-me-now-fda-opdp-signals-heightened-scrutiny-through-recent-wave-of-untitled-letters-targeting-dtc-ads/)). OPDP judges the "net impression" of a piece, so a claim can be literally true and still misleading ([AGG](https://www.agg.com/news-insights/publications/gimme-shelter-opdps-2026-letters-show-theres-no-shelter-from-fda-scrutiny-targeting-dtc-ads-that-obscure-risk/)). Checking a claim against the whole body of comparable trials, including the ones that disagree, is the direct answer to a net-impression standard.
2. **Medical and legal review is the bottleneck.** The average MLR job takes 14.8 days. First-circulation approval is 66.7% for Medical and 55.7% for Legal, the lowest of the reviewer groups ([Vodori 2025](https://www.vodori.com/blog/how-your-medical-legal-regulatory-review-compares-in-2025)).
3. **Volume keeps rising.** Veeva reports biopharma content volume rising year over year ([Veeva](https://www.veeva.com/?p=103766)). One outsourcer alone reports reviewing 6,000+ assets a year ([Freyr](https://freyrsolutions.com/regulatory-medical-review-of-ad-promo-material)).
4. **The labour is expensive.** Freelance medical writing runs about $113/hour and editing about $93/hour ([AMWA 2019 salary survey](https://info.amwa.org/hubfs/Offers/Salary-Survey-Infographics/salary_survey_infographics_2019.pdf)).
5. **General AI research tools fail the specific checks a reviewer needs.**
   - Cited sources do not support the answer: 50 to 90% of LLM responses were not fully supported, and sometimes contradicted, by their own cited sources, even with retrieval ([Stanford HAI on SourceCheckup](https://hai.stanford.edu/news/generating-medical-errors-genai-and-erroneous-medical-references)).
   - Retracted papers get cited without a flag. In a 21-paper test, Consensus cited 18, Ai2 ScholarQA 17, Perplexity 11 and Elicit 5 ([MIT Technology Review, Sept 2025](https://www.technologyreview.com/2025/09/23/1123897/ai-models-are-using-material-from-retracted-scientific-papers)).
   - Results change between runs ([Retraction Watch, Nov 2025](https://retractionwatch.com/2025-11-19/ai-unreliable-identifying-retracted-research-papers-study/)). Regulated review needs the same answer twice.

**ESTIMATE, value of one claim check:** assume 20 to 30 minutes of writer or reviewer time to find the reference, read the relevant section and check that nothing newer contradicts it. At $113/hour that is **$38 to $57 per claim**. Assume 10 to 20 claims per piece: **$380 to $1,130 of labour per piece** before any rework cycle. Both inputs are assumptions to validate in the first 20 discovery calls (section 9).

## 5. Incumbents and where they stop

| Tool | Public price | What it does well | Where it stops for claim substantiation |
|---|---|---|---|
| **scite** | Basic $20/mo, Pro $50/mo, Team $50/seat/mo ([scite pricing](https://scite.ai/pricing.md)) | Classifies citation statements as supporting or contrasting | Works at the citation-statement level. It does not group every trial on one intervention, comparator and outcome into a single verdict, and gives no abstention verdict. |
| **Consensus** | Pro about $12/mo annual, Deep $45/mo annual ([Consensus help center](https://intercom.help/consensus-d118a252369c/en/articles/10087865-subscription-plans)) | Fast consensus-style answers over papers | Cited 18 of 21 retracted papers in the MIT Technology Review test, 5 after adding retraction feeds ([MIT TR](https://www.technologyreview.com/2025/09/23/1123897/ai-models-are-using-material-from-retracted-scientific-papers)). Top-k retrieval: no guarantee every comparable trial was counted. |
| **Elicit** | Pro $49/user/mo, Scale $229/user/mo, Enterprise custom ([Elicit pricing](https://elicit.com/pricing)) | Structured extraction tables across papers for systematic reviews | Built for the reviewer doing the synthesis, not a per-claim verdict with audit trail. Still aggregating retraction sources per MIT TR. |
| **OpenEvidence** | Free to verified US clinicians, funded by pharma advertising ([Sacra](https://sacra.com/c/openevidence/)) | Clinician Q&A at point of care | Built for clinicians, not enterprise claim audit. An independent study found it the best of five tools but still producing hallucinations ([Healio, Nov 2026](https://www.healio.com/news/rheumatology/20261112/no-platform-is-errorfree-study-of-five-ai-tools-shows-all-require-clinician-oversight)). |
| **Perplexity** | Enterprise Pro $40/seat/mo, Enterprise Max $325/seat/mo ([Perplexity help](https://intercom.help/perplexity-ai/en/articles/10352986-pricing-and-payment-for-enterprise-pro)) | General web answers with citations | General web, no trial-level structure. Cited 11 of 21 retracted papers ([MIT TR](https://www.technologyreview.com/2025/09/23/1123897/ai-models-are-using-material-from-retracted-scientific-papers)). |
| **Veeva PromoMats, Claims Agent, Falcon MLR** | Not public (enterprise) | System of record for MLR. Claims Agent maps claims to supporting references; Falcon MLR reads labels and references to verify claims ([Veeva claims management](https://www.veeva.com/products/veeva-promomats/claims-management/), [Falcon MLR](https://www.veeva.com/products/veeva-falcon-mlr/)) | Its job is linking a claim to the references in the pack. It is not an adversarial check of whether other comparable trials, newer or older, point the other way. |

**Pricing gap:** research assistants sit at $12 to $50 per seat per month. None publishes a price per verified claim with an audit trail. That is our pricing frame.

**Platform risk:** Veeva owns the workflow and could build this. Mitigation: integrate rather than compete (export into PromoMats as an attached evidence report), and stay deeper on cross-study completeness, `as_of` and abstention than in-document linking needs to be.

## 6. Trust requirements and how we meet them

| Requirement | What we ship | Status |
|---|---|---|
| Quote-level citation | Every verdict lists each study with verbatim quote, study ID and date. No paraphrased evidence. | Built |
| Abstention | "Insufficient data" is a verdict. Its precision is reported: `{{INSUFF_PRECISION}}`. | Built, measured |
| Completeness | The verdict names every study the graph holds for the comparison, and the count. | Built |
| Reproducibility | Fixed corpus snapshot, cached model calls keyed by request hash, `make eval` replays offline | Built |
| Point-in-time view | `as_of` shows the verdict as the evidence stood on a date | Built |
| Retraction status | Crossref + Retraction Watch join per cited DOI ([Crossref](https://www.crossref.org/blog/news-crossref-and-retraction-watch/)) | Roadmap |
| Audit trail | Time-stamped log per check: user, input, corpus version, model version, graph path, output | Roadmap |
| Confidentiality | No training on customer drafts, SSO, single-tenant option, SOC 2 readiness | Roadmap |

**21 CFR Part 11 caveat.** Part 11 governs electronic records and signatures that FDA regulations require ([eCFR, 21 CFR Part 11](https://www.ecfr.gov/current/title-21/chapter-I/subchapter-A/part-11)). Corroborate is positioned as **decision support**: the reviewer makes the call and the system of record (PromoMats) holds the regulated record. If a customer attaches our report to an approval record, Part 11 controls (audit trail, validation, e-signature) may apply to that use. We will not claim Part 11 compliance until we have a validation pack and a customer's quality team has reviewed it. HIPAA is mostly out of scope: we process published literature and promotional copy, not patient data.

## 7. Pricing and unit economics

### Tiers

| Tier | Price | Includes | Who |
|---|---|---|---|
| **Researcher** | $49/user/month | 100 claim checks/month | HEOR analysts, systematic reviewers, writers. Priced at Elicit Pro parity ([Elicit](https://elicit.com/pricing)). |
| **Team** | $25k/year floor | 10,000 claim checks, then $3/claim | Med-comms agencies, mid-size biopharma medical review |
| **Enterprise** | $100k to $250k/year | Validation pack, SSO, single tenant, audit export, PromoMats connector | Large pharma |
| **Integrity API** | $0.25 to $1 per manuscript (ESTIMATE, to test) | Per-submission citation check | Publisher integrity teams |

**Why $3 a claim:** against an ESTIMATED $38 to $57 of labour per claim (section 4), the buyer's return is more than 10× even if we only save half the time.

### Our cost per claim

Measured, not assumed. The benchmark run records every model call and its token counts.

```
cost_per_claim  = reader_cost + retrieval_cost + infra_overhead
                = {{COST_PER_Q}}                       # measured online cost per MedEvidence question, arm 7
ingest_cost     = {{INGEST_COST}} for 329 studies      # one-off, amortised over every query
gross_margin    = (price_per_claim - cost_per_claim) / price_per_claim
                = (3.00 - {{COST_PER_Q}}) / 3.00 = {{GROSS_MARGIN}}
```

Caveat: one MedEvidence question is one comparison. A real promotional claim may need one to three comparisons, so production cost per claim is between 1× and 3× `{{COST_PER_Q}}` until measured on real reference packs.

**Margin sensitivity (ESTIMATE):** gross margin stays above 90% as long as cost per claim is below $0.30 (`(3.00 - 0.30) / 3.00 = 0.90`). The Team tier's effective price is $2.50/claim at full use (`$25,000 / 10,000`), so the same 90% line there is $0.25.

**Cost trap to avoid:** OpenAlex semantic search costs $1 per call ([OpenAlex pricing](https://help.openalex.org/access/pricing/)). Calling it per claim would wipe out the margin. We ingest the CC0 snapshot into our own graph once instead.

## 8. The wedge: reference-pack integrity check

**Input:** a promotional piece and the references the agency attached.
**Output, per claim:** the verdict from the graph, every study on that comparison (including ones not in the pack), quotes, dates, the graph path, and a status against the claim:

- **Consistent:** the pooled evidence points the way the claim says.
- **Inconsistent:** the pooled evidence points another way, or a study outside the pack disagrees.
- **Overstated:** the claim says "higher" where the evidence says "uncertain effect".
- **Insufficient data:** we abstain and say why.

**Where it runs:** at the agency or brand team, before MLR submission. The goal is to raise Medical first-circulation approval, currently 66.7% ([Vodori](https://www.vodori.com/blog/how-your-medical-legal-regulatory-review-compares-in-2025)).

**Why it complements PromoMats:** Claims Agent links a claim to a reference. We test that link against every comparable trial. Our report is exported as a document that attaches to the PromoMats job, so the reviewer's workflow does not change.

## 9. Distribution channels

1. **Founder-led sales to med-comms agencies.** Shortest procurement, direct pain, cost passes through to the pharma client. Adwait runs the first 20 conversations himself.
2. **Medical reviewers through professional societies.** DIA, MAPS (Medical Affairs Professional Society), ISMPP (medical publications), AMWA and EMWA (medical writing). Event dates to be checked per society.
3. **Veeva technology partner program.** A PromoMats export connector makes us a second check inside the existing workflow.
4. **Open benchmark as content.** The MedEvidence open-corpus results, the code and the preregistration are public. A reviewer can rerun them. Next: a public retraction test modelled on the 21-paper MIT Technology Review method ([MIT TR](https://www.technologyreview.com/2025/09/23/1123897/ai-models-are-using-material-from-retracted-scientific-papers)), once the retraction join ships.
5. **Publisher integrations.** Peer-review platforms already integrate integrity signals, for example Silverchair with Clear Skies ([Silverchair](https://www.silverchair.com/news/clear-skies-and-silverchair-partner-to-integrate-papermill-detection-and-journal-integrity-metrics-into-peer-review-workflows/)). The same path fits a citation check.

## 10. 90-day plan with falsifiable milestones

Each milestone has a pass line. If a line is missed, the listed decision follows.

| Days | Milestone | Pass line | If missed |
|---|---|---|---|
| 0 to 14 | Discovery | 20 calls held: 10 agency scientific directors, 6 pharma medical reviewers, 4 integrity editors. At least 8 of 16 pharma and agency contacts say reference checking takes 15+ minutes a claim. | If fewer than 8, the value-per-claim math is wrong: reprice around time per piece or move the primary ICP to Medical Information. |
| 0 to 30 | Retraction join and claim extraction | Crossref + Retraction Watch join live; claim extraction from PDF returns at least 90% of claims a human marks on 10 sample pieces | Ship without extraction (manual claim entry) and say so to design partners. |
| 0 to 30 | Golden set | 300 labelled claims from public promotional-style statements; precision, recall and abstention precision per verdict published | No pilot pitch until this exists. |
| 15 to 45 | Design partners | 3 unpaid design partners (2 agencies, 1 mid-size biopharma) running real reference packs under NDA, weekly accuracy review | If fewer than 2 agree, the wedge is wrong: test the publisher-integrity ICP next. |
| 30 to 60 | Trust pack | Audit log export, corpus versioning, intended-use statement, risk assessment, draft validation summary | Enterprise tier is not offered until done. |
| 45 to 75 | Paid pilots | 2 paid pilots at $10k to $15k for 3 months, each with an agreed metric (hours saved per piece or Medical first-circulation approval) | If zero convert, keep the free design partners and find out whether the blocker is price, trust or workflow. |
| 60 to 90 | Integration and pipeline | PromoMats export working; Veeva partner application filed; 10 qualified opportunities; 1 ISMPP or DIA abstract submitted | Push the connector to the next quarter; keep the standalone report. |

**North-star metric:** verdicts accepted unchanged by the reviewer, as a share of verdicts issued. Supporting metrics: claims checked per week, abstention precision, hours saved per piece.

## 11. Risks

| Risk | Likelihood | Mitigation |
|---|---|---|
| Veeva builds a cross-study check into PromoMats | Medium | Integrate early, stay deeper on completeness, `as_of` and abstention; be the neutral second check an agency can bring to any client. |
| The benchmark gain does not transfer to real promotional claims | Medium | The golden set (days 0 to 30) measures it before any paid pilot. |
| Buyers treat AI output as a regulated record and require validation before any use | High in large pharma | Lead with agencies and mid-size biopharma; position as decision support; build the validation pack before the enterprise tier. |
| Corpus coverage: a missing trial gives a wrong verdict | High outside the benchmark | Show the study count and the corpus snapshot on every verdict; abstain when coverage is thin; ingest PubMed/PMC OA and ClinicalTrials.gov. |
| Claim extraction errors upstream of the graph | Medium | Reviewer confirms extracted claims before checking; measure extraction recall on the golden set. |
| Price resistance at $3 per claim | Medium | The Team floor bundles 10k checks; test per-piece pricing in discovery. |
| Single founder | High | Design partners chosen for fast feedback; scope held to one wedge for 90 days. |
