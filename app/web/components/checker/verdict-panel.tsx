import { TallyBar } from "@/components/checker/tally-bar";
import { Eyebrow, INK_ACCENT, InkPanel } from "@/components/ui/panel";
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
  const run: [string, string][] = [
    ["Retriever", result.retriever],
    ["Latency", formatLatency(result.latency_ms)],
    ["Cost", formatCost(result.cost_usd)],
    ["Evidence", asOfLabel],
  ];

  if (result.abstained) {
    return (
      <section
        aria-labelledby="verdict-heading"
        className="relative overflow-hidden rounded-xl border border-dashed border-caution-border bg-caution-surface"
      >
        <div className="grid gap-8 p-6 sm:p-9 md:grid-cols-[minmax(0,1fr)_auto]">
          <div className="min-w-0">
            <ClaimChecked claim={claim} edited={edited} tone="caution" />
            <Eyebrow className="mt-8 text-caution">Corroborate abstained</Eyebrow>
            <h2
              id="verdict-heading"
              className="mt-3 font-display text-[3.25rem] leading-[0.95] tracking-[-0.02em] text-caution sm:text-[4.5rem]"
            >
              No verdict<span className="text-caution/55">.</span>
            </h2>
            <p className="mt-2 font-display text-[1.6rem] leading-tight text-foreground/80 italic">Insufficient data</p>
            <p className="mt-5 max-w-[60ch] text-[15px] leading-relaxed text-foreground/85">
              {result.abstain_reason ?? meta.sentence} It abstains rather than guess.
            </p>
            {result.rationale && (
              <p className="mt-3 max-w-[60ch] text-[15px] leading-relaxed text-foreground/75">{result.rationale}</p>
            )}
          </div>
          <dl className="grid content-start gap-x-6 gap-y-4 border-t border-dashed border-caution-border pt-5 font-mono text-[12px] sm:grid-cols-2 md:w-60 md:grid-cols-1 md:border-t-0 md:border-l md:pt-0 md:pl-6">
            <Fact term="Studies found" value={String(result.tally.studies)} />
            {run.map(([term, value]) => (
              <Fact key={term} term={term} value={value} />
            ))}
          </dl>
        </div>
      </section>
    );
  }

  const Icon = meta.icon;
  return (
    <InkPanel aria-labelledby="verdict-heading" className="overflow-hidden">
      <div className="grid md:grid-cols-[minmax(0,1.45fr)_minmax(0,1fr)]">
        <div className="min-w-0 p-6 sm:p-9">
          <ClaimChecked claim={claim} edited={edited} tone="ink" />
          <Eyebrow tone="ink" className="mt-8 flex items-center gap-2">
            <Icon className={cn("size-3.5", INK_ACCENT)} strokeWidth={2.25} aria-hidden />
            Verdict
          </Eyebrow>
          <h2
            id="verdict-heading"
            className="mt-3 font-display text-[3.5rem] leading-[0.92] tracking-[-0.025em] text-balance motion-safe:animate-in motion-safe:fade-in motion-safe:slide-in-from-bottom-1 motion-safe:duration-500 sm:text-[5rem]"
          >
            {meta.label}
            <span className={INK_ACCENT}>.</span>
          </h2>
          <p className="mt-3 max-w-[48ch] text-[15px] leading-relaxed text-parchment/75">{meta.sentence}</p>
          {result.rationale && (
            <p className="mt-6 max-w-[60ch] border-t border-parchment/15 pt-5 text-[15px] leading-[1.7] text-parchment/90">
              {result.rationale}
            </p>
          )}
        </div>
        <div className="flex flex-col border-t border-parchment/12 p-6 sm:p-9 md:border-t-0 md:border-l">
          <TallyBar tally={result.tally} />
          {result.tally.studies > 0 && (
            <p className="mt-6 border-t border-parchment/12 pt-4 font-mono text-[12px] text-parchment/70 tabular-nums">
              {result.tally.cited} of {result.tally.studies} cited in the verdict
            </p>
          )}
        </div>
      </div>
      <dl className="grid grid-cols-2 gap-px border-t border-parchment/12 bg-parchment/12 sm:grid-cols-4">
        {run.map(([term, value]) => (
          <div key={term} className="min-w-0 bg-ink px-6 py-4 dark:bg-card sm:px-9">
            <dt className="font-mono text-[10.5px] tracking-[0.14em] text-parchment/55 uppercase">{term}</dt>
            <dd className="mt-1.5 truncate font-mono text-[13px] text-parchment tabular-nums" title={value}>
              {value}
            </dd>
          </div>
        ))}
      </dl>
    </InkPanel>
  );
}

function ClaimChecked({ claim, edited, tone }: { claim: string; edited: boolean; tone: "ink" | "caution" }) {
  return (
    <div>
      <Eyebrow tone={tone === "ink" ? "ink" : "page"}>Claim checked</Eyebrow>
      <p
        className={cn(
          "mt-2.5 line-clamp-3 max-w-[62ch] font-display text-[1.2rem] leading-[1.4]",
          tone === "ink" ? "text-parchment/85" : "text-foreground/80",
        )}
      >
        “{claim}”
      </p>
      {edited && (
        <p className={cn("mt-2 font-mono text-[11px]", tone === "ink" ? INK_ACCENT : "text-caution")}>
          Edited since this check. Check again to update the verdict.
        </p>
      )}
    </div>
  );
}

function Fact({ term, value }: { term: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-[10.5px] tracking-[0.14em] text-caution/80 uppercase">{term}</dt>
      <dd className="mt-1 truncate text-[13px] text-foreground tabular-nums" title={value}>
        {value}
      </dd>
    </div>
  );
}
