import type { Metadata } from "next";

import { pageMetadata } from "@/app/page-metadata";

import { HalftoneHero } from "@/components/ui/halftone-hero";
import { Eyebrow, InkPanel, SectionHeading } from "@/components/ui/panel";
import { ParityPanel } from "@/components/parity-panel";
import { LOADTEST, type LoadRun, PARITY, formatMs } from "@/lib/results";
import { cn } from "@/lib/utils";

export const metadata: Metadata = pageMetadata({ title: "Parity", description: "Whether the deployed backend reproduces the benchmark: retrieval and verdict parity against the offline run, plus the load test.", path: "/parity" });

const STAMP = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  timeZone: "UTC",
  timeZoneName: "short",
});

export default function ParityPage() {
  const report = PARITY.report;
  const stats: [string, number][] = [
    ["Same studies retrieved", report.retrieval_matches],
    ["Same verdict", report.verdict_matches],
    ["Both match", report.both_match],
  ];
  const latencyMax = Math.max(LOADTEST.first_run.latency_ms_successful.max, LOADTEST.rerun.latency_ms_successful.max);

  return (
    <>
      <HalftoneHero
        image="ruins"
        eyebrow="Parity · production deployment"
        title={`${report.both_match} of ${report.total} questions reproduced in production.`}
      >
        Every benchmark question replayed through the deployed HydraDB graph retriever, compared with the committed scored
        run: the same studies and the same verdict, question by question.
      </HalftoneHero>

      <div className="container-x section-y space-y-24">
        <InkPanel aria-labelledby="recorded-heading" className="overflow-hidden">
          <div className="p-6 sm:p-10">
            <Eyebrow tone="ink">Recorded run · {report.retriever} against {PARITY.baseline}</Eyebrow>
            <h2 id="recorded-heading" className="mt-4 font-display text-d2">
              {report.errors === 0 && report.both_match === report.total ? "No mismatches" : "Mismatches found"}
            </h2>
          </div>
          <dl className="grid gap-px border-t border-parchment/12 bg-parchment/12 sm:grid-cols-3">
            {stats.map(([term, value]) => (
              <div key={term} className="bg-ink px-6 py-6 dark:bg-card sm:px-10">
                <dt className="text-[12px] font-medium tracking-[0.08em] text-parchment/60 uppercase">{term}</dt>
                <dd className="mt-3 font-display text-[3rem] leading-none tabular-nums">
                  {value}
                  <span className="text-[1.5rem] text-parchment/50"> / {report.total}</span>
                </dd>
                <div className="mt-4 flex h-6 items-end gap-[2px]" aria-hidden>
                  {Array.from({ length: 40 }, (_, i) => (
                    <span
                      key={i}
                      className={cn("w-full rounded-[1px]", i < Math.round((value / report.total) * 40) ? "h-full bg-parchment/85" : "h-2/5 bg-parchment/20")}
                    />
                  ))}
                </div>
              </div>
            ))}
          </dl>
          <p className="border-t border-parchment/12 px-6 py-4 font-mono text-[12px] leading-relaxed text-parchment/60 sm:px-10">
            {report.errors} errors · finished {report.finished_at ? STAMP.format(new Date(report.finished_at)) : "n/a"}
            {report.duration_ms !== null ? ` · ${formatMs(report.duration_ms)}` : ""} · {PARITY.deployment}
          </p>
        </InkPanel>

        <section aria-labelledby="load-heading">
          <SectionHeading
            id="load-heading"
            eyebrow="Load test · 300 POST /api/check · concurrency 20"
            title="Two runs, reported as they happened"
          />
          <div className="mt-8 grid gap-4 lg:grid-cols-2">
            <LoadCard title="First run, fresh deployment" run={LOADTEST.first_run} max={latencyMax} />
            <LoadCard title="Rerun, ten minutes later" run={LOADTEST.rerun} max={latencyMax} />
          </div>
          <p className="mt-6 max-w-[75ch] text-[14px] leading-relaxed text-muted-foreground">{LOADTEST.note}</p>
        </section>

        <section aria-labelledby="live-heading">
          <SectionHeading
            id="live-heading"
            eyebrow="Live"
            title="Ask the API right now"
            aside="Reports the last replay; run again to replay all questions"
          />
          <div className="mt-8">
            <ParityPanel />
          </div>
        </section>
      </div>
    </>
  );
}

function LoadCard({ title, run, max }: { title: string; run: LoadRun; max: number }) {
  const clean = run.errors === 0;
  const lat = run.latency_ms_successful;
  const bars: [string, number][] = [
    ["p50", lat.p50],
    ["p95", lat.p95],
    ["p99", lat.p99],
  ];
  return (
    <article className={cn("flex flex-col rounded-xl border p-6 sm:p-8", clean ? "bg-card" : "border-caution-border bg-caution-surface")}>
      <div className="flex items-start justify-between gap-4">
        <div>
          <Eyebrow className={cn(!clean && "text-caution")}>{title}</Eyebrow>
          <p className="mt-3 font-display text-[3rem] leading-none tabular-nums">
            {run.ok}
            <span className="text-[1.5rem] text-muted-foreground"> / {run.requests}</span>
          </p>
          <p className="mt-2 text-[14px] text-muted-foreground">answered</p>
        </div>
        <dl className="text-right font-mono text-[12px] tabular-nums">
          <dt className="sr-only">Throughput</dt>
          <dd>{run.throughput_rps.toFixed(2)} req/s</dd>
          <dt className="sr-only">Duration</dt>
          <dd className="text-muted-foreground">{run.duration_s.toFixed(1)} s total</dd>
        </dl>
      </div>
      {!clean && (
        <p className="mt-4 font-mono text-[12px] text-caution">
          {run.errors} never reached the API ·{" "}
          {Object.entries(run.error_breakdown)
            .map(([kind, n]) => `${n} ${kind}`)
            .join(" · ")}
        </p>
      )}
      <dl className="mt-8 space-y-3">
        {bars.map(([term, ms]) => (
          <div key={term} className="grid grid-cols-[2.5rem_minmax(0,1fr)_4.5rem] items-center gap-3 font-mono text-[12px] tabular-nums">
            <dt className="text-muted-foreground uppercase">{term}</dt>
            <span className="relative h-2" aria-hidden>
              <span className="absolute inset-0 rounded-full bg-foreground/8" />
              <span className="absolute inset-y-0 left-0 rounded-full bg-primary" style={{ width: `${Math.max(1, (ms / max) * 100)}%` }} />
            </span>
            <dd className="text-right">{formatMs(ms)}</dd>
          </div>
        ))}
      </dl>
      <p className="text-[12px] font-medium tracking-[0.08em] mt-4 text-muted-foreground uppercase">
        Latency of successful requests · shared scale to {formatMs(max)}
      </p>
    </article>
  );
}
