import type { Metadata } from "next";

import { pageMetadata } from "@/app/page-metadata";
import { benchmarkCardAlt, benchmarkOgFigures } from "@/components/og/benchmark-figures";
import Link from "next/link";

import { CiChart, type CiRow } from "@/app/benchmark/ci-chart";
import { EfficiencyChart } from "@/app/benchmark/efficiency-chart";
import { HalftoneHero } from "@/components/ui/halftone-hero";
import { Eyebrow, InkPanel, SectionHeading } from "@/components/ui/panel";
import {
  type ArmGroup,
  type ArmRow,
  EFFICIENCY,
  SUMMARY,
  armMeta,
  armRows,
  formatMs,
  formatP,
  formatUsd,
  overallComparisons,
  pct,
  primaryComparison,
  signed,
  subsetComparisons,
} from "@/lib/results";
import { cn } from "@/lib/utils";

export const metadata: Metadata = pageMetadata({ title: "Benchmark", description: "A preregistered benchmark on MedEvidence. The graph retriever did not beat a tuned hybrid retriever with a reranker; every number here is read from the committed results.", path: "/benchmark", card: { segment: "/benchmark", alt: benchmarkCardAlt(benchmarkOgFigures(SUMMARY)) } });

const GROUPS: { group: ArmGroup; label: string }[] = [
  { group: "system", label: "System under test" },
  { group: "baseline", label: "Retrieval baselines" },
  { group: "bound", label: "Ceiling and control" },
  { group: "ablation", label: "Ablations of the graph system" },
];

export default function BenchmarkPage() {
  const primary = primaryComparison(SUMMARY);
  const system = armMeta(primary.arm);
  const baseline = armMeta(primary.baseline);
  const subsets = subsetComparisons(SUMMARY, primary.arm);
  const allRows = GROUPS.flatMap(({ group }) => armRows(SUMMARY, group));
  const top = Math.max(...allRows.map((r) => r.accuracy + r.accuracySd));
  const anyArm = Object.values(SUMMARY.arms)[0];

  const primaryEfficiency = EFFICIENCY.arms.find((r) => r.arm === primary.arm);
  const fasterAndMoreAccurate = EFFICIENCY.arms.filter(
    (r) =>
      r.role === "retrieval" &&
      primaryEfficiency?.retrieval_ms_p50 != null &&
      r.retrieval_ms_p50 != null &&
      r.accuracy_mean > primaryEfficiency.accuracy_mean &&
      r.retrieval_ms_p50 < primaryEfficiency.retrieval_ms_p50,
  );

  const ciRows: CiRow[] = overallComparisons(SUMMARY).map((c) => ({
    key: `${c.arm}-${c.subset}`,
    label: armMeta(c.arm).name,
    sublabel: c.family === "primary" ? "preregistered H1" : c.arm,
    delta: c.delta,
    low: c.ci_low,
    high: c.ci_high,
    emphasis: c.family === "primary",
  }));

  return (
    <>
      <HalftoneHero
        image="colonnade"
        eyebrow={`Benchmark · ${primary.n} questions · ${anyArm?.runs ?? 0} reader runs per arm`}
        title="Measured on every question, including where we lost."
      >
        All {primary.n} MedEvidence questions, answered from one pooled corpus. Every arm uses the same reader, prompt and
        context budget, and the analysis plan was frozen before any system ran.
      </HalftoneHero>

      <div className="container-x section-y space-y-24">
        <InkPanel aria-labelledby="primary-heading" className="overflow-hidden">
          <div className="grid lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
            <div className="p-6 sm:p-10">
              <Eyebrow tone="ink">Preregistered primary comparison · H1</Eyebrow>
              <h2 id="primary-heading" className="mt-4 font-display text-d2">
                Not supported
              </h2>
              <p className="mt-4 max-w-[48ch] text-[15px] leading-relaxed text-parchment/80">
                {system.name} was not more accurate than {baseline.name.toLowerCase()} on all {primary.n} questions. The
                difference is small and its interval includes zero.
              </p>
              <dl className="mt-8 grid grid-cols-2 gap-px overflow-hidden rounded-lg bg-parchment/12">
                {[
                  [system.name, pct(primary.accuracy_arm)],
                  [baseline.name, pct(primary.accuracy_baseline)],
                ].map(([term, value]) => (
                  <div key={term} className="bg-ink px-4 py-4 dark:bg-card">
                    <dt className="text-[12px] font-medium tracking-[0.08em] text-parchment/60 uppercase">{term}</dt>
                    <dd className="mt-2 font-display text-[2.25rem] leading-none tabular-nums">{value}</dd>
                  </div>
                ))}
              </dl>
              <p className="mt-3 text-[13px] text-parchment/65">Accuracy on run 1, as the plan specifies</p>
            </div>
            <div className="flex flex-col justify-between gap-8 border-t border-parchment/12 p-6 sm:p-10 lg:border-t-0 lg:border-l">
              <dl className="grid grid-cols-3 gap-4">
                {[
                  ["Δ accuracy", signed(primary.delta)],
                  ["95% CI", `${signed(primary.ci_low)} to ${signed(primary.ci_high)}`],
                  ["McNemar p", formatP(primary.p_value)],
                ].map(([term, value]) => (
                  <div key={term} className="min-w-0">
                    <dt className="text-[12px] font-medium tracking-[0.08em] text-parchment/60 uppercase">{term}</dt>
                    <dd className="mt-2 font-mono text-[15px] text-parchment tabular-nums sm:text-[17px]">{value}</dd>
                  </div>
                ))}
              </dl>
              <PrimaryInterval delta={primary.delta} low={primary.ci_low} high={primary.ci_high} />
              <p className="text-[13px] leading-relaxed text-parchment/65">
                Exact McNemar, b / c = {primary.mcnemar_b} / {primary.mcnemar_c}. CI from a paired bootstrap over Cochrane
                reviews, {SUMMARY.resamples.toLocaleString("en-GB")} resamples.
              </p>
            </div>
          </div>
        </InkPanel>

        <section aria-labelledby="forest-heading">
          <SectionHeading
            id="forest-heading"
            eyebrow="Every arm against the primary baseline"
            title={`Difference in accuracy versus ${baseline.name.toLowerCase()}`}
            aside="Run 1 · 95% CI · Holm across secondary arms"
          />
          <div className="mt-8 rounded-xl border bg-card px-5 py-4 sm:px-8 sm:py-6">
            <CiChart
              rows={ciRows}
              caption={`Accuracy difference of each arm against ${baseline.name} with 95% confidence intervals`}
              axisLabel="Δ accuracy"
            />
          </div>
        </section>

        <section aria-labelledby="arms-heading">
          <SectionHeading
            id="arms-heading"
            eyebrow="All arms"
            title="Accuracy, recall, cost and speed"
            aside="Mean ± sd over reader runs"
          />
          <div className="mt-8 overflow-x-auto rounded-xl border bg-card">
            <table className="w-full min-w-[760px] text-left text-[14px]">
              <thead>
                <tr className="text-[12px] font-medium tracking-[0.08em] border-b text-muted-foreground uppercase">
                  <th scope="col" className="px-6 py-3.5 font-normal">Arm</th>
                  <th scope="col" className="w-[30%] px-4 py-3.5 font-normal">Accuracy ± sd</th>
                  <th scope="col" className="px-4 py-3.5 text-right font-normal">Macro-F1</th>
                  <th scope="col" className="px-4 py-3.5 text-right font-normal">Study recall</th>
                  <th scope="col" className="px-4 py-3.5 text-right font-normal">$ / q</th>
                  <th scope="col" className="px-6 py-3.5 text-right font-normal">p50</th>
                </tr>
              </thead>
              {GROUPS.map(({ group, label }) => {
                const rows = armRows(SUMMARY, group);
                if (rows.length === 0) return null;
                return (
                  <tbody key={group} className="tabular-nums">
                    <tr>
                      <th
                        scope="rowgroup"
                        colSpan={6}
                        className="text-[12px] font-medium tracking-[0.08em] border-b bg-secondary/40 px-6 pt-5 pb-2 text-left text-muted-foreground uppercase"
                      >
                        {label}
                      </th>
                    </tr>
                    {rows.map((row) => (
                      <ArmTableRow key={row.id} row={row} top={top} />
                    ))}
                  </tbody>
                );
              })}
            </table>
          </div>
        </section>

        <section aria-labelledby="efficiency-heading">
          <SectionHeading
            id="efficiency-heading"
            eyebrow="Post-hoc, descriptive"
            title="Accuracy against retrieval latency"
            aside="From the committed result files · no new runs"
          />
          <div className="mt-8 grid gap-8 lg:grid-cols-[minmax(0,1fr)_18rem]">
            <div className="rounded-xl border bg-card px-4 py-5 sm:px-8 sm:py-7">
              <EfficiencyChart efficiency={EFFICIENCY} caption="Answer accuracy against retrieval p50 latency for each retrieval arm" />
            </div>
            <div className="space-y-4 text-[15px] leading-relaxed text-muted-foreground">
              <p>
                <span className="text-foreground">{system.name}</span> is not on the frontier.{" "}
                {new Intl.ListFormat("en-GB").format(fasterAndMoreAccurate.map((r) => armMeta(r.arm).name))} each answer more accurately and retrieve
                faster. {baseline.name} is the most accurate, at the highest retrieval latency.
              </p>
              <p>
                Many gaps are about one run-to-run sd, so the frontier ranks means, not settled differences. Question
                embeddings are precomputed, so dense and hybrid latencies exclude query encoding.
              </p>
              {EFFICIENCY.graph_build_cost_usd !== null && (
                <p>
                  Online cost per question is the reader call and nearly equal across arms. The graph adds a one-time
                  extraction of {formatUsd(EFFICIENCY.graph_build_cost_usd)}.
                </p>
              )}
            </div>
          </div>
        </section>

        <section aria-labelledby="hyp-heading">
          <SectionHeading id="hyp-heading" eyebrow="Preregistered hypotheses" title="Three hypotheses, none supported" />
          <ol className="mt-8 grid gap-4 lg:grid-cols-3">
            <Hypothesis
              id="H1"
              statement={`${system.name} is more accurate than ${baseline.name.toLowerCase()} on all ${primary.n} questions.`}
              figures={[[`All ${primary.n}`, signed(primary.delta), primary.ci_low, primary.ci_high]]}
            />
            <Hypothesis
              id="H2"
              statement="The margin is larger on questions with two or more relevant studies than on single-study questions."
              figures={subsets.map((s) => [`${s.subset}, n = ${s.n}`, signed(s.delta), s.ci_low, s.ci_high] as const)}
            />
            <Hypothesis
              id="H3"
              statement="It recalls more of the relevant studies at the same context budget."
              figures={[["Study recall", signed(primary.recall_delta), primary.recall_ci_low, primary.recall_ci_high]]}
            />
          </ol>
          <p className="mt-6 max-w-[70ch] text-[14px] leading-relaxed text-muted-foreground">
            The deficit sits mostly in single-study questions. How the system works, and where it abstains, is on the{" "}
            <Link href="/method" className="text-primary underline-offset-4 hover:underline">
              method page
            </Link>
            ; whether this deployment reproduces these runs is on the{" "}
            <Link href="/parity" className="text-primary underline-offset-4 hover:underline">
              parity page
            </Link>
            .
          </p>
        </section>
      </div>
    </>
  );
}

function PrimaryInterval({ delta, low, high }: { delta: number; low: number; high: number }) {
  const lo = -0.1;
  const hi = 0.1;
  const x = (v: number) => ((v - lo) / (hi - lo)) * 100;
  return (
    <figure aria-label={`Difference ${signed(delta)}, 95% CI ${signed(low)} to ${signed(high)}`}>
      <div className="relative h-16" aria-hidden>
        {[-0.1, -0.05, 0, 0.05, 0.1].map((t) => (
          <span
            key={t}
            className={cn("absolute inset-y-0 w-px", t === 0 ? "bg-parchment/60" : "border-l border-dashed border-parchment/15")}
            style={{ left: `${x(t)}%` }}
          >
            <span className="absolute -bottom-5 -translate-x-1/2 font-mono text-[12px] text-parchment/55 tabular-nums">
              {t === 0 ? "0" : signed(t, 2)}
            </span>
          </span>
        ))}
        <span
          className="absolute top-1/2 h-[3px] -translate-y-1/2 rounded-full bg-[color-mix(in_oklab,var(--primary)_45%,var(--parchment))]"
          style={{ left: `${x(low)}%`, width: `${x(high) - x(low)}%` }}
        />
        <span
          className="absolute top-1/2 size-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-parchment bg-ink dark:bg-card"
          style={{ left: `${x(delta)}%` }}
        />
      </div>
      <figcaption className="text-[12px] font-medium tracking-[0.08em] mt-7 text-parchment/55 uppercase">
        Δ accuracy with 95% CI · zero is no difference
      </figcaption>
    </figure>
  );
}

function ArmTableRow({ row, top }: { row: ArmRow; top: number }) {
  const primary = row.meta.group === "system";
  return (
    <tr className={cn("border-b last:border-b-0", primary && "bg-accent/50")}>
      <th scope="row" className="px-6 py-4 text-left font-normal">
        <p className={cn("text-[15px]", primary ? "font-semibold" : "font-medium")}>{row.meta.name}</p>
        <p className="mt-0.5 max-w-[34ch] text-[13px] leading-snug text-muted-foreground">{row.meta.detail}</p>
      </th>
      <td className="px-4 py-4">
        <div className="flex items-center gap-3">
          <div className="relative h-2 flex-1" aria-hidden>
            <span className="absolute inset-0 rounded-full bg-secondary" />
            <span
              className={cn("absolute inset-y-0 left-0 rounded-full", primary ? "bg-primary" : "bg-foreground/45")}
              style={{ width: `${(row.accuracy / top) * 100}%` }}
            />
            <span
              className="absolute -inset-y-1 border-x border-foreground/60"
              style={{ left: `${((row.accuracy - row.accuracySd) / top) * 100}%`, width: `${((2 * row.accuracySd) / top) * 100}%` }}
            />
          </div>
          <span className="w-28 text-right font-mono text-[13px]">
            {pct(row.accuracy)} <span className="text-muted-foreground">± {pct(row.accuracySd)}</span>
          </span>
        </div>
      </td>
      <td className="px-4 py-4 text-right font-mono text-[13px]">{row.macroF1 === null ? "n/a" : pct(row.macroF1)}</td>
      <td className="px-4 py-4 text-right font-mono text-[13px]">{row.studyRecall === null ? "n/a" : pct(row.studyRecall)}</td>
      <td className="px-4 py-4 text-right font-mono text-[13px]">
        {row.costPerQuestion === null ? "n/a" : formatUsd(row.costPerQuestion)}
      </td>
      <td className="px-6 py-4 text-right font-mono text-[13px]">{row.latencyP50 === null ? "n/a" : formatMs(row.latencyP50)}</td>
    </tr>
  );
}

function Hypothesis({
  id,
  statement,
  figures,
}: {
  id: string;
  statement: string;
  figures: readonly (readonly [string, string, number, number])[];
}) {
  return (
    <li className="flex flex-col rounded-xl border bg-card p-6">
      <div className="flex items-baseline justify-between gap-3">
        <span className="font-display text-[2.5rem] leading-none">{id}</span>
        <span className="text-[12px] font-medium tracking-[0.08em] rounded-full border border-dashed border-foreground/30 px-2.5 py-1 text-muted-foreground uppercase">
          Not supported
        </span>
      </div>
      <p className="mt-4 flex-1 text-[15px] leading-relaxed text-foreground/85">{statement}</p>
      <dl className="mt-5 space-y-2 border-t pt-4 font-mono text-[12px] tabular-nums">
        {figures.map(([term, delta, low, high]) => (
          <div key={term} className="flex flex-wrap justify-between gap-x-3">
            <dt className="text-muted-foreground capitalize">{term}</dt>
            <dd>
              {delta} <span className="text-muted-foreground">[{signed(low)}, {signed(high)}]</span>
            </dd>
          </div>
        ))}
      </dl>
    </li>
  );
}
