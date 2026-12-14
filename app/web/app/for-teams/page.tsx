import { ArrowRight, ArrowUpRight } from "lucide-react";
import type { Metadata } from "next";

import { pageMetadata } from "@/app/page-metadata";
import Link from "next/link";
import { Fragment } from "react";

import {
  BUYERS,
  GTM_URL,
  NOT_YET,
  PAINS,
  PLAN,
  PLAN_DAYS,
  REPO_DOCS,
  SOURCES,
  type Source,
  TIERS,
  WORKFLOW,
} from "@/app/for-teams/content";
import { PageIntro } from "@/components/page-intro";
import { arrowNudge, linkButton } from "@/components/landing/link-button";
import { Chip, Eyebrow, INK_ACCENT, InkPanel, SectionHeading } from "@/components/ui/panel";
import {
  COMPARISONS_PER_CLAIM,
  INFRA_PER_CHECK_USD,
  PRICE_POINTS,
  READER_PRICE,
  costScenarios,
  formatCostUsd,
  formatMarginPct,
  grossMargin,
  readerCostUsd,
  readerTokens,
} from "@/lib/gtm";
import { PARITY, SUMMARY, formatP, formatUsd, primaryComparison, signed } from "@/lib/results";
import { cn } from "@/lib/utils";

export const metadata: Metadata = pageMetadata({ title: "For medical review teams", description: "Corroborate for medical reviewers and medical-communications agencies: who it is for, the job it does, why a reviewer could trust it, proposed pricing and the 90-day plan.", path: "/for-teams" });

type Tone = "page" | "ink";

function SourceLink({ source, tone = "page" }: { source: Source; tone?: Tone }) {
  return (
    <a
      href={source.href}
      target="_blank"
      rel="noopener noreferrer"
      className={cn(
        "inline-flex items-center gap-0.5 underline-offset-4 hover:underline focus-visible:rounded-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
        tone === "ink" ? INK_ACCENT : "text-primary",
      )}
    >
      {source.label}
      <ArrowUpRight className="size-3 shrink-0" aria-hidden />
      <span className="sr-only"> (opens in a new tab)</span>
    </a>
  );
}

function Sources({ sources, tone = "page", className }: { sources: Source[]; tone?: Tone; className?: string }) {
  return (
    <p className={cn("text-[12px] leading-relaxed", tone === "ink" ? "text-parchment/60" : "text-muted-foreground", className)}>
      {sources.length > 1 ? "Sources" : "Source"}:{" "}
      {sources.map((source, i) => (
        <Fragment key={source.href}>
          {i > 0 ? ", " : null}
          <SourceLink source={source} tone={tone} />
        </Fragment>
      ))}
    </p>
  );
}

/** GTM.md labels every assumption ESTIMATE; the page keeps the label wherever the number appears. */
function Estimate({ tone = "page" }: { tone?: Tone }) {
  return (
    <Chip className={cn("align-middle", tone === "ink" ? "border-parchment/30 text-parchment/75" : "border-foreground/25 text-muted-foreground")}>
      Estimate
    </Chip>
  );
}

const BODY = "text-[15px] leading-relaxed text-muted-foreground";

export default function ForTeamsPage() {
  const primary = primaryComparison(SUMMARY);
  const parity = PARITY.report;
  const tokens = readerTokens();
  const readerUsd = readerCostUsd(tokens, READER_PRICE);
  const inputUsd = (tokens.input * READER_PRICE.inputPerMtok) / 1e6;
  const outputUsd = (tokens.output * READER_PRICE.outputPerMtok) / 1e6;
  const scenarios = costScenarios(tokens);
  const baselineUsd = SUMMARY.arms[primary.baseline]?.cost_per_question.mean ?? null;
  const tokensFmt = (n: number) => Math.round(n).toLocaleString("en-US");
  const roundedReader = formatUsd(Math.round(readerUsd * 1e4) / 1e4);

  const proof = [
    {
      figure: "4,606 / 4,606",
      label: "Verbatim quotes",
      body: "Every kept quote is a verbatim span of its source text, up to case and whitespace. 13 that were not were dropped at extraction.",
      link: REPO_DOCS.analysis,
    },
    {
      figure: "Any date",
      label: "As of",
      body: "The verdict as the evidence stood on a past date. Studies published after it are dropped before the model reads anything.",
      internal: { href: "/check", label: "Try it on /check" },
    },
    {
      figure: "Insufficient data",
      label: "Abstention is a verdict",
      body: "Returned without a model call when no study is dated on or before the as-of date; off-topic claims reach the reader, which abstains itself. Measured abstention precision is 0.601, against 0.766 for the baseline.",
      link: REPO_DOCS.analysis,
    },
    {
      figure: "11,050 / 11,076",
      label: "Deterministic replay",
      body: "Records identical on a fresh-clone offline replay, every preregistered comparison unchanged. The other 26 come from one duplicated benchmark question that hit a cache race, since fixed.",
      link: REPO_DOCS.reproduce,
    },
    {
      figure: `${parity.both_match} / ${parity.total}`,
      label: "Production parity",
      body: `Benchmark questions whose retrieval and verdict on the deployed backend matched the committed run, with ${parity.errors} errors.`,
      internal: { href: "/parity", label: "See /parity" },
    },
    {
      figure: signed(primary.delta),
      label: "Open benchmark, including the loss",
      body: `Accuracy against a tuned hybrid retriever with a reranker, 95% CI ${signed(primary.ci_low)} to ${signed(primary.ci_high)}, p = ${formatP(primary.p_value)}. Not better, possibly slightly worse, and published anyway.`,
      link: REPO_DOCS.preregistration,
      internal: { href: "/benchmark", label: "See /benchmark" },
    },
  ];

  return (
    <>
      <PageIntro image="amphora" eyebrow="For teams · Go-to-market" title="Corroborate for medical review teams">
        A reference-pack integrity check that runs before MLR submission, next to Veeva PromoMats rather than in place of
        it. Each claim comes back with the trials behind it, a verbatim quote and date from each, and a verdict or an
        abstention.
      </PageIntro>

      <div className="container-x section-y space-y-28">
        <section aria-labelledby="who-heading">
          <SectionHeading
            id="who-heading"
            eyebrow="1 · Who it's for"
            title="Medical reviewers, and the agencies that build the reference pack"
          />
          <div className="mt-10 grid gap-6 md:grid-cols-2">
            {(
              [
                { key: "pharma", title: "Pharma promotional review (MLR)", note: "Primary" },
                {
                  key: "agency",
                  title: "Medical-communications agency",
                  note: "Co-primary: a shorter buying cycle, and the party blamed for a bad reference",
                },
              ] as const
            ).map((column) => (
              <article key={column.key} className="rounded-xl border bg-card p-6 sm:p-8">
                <Eyebrow>{column.note}</Eyebrow>
                <h3 className="mt-3 font-display text-[1.75rem] leading-[1.1] tracking-[-0.01em]">{column.title}</h3>
                <dl className="mt-6 divide-y border-t">
                  {BUYERS.map((row) => (
                    <div key={row.term} className="grid gap-1 py-3.5 sm:grid-cols-[8.5rem_minmax(0,1fr)] sm:gap-4">
                      <dt className="text-[12px] leading-[1.6] font-medium tracking-[0.08em] text-muted-foreground uppercase">
                        {row.term}
                      </dt>
                      <dd className="text-[15px] leading-normal">{row[column.key]}</dd>
                    </div>
                  ))}
                </dl>
              </article>
            ))}
          </div>
          <div className="mt-6 grid gap-6 md:grid-cols-2">
            <div className="rounded-xl border bg-card p-6 sm:p-8">
              <div className="flex flex-wrap items-center gap-3">
                <Eyebrow>Serviceable market, US and EU pharma</Eyebrow>
                <Estimate />
              </div>
              <p className="mt-4 font-display text-[2.5rem] leading-none tabular-nums">≈ $25M ARR</p>
              <p className="mt-4 font-mono text-[13px] leading-relaxed text-foreground/80">
                300 mid-size accounts × $40k ACV = $12M
                <br />+ 50 large pharma × $250k = $12.5M
              </p>
              <p className={cn(BODY, "mt-4 text-[14px]")}>
                Both ACVs are assumptions anchored on the proposed tiers. Agencies and Medical Information teams widen
                it and are not counted. Veeva reports 300+ emerging and mid-size biopharma customers on Vault PromoMats.
              </p>
              <Sources sources={[SOURCES.veevaAccounts]} className="mt-3" />
            </div>
            <div className="rounded-xl border bg-card p-6 sm:p-8">
              <Eyebrow>Secondary</Eyebrow>
              <h3 className="mt-3 font-display text-[1.75rem] leading-[1.1] tracking-[-0.01em]">
                Publisher research-integrity teams
              </h3>
              <p className={cn(BODY, "mt-4")}>
                Head of Research Integrity, Publishing Ethics Manager. They would check whether a submitted manuscript’s
                claims about prior trials match what those trials found. A smaller, slower buying unit than pharma.
              </p>
              <p className={cn(BODY, "mt-4 text-[14px]")}>
                Not targeted now: clinicians (free, ad-funded incumbents), science journalists (no budget) and grant
                funders (slow procurement).
              </p>
            </div>
          </div>
        </section>

        <section aria-labelledby="job-heading">
          <SectionHeading
            id="job-heading"
            eyebrow="2 · The job"
            title="Every claim needs a reference. Today someone checks each one by hand."
          />
          <p className={cn(BODY, "mt-6 max-w-[68ch] text-[17px]")}>
            Every claim in promotional or scientific material must be substantiated by references. A writer or reviewer
            finds the reference, reads the relevant section and checks that nothing newer contradicts it, claim by
            claim, piece by piece.
          </p>
          <ul className="mt-10 grid gap-px overflow-hidden rounded-xl border bg-border sm:grid-cols-2 xl:grid-cols-4">
            {PAINS.map((pain) => (
              <li key={pain.figure} className="flex flex-col bg-card p-6">
                <p className="font-display text-[2.75rem] leading-none tabular-nums">{pain.figure}</p>
                <p className="mt-4 flex-1 text-[14px] leading-relaxed text-foreground/85">{pain.body}</p>
                <Sources sources={pain.sources} className="mt-4" />
              </li>
            ))}
          </ul>
          <div className="mt-6 flex flex-wrap items-baseline gap-x-3 gap-y-2 text-[14px] leading-relaxed text-muted-foreground">
            <Estimate />
            <p className="min-w-0 flex-1 basis-[40ch]">
              Value of one claim check: 20 to 30 minutes of writer or reviewer time at $113/h is{" "}
              <span className="font-mono text-foreground">$38–$57</span> per claim. At 10 to 20 claims a piece, that is{" "}
              <span className="font-mono text-foreground">$380–$1,130</span> of labour per piece before any rework
              cycle. Both inputs are to be validated in the first 20 discovery calls.
            </p>
          </div>

          <h3 className="mt-20 font-display text-[2rem] leading-[1.05] tracking-[-0.015em]">With Corroborate</h3>
          <ol className="mt-8 grid gap-8 sm:grid-cols-2 lg:grid-cols-5 lg:gap-6">
            {WORKFLOW.map((step, i) => (
              <li key={step.title} className="flex flex-col border-t-2 border-foreground pt-5">
                <span className="font-mono text-[12px] text-muted-foreground tabular-nums">0{i + 1}</span>
                <h4 className="mt-2 font-display text-[1.5rem] leading-[1.1]">{step.title}</h4>
                <p className="mt-3 flex-1 text-[14px] leading-relaxed text-foreground/85">{step.body}</p>
                <p className="mt-4 text-[12px] leading-relaxed">
                  <span className="font-medium tracking-[0.08em] text-primary uppercase">Today</span>{" "}
                  <span className="text-foreground/85">{step.built}</span>
                </p>
                {step.next ? (
                  <p className="mt-1 text-[12px] leading-relaxed text-muted-foreground">
                    <span className="font-medium tracking-[0.08em] uppercase">Next</span> {step.next}
                  </p>
                ) : null}
              </li>
            ))}
          </ol>
          <p className={cn(BODY, "mt-10 max-w-[72ch] text-[14px]")}>
            Where it runs: at the agency or brand team, before MLR submission. The report attaches to the PromoMats job,
            so the reviewer’s workflow does not change. PromoMats Claims Agent links a claim to a reference; Corroborate
            shows what the other comparable trials say, and when they were published.
          </p>
          <Sources sources={[SOURCES.veevaClaims]} className="mt-2" />
        </section>

        <section aria-labelledby="trust-heading" className="space-y-6">
          <InkPanel aria-labelledby="trust-heading" className="overflow-hidden">
            <div className="p-6 sm:p-10">
              <Eyebrow tone="ink">3 · Why a reviewer could trust it</Eyebrow>
              <h2 id="trust-heading" className="mt-3 max-w-[18ch] font-display text-d2 text-balance">
                Built to be checked, not believed
              </h2>
              <p className="mt-5 max-w-[60ch] text-[15px] leading-relaxed text-parchment/80">
                Corroborate is not sold on accuracy. It is sold on the audit trail around the answer: the quote, the date,
                the path, the abstention and the replay. Every figure below links to the file it comes from.
              </p>
            </div>
            <ul className="grid gap-px border-t border-parchment/12 bg-parchment/12 sm:grid-cols-2 lg:grid-cols-3">
              {proof.map((item) => (
                <li key={item.label} className="flex flex-col bg-ink p-6 sm:p-8 dark:bg-card">
                  <p className="text-[12px] font-medium tracking-[0.08em] text-parchment/60 uppercase">{item.label}</p>
                  <p className="mt-3 font-display text-[2.5rem] leading-none tabular-nums">{item.figure}</p>
                  <p className="mt-4 flex-1 text-[14px] leading-relaxed text-parchment/80">{item.body}</p>
                  <p className="mt-4 flex flex-wrap gap-x-4 gap-y-1 text-[12px]">
                    {item.internal ? (
                      <Link
                        href={item.internal.href}
                        className={cn(
                          INK_ACCENT,
                          "underline-offset-4 hover:underline focus-visible:rounded-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
                        )}
                      >
                        {item.internal.label}
                      </Link>
                    ) : null}
                    {item.link ? <SourceLink source={item.link} tone="ink" /> : null}
                  </p>
                </li>
              ))}
            </ul>
          </InkPanel>

          <div className="grid gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
            <div className="rounded-xl border bg-card p-6 sm:p-8">
              <Eyebrow as="h3">What it does not do yet</Eyebrow>
              <ul className="mt-4 divide-y">
                {NOT_YET.map((row) => (
                  <li key={row.item} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-3">
                    <span className="text-[15px]">{row.item}</span>
                    <span className="font-mono text-[12px] text-muted-foreground tabular-nums">{row.when}</span>
                  </li>
                ))}
              </ul>
              <Sources sources={[SOURCES.crossref]} className="mt-3" />
            </div>
            <div className="rounded-xl border bg-card p-6 sm:p-8">
              <Eyebrow as="h3">21 CFR Part 11</Eyebrow>
              <p className={cn(BODY, "mt-4 text-[14px]")}>
                Corroborate is decision support: the reviewer makes the call and the system of record holds the regulated
                record. If a customer attaches a report to an approval record, Part 11 controls may apply to that use. No
                Part 11 compliance claim until a validation pack exists and a customer’s quality team has reviewed it.
              </p>
              <Sources sources={[SOURCES.part11]} className="mt-3" />
            </div>
          </div>
        </section>

        <section aria-labelledby="pricing-heading">
          <SectionHeading
            id="pricing-heading"
            eyebrow="4 · Pricing and unit economics"
            title="Proposed pricing"
            aside={<Chip className="border-primary/40 text-primary">Proposed · not yet on sale</Chip>}
          />
          <p className={cn(BODY, "mt-6 max-w-[68ch]")}>
            Research assistants sit at $12 to $50 per seat per month, and none publishes a price per verified claim with
            an audit trail. That is the frame: price per claim, on time saved and the audit trail, not on an accuracy lead
            Corroborate does not have.
          </p>
          <ul className="mt-10 grid gap-6 sm:grid-cols-2 xl:grid-cols-4">
            {TIERS.map((tier) => {
              const featured = tier.name === "Team";
              return (
                <li
                  key={tier.name}
                  className={cn(
                    "flex flex-col rounded-xl p-6",
                    featured ? "bg-ink text-parchment ring-1 ring-ink dark:bg-card dark:ring-border" : "border bg-card",
                  )}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Eyebrow tone={featured ? "ink" : "page"}>{tier.name}</Eyebrow>
                    {featured ? <Chip className="border-parchment/30 text-parchment/80">The wedge</Chip> : null}
                    {tier.estimate ? <Estimate tone={featured ? "ink" : "page"} /> : null}
                  </div>
                  <p className="mt-4 font-display text-[2rem] leading-[1.05] text-balance">{tier.price}</p>
                  <p className={cn("mt-4 text-[15px]", featured ? "text-parchment" : "text-foreground")}>{tier.includes}</p>
                  <p className={cn("mt-2 flex-1 text-[14px] leading-relaxed", featured ? "text-parchment/70" : "text-muted-foreground")}>
                    {tier.who}
                  </p>
                  {tier.source ? <Sources sources={[tier.source]} tone={featured ? "ink" : "page"} className="mt-4" /> : null}
                </li>
              );
            })}
          </ul>
          <div className="mt-6 flex flex-wrap items-baseline gap-x-3 gap-y-2 text-[14px] leading-relaxed text-muted-foreground">
            <Estimate />
            <p className="min-w-0 flex-1 basis-[40ch]">
              Why $3 a claim: against an estimated $38 to $57 of labour per claim, the buyer’s return is more than 10× even
              if Corroborate saves only half the time.
            </p>
          </div>

          <div className="mt-16 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
            <div className="min-w-0 rounded-xl border bg-card p-6 sm:p-8">
              <Eyebrow as="h3">Cost per check, measured</Eyebrow>
              <p className={cn(BODY, "mt-3 text-[14px]")}>
                The <span className="font-mono text-[13px] text-foreground">{primary.arm}</span> arm, means over 3 runs × {primary.n} questions. Reader model{" "}
                <span className="font-mono text-[13px] text-foreground">{READER_PRICE.model}</span> at $
                {READER_PRICE.inputPerMtok.toFixed(2)} / ${READER_PRICE.outputPerMtok.toFixed(2)} per million input /
                output tokens.
              </p>
              <pre className="mt-5 overflow-x-auto rounded-lg bg-secondary px-4 py-4 font-mono text-[12px] leading-[1.75] text-foreground">
                {[
                  `input tokens per check   = ${tokensFmt(tokens.input).padStart(6)}`,
                  `output tokens per check  = ${tokensFmt(tokens.output).padStart(6)}`,
                  `reader cost              = ${tokensFmt(tokens.input)} × $${READER_PRICE.inputPerMtok.toFixed(2)}/1e6`,
                  `                         + ${tokensFmt(tokens.output)} × $${READER_PRICE.outputPerMtok.toFixed(2)}/1e6`,
                  `                         = $${inputUsd.toFixed(5)} + $${outputUsd.toFixed(5)}`,
                  `                         = ${roundedReader} per check`,
                  `retrieval model cost     = $0 (no LLM in retrieval)`,
                ].join("\n")}
              </pre>
              <div className="mt-6 space-y-4 text-[14px] leading-relaxed text-muted-foreground">
                <p>
                  <Estimate /> Infrastructure, from the Vercel Container Runtime rates the deploy decision records:{" "}
                  <span className="font-mono text-[13px] text-foreground">
                    1/3600 × $0.128 + 3/3600 × 4 × $0.0106 ≈ {formatUsd(INFRA_PER_CHECK_USD)}
                  </span>{" "}
                  per check.
                </p>
                <p>
                  <Estimate /> A promotional claim may need {COMPARISONS_PER_CLAIM.low} to {COMPARISONS_PER_CLAIM.high}{" "}
                  comparisons:{" "}
                  <span className="font-mono text-[13px] text-foreground">
                    {COMPARISONS_PER_CLAIM.low} to {COMPARISONS_PER_CLAIM.high} × ({roundedReader} +{" "}
                    {formatUsd(INFRA_PER_CHECK_USD)}) = {formatUsd(scenarios[0]?.cost ?? 0)} to{" "}
                    {formatUsd(scenarios[1]?.cost ?? 0)}
                  </span>{" "}
                  per claim.
                </p>
                {baselineUsd !== null ? (
                  <p>
                    The reranker baseline costs {formatUsd(baselineUsd)} a check to read, because the reader’s input
                    tokens dominate for every retrieval arm. The argument is “cheap”, not “cheaper than the alternative”.
                  </p>
                ) : null}
              </div>
            </div>

            <div className="min-w-0 rounded-xl border bg-card">
              <div className="p-6 pb-0 sm:p-8 sm:pb-0">
                <Eyebrow as="h3">Gross margin on model and infrastructure cost</Eyebrow>
                <p className="mt-3 font-mono text-[13px] text-foreground/85">gross margin = (price − cost) / price</p>
              </div>
              <div className="mt-6 overflow-x-auto">
                <table className="w-full min-w-[520px] text-left text-[14px]">
                  <caption className="sr-only">Gross margin by price per claim and cost per claim</caption>
                  <thead>
                    <tr className="border-y text-[12px] font-medium tracking-[0.08em] text-muted-foreground uppercase">
                      <th scope="col" className="px-6 py-3 font-medium sm:pl-8">
                        Price per claim
                      </th>
                      {scenarios.map((scenario) => (
                        <th key={scenario.label} scope="col" className="px-4 py-3 text-right align-bottom font-medium last:pr-6 sm:last:pr-8">
                          <span className="block">{scenario.label}</span>
                          <span className="mt-1 block font-mono tracking-normal normal-case">{formatCostUsd(scenario.cost)}</span>
                          {scenario.estimate ? <Estimate /> : null}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y">
                    {PRICE_POINTS.map((point) => (
                      <tr key={point.label}>
                        <th scope="row" className="px-6 py-4 font-normal sm:pl-8">
                          <span className="block">{point.label}</span>
                          <span className="font-mono text-[12px] text-muted-foreground">
                            ${point.price.toFixed(2)} · {point.basis}
                          </span>
                        </th>
                        {scenarios.map((scenario) => (
                          <td key={scenario.label} className="px-4 py-4 text-right font-mono text-[15px] tabular-nums last:pr-6 sm:last:pr-8">
                            {formatMarginPct(grossMargin(point.price, scenario.cost))}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="flex flex-wrap items-baseline gap-x-3 gap-y-2 border-t p-6 text-[14px] leading-relaxed text-muted-foreground sm:p-8">
                <Estimate />
                <p className="min-w-0 flex-1 basis-[32ch]">
                  Model and hosting cost does not decide margin here. Corpus ingest at scale (about $58 to extract a
                  10,000-study corpus once with Haiku), human QA of extraction, and enterprise validation and support do,
                  which is why Enterprise starts at $100k.
                </p>
              </div>
            </div>
          </div>
        </section>

        <section aria-labelledby="plan-heading">
          <SectionHeading
            id="plan-heading"
            eyebrow="5 · The next 90 days"
            title="Milestones with a pass line, and a decision if we miss it"
          />
          <ol className="mt-10 divide-y rounded-xl border bg-card">
            {PLAN.map((milestone) => (
              <li
                key={milestone.title}
                className="grid gap-4 p-6 sm:p-8 md:grid-cols-[9rem_minmax(0,1.35fr)_minmax(0,1fr)] md:gap-10"
              >
                <div>
                  <p className="font-mono text-[13px] tabular-nums">
                    Days {milestone.start}–{milestone.end}
                  </p>
                  <div
                    className="relative mt-3 h-1.5 rounded-full bg-foreground/10"
                    role="img"
                    aria-label={`Day ${milestone.start} to day ${milestone.end} of ${PLAN_DAYS}`}
                  >
                    <span
                      className={cn("absolute inset-y-0 rounded-full", milestone.met ? "bg-primary" : "bg-foreground")}
                      style={{
                        left: `${(milestone.start / PLAN_DAYS) * 100}%`,
                        width: `${((milestone.end - milestone.start) / PLAN_DAYS) * 100}%`,
                      }}
                    />
                  </div>
                  {milestone.met ? <Chip className="mt-4 border-primary/40 text-primary">Met</Chip> : null}
                </div>
                <div>
                  <h3 className="font-display text-[1.5rem] leading-[1.15]">{milestone.title}</h3>
                  <p className="mt-2 text-[14px] leading-relaxed text-foreground/85">
                    <span className="text-[12px] font-medium tracking-[0.08em] text-muted-foreground uppercase">Pass line</span>{" "}
                    {milestone.pass}
                  </p>
                </div>
                <p className="text-[14px] leading-relaxed text-muted-foreground md:pt-1">
                  <span className={cn("text-[12px] font-medium tracking-[0.08em] uppercase", milestone.met && "text-primary")}>
                    {milestone.met ? "Status" : "If missed"}
                  </span>{" "}
                  {milestone.met ?? milestone.missed}
                </p>
              </li>
            ))}
          </ol>
          <p className={cn(BODY, "mt-6 max-w-[72ch] text-[14px]")}>
            <span className="font-medium text-foreground">North-star metric:</span> verdicts accepted unchanged by the
            reviewer, as a share of verdicts issued. Supporting metrics: minutes per claim checked, quotes the reviewer
            had to correct, and abstention precision.
          </p>
        </section>

        <InkPanel aria-labelledby="cta-heading" className="p-6 sm:p-12">
          <Eyebrow tone="ink">6 · See it on a real claim</Eyebrow>
          <h2 id="cta-heading" className="mt-3 max-w-[20ch] font-display text-d2 text-balance">
            Read the quote and date behind every study
          </h2>
          <p className="mt-5 max-w-[58ch] text-[15px] leading-relaxed text-parchment/80">
            Run a benchmark question or your own claim. The full go-to-market plan, with every source and every estimate
            shown, is in the repository.
          </p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <Link href="/check" className={cn(linkButton({ tone: "primaryOnArt" }), "max-sm:h-12")}>
              Try a claim
              <ArrowRight className={arrowNudge} aria-hidden />
            </Link>
            <a
              href={GTM_URL}
              target="_blank"
              rel="noopener noreferrer"
              className={cn(linkButton({ tone: "secondaryOnArt" }), "max-sm:h-12")}
            >
              Read the GTM plan
              <ArrowUpRight className="size-4" aria-hidden />
              <span className="sr-only"> (opens GitHub in a new tab)</span>
            </a>
          </div>
        </InkPanel>
      </div>
    </>
  );
}
