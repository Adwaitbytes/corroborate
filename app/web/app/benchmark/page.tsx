import type { Metadata } from "next";
import { Clock3, FileWarning } from "lucide-react";

import { PageIntro } from "@/components/page-intro";
import rawResults from "@/public/results.json";
import {
  type Arm,
  type Hypothesis,
  PREREGISTERED_ARMS,
  PREREGISTERED_HYPOTHESES,
  parseResults,
} from "@/lib/results";

export const metadata: Metadata = { title: "Benchmark" };

const pct = (value: number) => `${(value * 100).toFixed(1)}%`;

export default function BenchmarkPage() {
  const loaded = parseResults(rawResults as unknown);
  return (
    <div className="mx-auto max-w-3xl px-5 pt-14 pb-24 sm:px-8 sm:pt-20">
      <PageIntro title="Benchmark">
        All 284 MedEvidence questions, answered from a pooled corpus of 329 studies. Every arm uses the same reader, prompt
        and context budget. The analysis plan was frozen before any system ran.
      </PageIntro>

      {loaded.kind === "invalid" ? (
        <Notice icon={<FileWarning className="size-4" aria-hidden />} title="Results file can't be read">
          <code className="text-[13px]">results.json</code> doesn&apos;t match the expected format ({loaded.issue}), so no
          numbers are shown.
        </Notice>
      ) : loaded.results.status === "pending" ? (
        <Pending />
      ) : (
        <Final
          arms={loaded.results.arms}
          hypotheses={loaded.results.hypotheses}
          meta={`${loaded.results.questions} questions, ${loaded.results.runs} reader runs per arm, reader ${loaded.results.reader_model}. Generated ${loaded.results.generated_at}.`}
        />
      )}
    </div>
  );
}

function Pending() {
  return (
    <div className="mt-10 space-y-10">
      <Notice icon={<Clock3 className="size-4" aria-hidden />} title="Results pending">
        The scored run hasn&apos;t finished. This page shows numbers only from the committed results file, and it is empty
        today. Below is what will be measured.
      </Notice>

      <section aria-labelledby="arms-heading">
        <h2 id="arms-heading" className="text-sm font-medium">
          Preregistered arms
        </h2>
        <div className="mt-3 overflow-hidden rounded-xl border bg-card">
          <table className="w-full text-left text-sm">
            <thead className="border-b bg-secondary/50 text-xs text-muted-foreground">
              <tr>
                <th scope="col" className="px-4 py-2.5 font-medium sm:px-5">
                  Arm
                </th>
                <th scope="col" className="hidden px-4 py-2.5 font-medium sm:table-cell">
                  Role
                </th>
                <th scope="col" className="px-4 py-2.5 text-right font-medium sm:px-5">
                  Accuracy
                </th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {PREREGISTERED_ARMS.map((arm) => (
                <tr key={arm.name} className={arm.role === "primary system" ? "bg-accent/40" : undefined}>
                  <td className="px-4 py-3 sm:px-5">
                    <p className="font-medium">{arm.name}</p>
                    <p className="mt-0.5 text-[13px] text-muted-foreground">{arm.detail}</p>
                  </td>
                  <td className="hidden px-4 py-3 text-[13px] text-muted-foreground capitalize sm:table-cell">{arm.role}</td>
                  <td className="px-4 py-3 text-right text-[13px] text-muted-foreground sm:px-5">Pending</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section aria-labelledby="hyp-heading">
        <h2 id="hyp-heading" className="text-sm font-medium">
          Hypotheses
        </h2>
        <ul className="mt-3 space-y-2">
          {PREREGISTERED_HYPOTHESES.map((h) => (
            <li key={h.id} className="flex gap-4 rounded-xl border bg-card px-4 py-3 sm:px-5">
              <span className="text-sm font-semibold tabular-nums">{h.id}</span>
              <p className="flex-1 text-[15px] leading-snug">{h.statement}</p>
              <span className="text-[13px] text-muted-foreground">Pending</span>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-[13px] text-muted-foreground">
          H1 uses an exact McNemar test and a review-clustered bootstrap CI. If H1 is not supported, that is the reported
          result.
        </p>
      </section>
    </div>
  );
}

function Final({ arms, hypotheses, meta }: { arms: Arm[]; hypotheses: Hypothesis[]; meta: string }) {
  const sorted = [...arms].sort((a, b) => b.accuracy_mean - a.accuracy_mean);
  const top = Math.max(...sorted.map((a) => a.accuracy_mean), 0.01);
  return (
    <div className="mt-10 space-y-10">
      <p className="text-[13px] text-muted-foreground">{meta}</p>
      <section aria-labelledby="acc-heading">
        <h2 id="acc-heading" className="text-sm font-medium">
          Accuracy by arm, mean of runs ± sd
        </h2>
        <div className="mt-3 overflow-x-auto rounded-xl border bg-card">
          <table className="w-full min-w-[560px] text-left text-sm">
            <thead className="border-b bg-secondary/50 text-xs text-muted-foreground">
              <tr>
                <th scope="col" className="px-5 py-2.5 font-medium">Arm</th>
                <th scope="col" className="w-[38%] px-4 py-2.5 font-medium">Accuracy</th>
                <th scope="col" className="px-4 py-2.5 text-right font-medium">Macro-F1</th>
                <th scope="col" className="px-4 py-2.5 text-right font-medium">Recall</th>
                <th scope="col" className="px-5 py-2.5 text-right font-medium">Cost / q</th>
              </tr>
            </thead>
            <tbody className="divide-y tabular-nums">
              {sorted.map((arm) => (
                <tr key={arm.id} className={arm.role === "primary" ? "bg-accent/40" : undefined}>
                  <td className="px-5 py-3">
                    <p className="font-medium">{arm.name}</p>
                    <p className="text-[13px] text-muted-foreground capitalize">{arm.role}</p>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-3">
                      <div className="h-1.5 flex-1 rounded-full bg-secondary" aria-hidden>
                        <div
                          className={arm.role === "primary" ? "h-full rounded-full bg-primary" : "h-full rounded-full bg-chart-3"}
                          style={{ width: `${(arm.accuracy_mean / top) * 100}%` }}
                        />
                      </div>
                      <span className="w-24 text-right">
                        {pct(arm.accuracy_mean)} <span className="text-muted-foreground">± {pct(arm.accuracy_sd)}</span>
                      </span>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-right">{arm.macro_f1 === null ? "n/a" : pct(arm.macro_f1)}</td>
                  <td className="px-4 py-3 text-right">{arm.recall === null ? "n/a" : pct(arm.recall)}</td>
                  <td className="px-5 py-3 text-right">
                    {arm.cost_per_question_usd === null ? "n/a" : `$${arm.cost_per_question_usd.toFixed(4)}`}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section aria-labelledby="hyp-final-heading">
        <h2 id="hyp-final-heading" className="text-sm font-medium">
          Hypotheses
        </h2>
        <ul className="mt-3 space-y-2">
          {hypotheses.map((h) => (
            <li key={h.id} className="rounded-xl border bg-card px-5 py-4">
              <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                <span className="text-sm font-semibold">{h.id}</span>
                <span className="text-sm font-medium">{h.result === "supported" ? "Supported" : "Not supported"}</span>
                <span className="ml-auto text-[13px] text-muted-foreground tabular-nums">
                  Δ {pct(h.difference)}, 95% CI {pct(h.ci_low)} to {pct(h.ci_high)}, p = {h.p_value.toPrecision(2)}
                </span>
              </div>
              <p className="mt-1.5 text-[15px] leading-snug text-foreground/85">{h.statement}</p>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function Notice({ icon, title, children }: { icon: React.ReactNode; title: string; children: React.ReactNode }) {
  return (
    <div className="flex gap-3 rounded-xl border border-caution-border bg-caution-surface px-5 py-4">
      <span className="mt-0.5 text-caution">{icon}</span>
      <div>
        <p className="text-sm font-medium">{title}</p>
        <p className="mt-0.5 text-sm leading-relaxed text-foreground/80">{children}</p>
      </div>
    </div>
  );
}
