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

type Props = { result: CheckResponse; claim: string; asOfLabel: string; edited: boolean };

export function VerdictPanel({ result, claim, asOfLabel, edited }: Props) {
  const meta = ANSWER_META[result.verdict];
  const Icon = meta.icon;
  const facts: [string, string][] = [
    ["Studies found", String(result.tally.studies)],
    ["Cited in verdict", String(result.tally.cited)],
    ["Evidence window", asOfLabel],
  ];
  const run = `Retriever ${result.retriever}, ${formatLatency(result.latency_ms)}, ${formatCost(result.cost_usd)}`;

  if (result.abstained) {
    return (
      <section
        aria-labelledby="verdict-heading"
        className="rounded-xl border border-caution-border bg-caution-surface p-6 sm:p-7"
      >
        <ClaimChecked claim={claim} edited={edited} className="border-caution-border/70" />
        <div className="flex items-start gap-4">
          <span className="mt-0.5 grid size-10 shrink-0 place-items-center rounded-lg border border-caution-border text-caution">
            <CircleSlash className="size-5" aria-hidden />
          </span>
          <div className="min-w-0">
            <p className="text-sm text-caution">No verdict</p>
            <h2 id="verdict-heading" className="text-[2rem] leading-tight font-semibold tracking-[-0.025em] text-foreground">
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
        <Facts facts={facts} run={run} className="mt-6 border-caution-border/70" />
      </section>
    );
  }

  return (
    <section
      aria-labelledby="verdict-heading"
      className="rounded-xl border bg-card p-6 shadow-[0_1px_0_rgba(16,24,32,0.04),0_8px_24px_-12px_rgba(16,24,32,0.12)] sm:p-7 dark:shadow-[0_0_0_1px_rgba(255,255,255,0.03),0_12px_32px_-16px_rgba(0,0,0,0.6)]"
    >
      <ClaimChecked claim={claim} edited={edited} />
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
      <Facts facts={facts} run={run} className="mt-6" />
    </section>
  );
}

function ClaimChecked({ claim, edited, className }: { claim: string; edited: boolean; className?: string }) {
  return (
    <div className={cn("mb-5 border-b pb-4", className)}>
      <p className="line-clamp-3 font-serif text-[15px] leading-[1.55] text-muted-foreground">
        <span className="sr-only">Claim checked: </span>“{claim}”
      </p>
      {edited && <p className="mt-1.5 text-xs text-caution">Edited in the box since this check. Check again to update the verdict.</p>}
    </div>
  );
}

function Facts({ facts, run, className }: { facts: [string, string][]; run: string; className?: string }) {
  return (
    <div className={cn("border-t pt-5", className)}>
      <dl className="grid grid-cols-1 gap-x-6 gap-y-3 min-[420px]:grid-cols-3">
        {facts.map(([term, value]) => (
          <div key={term} className="min-w-0">
            <dt className="text-xs text-muted-foreground">{term}</dt>
            <dd className="text-[15px] font-medium text-pretty tabular-nums">{value}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-4 text-xs text-muted-foreground tabular-nums">{run}</p>
    </div>
  );
}
