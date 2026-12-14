// Everything on /for-teams comes from docs/GTM.md. Market figures keep the source GTM.md cites for them;
// anything GTM.md labels ESTIMATE carries `estimate: true` here and an Estimate chip on the page.

export type Source = { label: string; href: string };

const REPO = "https://github.com/Adwaitbytes/corroborate/blob/main";

export const GTM_URL = `${REPO}/docs/GTM.md`;

export const REPO_DOCS = {
  analysis: { label: "results/ANALYSIS.md", href: `${REPO}/results/ANALYSIS.md` },
  reproduce: { label: "docs/REPRODUCE.md", href: `${REPO}/docs/REPRODUCE.md` },
  preregistration: { label: "PREREGISTRATION.md", href: `${REPO}/PREREGISTRATION.md` },
} satisfies Record<string, Source>;

export const SOURCES = {
  vodori: {
    label: "Vodori 2025",
    href: "https://www.vodori.com/blog/how-your-medical-legal-regulatory-review-compares-in-2025",
  },
  covington: {
    label: "Covington, Nov 2026",
    href: "https://www.cov.com/news-and-insights/insights/2026/11/fda-advertising-and-promotion-enforcement-activities-update",
  },
  agg: {
    label: "AGG",
    href: "https://www.agg.com/news-insights/publications/dont-stop-me-now-fda-opdp-signals-heightened-scrutiny-through-recent-wave-of-untitled-letters-targeting-dtc-ads/",
  },
  amwa: {
    label: "AMWA 2019 salary survey",
    href: "https://info.amwa.org/hubfs/Offers/Salary-Survey-Infographics/salary_survey_infographics_2019.pdf",
  },
  stanford: {
    label: "Stanford HAI",
    href: "https://hai.stanford.edu/news/generating-medical-errors-genai-and-erroneous-medical-references",
  },
  mitTr: {
    label: "MIT Technology Review, Sept 2025",
    href: "https://www.technologyreview.com/2025/09/23/1123897/ai-models-are-using-material-from-retracted-scientific-papers",
  },
  veevaAccounts: {
    label: "Veeva",
    href: "https://www.veeva.com/resources/more-than-300-fast-growing-biopharmas-set-the-stage-for-launch-success-with-veeva-vault-promomats/",
  },
  veevaClaims: { label: "Veeva claims management", href: "https://www.veeva.com/products/veeva-promomats/claims-management/" },
  elicit: { label: "Elicit pricing", href: "https://elicit.com/pricing" },
  crossref: { label: "Crossref", href: "https://www.crossref.org/blog/news-crossref-and-retraction-watch/" },
  part11: { label: "eCFR, 21 CFR Part 11", href: "https://www.ecfr.gov/current/title-21/chapter-I/subchapter-A/part-11" },
} satisfies Record<string, Source>;

export type BuyerRow = { term: string; pharma: string; agency: string };

export const BUYERS: readonly BuyerRow[] = [
  {
    term: "Account",
    pharma: "Mid-size biopharma running Veeva PromoMats; large pharma second",
    agency: "Scientific and medical-communications agencies building promotional and publication content for pharma",
  },
  { term: "User", pharma: "Medical reviewer, scientific content lead", agency: "Medical writer, editorial QC lead" },
  {
    term: "Economic buyer",
    pharma: "Director of Medical Review, Head of Promotional Review, Head of Medical Affairs Operations",
    agency: "Scientific Director, Head of Medical Writing",
  },
  {
    term: "Gatekeeper",
    pharma: "Regulatory ad-promo lead, PromoMats owner in marketing operations, IT validation lead",
    agency: "Client services lead, who bills the work through to pharma",
  },
  {
    term: "Trigger",
    pharma: "An OPDP letter in their therapeutic area, a launch with a heavy content calendar, low first-pass approval",
    agency: "A client complaint about a reference, a new launch account",
  },
  {
    term: "Buying speed",
    pharma: "Slow: validation, procurement, security review",
    agency: "Faster: shorter procurement, cost passes through to the client",
  },
];

export type Pain = { figure: string; body: string; sources: Source[] };

export const PAINS: readonly Pain[] = [
  {
    figure: "14.8 days",
    body: "for the average MLR job. First-circulation approval is 66.7% for Medical and 55.7% for Legal, the lowest of the reviewer groups.",
    sources: [SOURCES.vodori],
  },
  {
    figure: "100+",
    body: "FDA warning and untitled letters on promotional claims since September 2025. 2026 is on pace for more than 50 letters, against 5 in all of 2024.",
    sources: [SOURCES.covington, SOURCES.agg],
  },
  {
    figure: "$113/h",
    body: "for freelance medical writing, and about $93/h for editing. Reference checking is skilled labour.",
    sources: [SOURCES.amwa],
  },
  {
    figure: "50–90%",
    body: "of LLM responses were not fully supported by their own cited sources, even with retrieval. Research assistants also cite retracted papers without a flag.",
    sources: [SOURCES.stanford, SOURCES.mitTr],
  },
];

export type Step = { title: string; body: string; built: string; next?: string };

export const WORKFLOW: readonly Step[] = [
  {
    title: "Claim",
    body: "The reviewer enters a claim from the piece: an intervention, a comparator and an outcome.",
    built: "Manual entry",
    next: "Extraction from a PDF or deck, days 15 to 45",
  },
  {
    title: "Trials",
    body: "The graph walks from the claim to every comparable trial finding, including studies that are not in the reference pack.",
    built: "329 benchmark studies",
    next: "PubMed and PMC open-access corpus, days 15 to 60",
  },
  {
    title: "Quote and date",
    body: "Each study comes back with a verbatim quote from its text and its publication date. No paraphrased evidence.",
    built: "Built",
  },
  {
    title: "Verdict or abstain",
    body: "Higher, lower, no difference or uncertain effect, or “insufficient data” when nothing answers the claim. The verdict is a draft for the reviewer.",
    built: "Built",
  },
  {
    title: "Audit trail",
    body: "The graph path per study, the as-of date, and every model call cached by a hash of its request, so a result replays byte for byte.",
    built: "Path, as-of and replay",
    next: "Time-stamped log export and corpus versioning, days 30 to 60",
  },
];

export const NOT_YET: readonly { item: string; when: string }[] = [
  { item: "Retraction and expression-of-concern flags (Crossref + Retraction Watch)", when: "Days 0 to 30" },
  { item: "Claim extraction from a promo PDF or slide deck", when: "Days 15 to 45" },
  { item: "Immutable audit log export, corpus versioning, validation pack", when: "Days 30 to 60" },
  { item: "PromoMats export connector", when: "Days 60 to 90" },
  { item: "SSO, single-tenant option, SOC 2 readiness, no training on customer drafts", when: "Roadmap" },
];

export type Tier = { name: string; price: string; includes: string; who: string; estimate?: boolean; source?: Source };

export const TIERS: readonly Tier[] = [
  {
    name: "Researcher",
    price: "$49/user/month",
    includes: "100 claim checks a month",
    who: "HEOR analysts, systematic reviewers, writers. Priced at Elicit Pro parity.",
    source: SOURCES.elicit,
  },
  {
    name: "Team",
    price: "$25k/year floor",
    includes: "10,000 claim checks, then $3 a claim",
    who: "Med-comms agencies, mid-size biopharma medical review",
  },
  {
    name: "Enterprise",
    price: "$100k to $250k/year",
    includes: "Validation pack, SSO, single tenant, audit export, PromoMats connector",
    who: "Large pharma. Not offered until the trust pack in the 90-day plan is done.",
  },
  {
    name: "Integrity API",
    price: "$0.25 to $1 per manuscript",
    includes: "Per-submission citation check",
    who: "Publisher research-integrity teams. Price to test.",
    estimate: true,
  },
];

/** `start` and `end` are days from the start of the plan. */
export type Milestone = { start: number; end: number; title: string; pass: string } & (
  | { missed: string; met?: never }
  | { met: string; missed?: never }
);

export const PLAN_DAYS = 90;

export const PLAN: readonly Milestone[] = [
  {
    start: 0,
    end: 14,
    title: "Discovery",
    pass: "20 calls held: 10 agency scientific directors, 6 pharma medical reviewers, 4 integrity editors. At least 8 of the 16 pharma and agency contacts say reference checking takes 15+ minutes a claim, and at least 8 say a per-study quote, date and path list would change how they check.",
    missed: "Fewer than 8 on time: the value-per-claim math is wrong, so reprice per piece or move to Medical Information. Fewer than 8 on the audit trail: stop and re-scope before building more.",
  },
  {
    start: 0,
    end: 21,
    title: "Reranker-plus-provenance arm",
    pass: "Preregistered before scoring. Reader requests byte-identical to the reranker baseline for all 284 questions, and a path plus verbatim quote attached to at least 90% of cited studies.",
    missed: "Under 90%: ship quotes and dates only and drop the path from the pitch.",
  },
  {
    start: 0,
    end: 30,
    title: "Retraction join and claim extraction",
    pass: "Crossref + Retraction Watch join live; claim extraction from PDF returns at least 90% of the claims a human marks on 10 sample pieces.",
    missed: "Ship without extraction (manual claim entry) and say so to design partners.",
  },
  {
    start: 0,
    end: 30,
    title: "Golden set",
    pass: "300 labelled claims from public promotional-style statements; precision, recall and abstention precision per verdict published, with the same CI method as MedEvidence.",
    missed: "No pilot pitch until this exists.",
  },
  {
    start: 0,
    end: 30,
    title: "Production parity and load test",
    pass: "Parity and load-test results committed from the deployed backend: matches out of 284, and 300 requests at concurrency 20 with errors and p50 / p95 / p99.",
    met: "Met on 15 Dec 2026: parity 284/284; load test first run 260/300, rerun 300/300.",
  },
  {
    start: 15,
    end: 45,
    title: "Design partners",
    pass: "3 unpaid design partners (2 agencies, 1 mid-size biopharma) running real reference packs under NDA, with a weekly accuracy review.",
    missed: "Fewer than 2 agree: the wedge is wrong, so test the publisher-integrity ICP next.",
  },
  {
    start: 30,
    end: 60,
    title: "Trust pack",
    pass: "Audit log export, corpus versioning, intended-use statement, risk assessment, draft validation summary.",
    missed: "The Enterprise tier is not offered until it is done.",
  },
  {
    start: 45,
    end: 75,
    title: "Paid pilots",
    pass: "2 paid pilots at $10k to $15k for 3 months, each with an agreed metric: hours saved per piece or Medical first-circulation approval.",
    missed: "Zero convert: keep the free design partners and find out whether the blocker is price, trust or workflow.",
  },
  {
    start: 60,
    end: 90,
    title: "Integration and pipeline",
    pass: "PromoMats export working; Veeva partner application filed; 10 qualified opportunities; 1 ISMPP or DIA abstract submitted.",
    missed: "Push the connector to the next quarter and keep the standalone report.",
  },
];
