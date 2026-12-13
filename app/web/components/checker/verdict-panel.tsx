import { CircleSlash } from "lucide-react";

import type { CheckResponse } from "@/lib/api";
import { ANSWER_META } from "@/lib/effects";
import { cn } from "@/lib/utils";

function formatLatency(ms: number): string {
  return ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(1)} s`;
}

function formatCost(usd: number): string {
  if (usd === 0) return "$0";
  return usd < 0.01 ? `$${usd.toFixed(4)}` : `$${usd.toFixed(3)}`;
}

export function VerdictPanel({ result, asOfLabel }: { result: CheckResponse; asOfLabel: string }) {
  const meta = ANSWER_META[result.verdict];
  const Icon = meta.icon;
  const facts: [string, string][] = [
    ["Studies", String(result.tally.studies)],
    ["Cited by reader", String(result.tally.cited)],
    ["Evidence", asOfLabel],
    ["Latency", formatLatency(result.latency_ms)],
    ["Cost", formatCost(result.cost_usd)],
    ["Retriever", result.retriever],
  ];

  if (result.abstained) {
    return (
      <section
        aria-labelledby="verdict-heading"
        className="rounded-xl border border-caution-border bg-caution-surface p-6 sm:p-7"
      >
        <div className="flex items-start gap-4">
          <span className="mt-0.5 grid size-10 shrink-0 place-items-center rounded-lg border border-caution-border text-caution">
            <CircleSlash className="size-5" aria-hidden />
          </span>
          <div className="min-w-0">
            <p className="text-sm text-caution">No verdict</p>
            <h2 id="verdict-heading" className="mt-0.5 text-2xl font-semibold tracking-[-0.02em] text-foreground">
              Insufficient data
            </h2>
            <p className="mt-2 max-w-prose text-[15px] leading-relaxed text-foreground/85">
              {result.abstain_reason ?? meta.sentence} Corroborate abstains rather than guess.
            </p>
            {result.rationale && (
              <p className="mt-3 max-w-prose font-serif text-[16px] leading-[1.65] text-foreground/80">{result.rationale}</p>
            )}
          </div>
        </div>
        <Facts facts={facts} className="mt-6 border-caution-border/70" />
      </section>
    );
  }

  return (
    <section aria-labelledby="verdict-heading" className="rounded-xl border bg-card p-6 shadow-[0_1px_0_rgba(16,24,32,0.04),0_8px_24px_-12px_rgba(16,24,32,0.12)] sm:p-7">
      <div className="flex items-start gap-4">
        <span className="mt-1 grid size-11 shrink-0 place-items-center rounded-lg bg-accent text-accent-foreground">
          <Icon className="size-5" strokeWidth={2.25} aria-hidden />
        </span>
        <div className="min-w-0">
          <p className="text-sm text-muted-foreground">Verdict</p>
          <h2 id="verdict-heading" className="text-[2rem] leading-tight font-semibold tracking-[-0.025em]">
            {meta.label}
          </h2>
          <p className="mt-1 text-[15px] text-muted-foreground">{meta.sentence}</p>
        </div>
      </div>
      {result.rationale && (
        <p className="mt-5 max-w-prose font-serif text-[17px] leading-[1.65] text-foreground/90">{result.rationale}</p>
      )}
      <Facts facts={facts} className="mt-6" />
    </section>
  );
}

function Facts({ facts, className }: { facts: [string, string][]; className?: string }) {
  return (
    <dl className={cn("grid grid-cols-2 gap-x-6 gap-y-3 border-t pt-5 sm:grid-cols-3", className)}>
      {facts.map(([term, value]) => (
        <div key={term} className="min-w-0">
          <dt className="text-xs text-muted-foreground">{term}</dt>
          <dd className="truncate text-sm font-medium tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
