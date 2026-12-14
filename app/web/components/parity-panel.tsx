"use client";

import { AlertTriangle, CheckCircle2, LoaderCircle, RotateCcw } from "lucide-react";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, type ParityResponse, fetchParity } from "@/lib/api";

// Each poll already waits on the server (see fetchParity), so the next one follows almost at once.
const POLL_MS = 250;

type State = { phase: "loading" } | { phase: "error"; error: ApiError } | { phase: "ready"; report: ParityResponse };

export function ParityPanel() {
  const [state, setState] = useState<State>({ phase: "loading" });
  // Each request bumps the key; `rerun` asks the API to replay instead of reporting the last run.
  const [request, setRequest] = useState({ key: 0, rerun: false });

  useEffect(() => {
    const ctrl = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    const tick = async (rerun: boolean) => {
      try {
        const report = await fetchParity(rerun, ctrl.signal);
        setState({ phase: "ready", report });
        if (report.status === "running" || report.status === "idle") {
          timer = setTimeout(() => void tick(false), POLL_MS);
        }
      } catch (error) {
        if (ctrl.signal.aborted) return;
        setState({ phase: "error", error: error instanceof ApiError ? error : new ApiError("server", "Parity check failed.") });
      }
    };
    void tick(request.rerun);
    return () => {
      clearTimeout(timer);
      ctrl.abort();
    };
  }, [request]);

  const load = (rerun: boolean) => setRequest((prev) => ({ key: prev.key + 1, rerun }));

  if (state.phase === "loading") {
    return (
      <div className="grid gap-3 sm:grid-cols-3" aria-label="Loading parity">
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} className="h-24 rounded-xl" />
        ))}
      </div>
    );
  }

  if (state.phase === "error") {
    return (
      <div role="alert" className="flex flex-wrap items-start gap-3 rounded-xl border border-caution-border bg-caution-surface px-5 py-5 sm:px-7">
        <AlertTriangle className="mt-0.5 size-4 shrink-0 text-caution" aria-hidden />
        <div className="flex-1">
          <p className="text-sm font-medium">
            {state.error.kind === "unavailable" ? "Parity can't run yet" : "Parity check failed"}
          </p>
          <p className="mt-0.5 text-sm leading-relaxed text-foreground/80">{state.error.message}</p>
        </div>
        <Button variant="outline" size="sm" onClick={() => load(false)}>
          <RotateCcw aria-hidden />
          Retry
        </Button>
      </div>
    );
  }

  const { report } = state;
  const running = report.status === "running" || report.status === "idle";
  const denominator = Math.max(1, report.completed - report.missing_from_baseline);
  const progress = report.total > 0 ? report.completed / report.total : 0;

  return (
    <div className="space-y-6" aria-live="polite">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-3 text-[14px]">
        {running ? (
          <span className="inline-flex items-center gap-2 text-muted-foreground">
            <LoaderCircle className="size-4 animate-spin" aria-hidden />
            Replaying question {report.completed} of {report.total}
          </span>
        ) : report.status === "failed" ? (
          <span className="inline-flex items-center gap-2 text-destructive">
            <AlertTriangle className="size-4" aria-hidden />
            Run failed ({report.failure ?? "unknown error"})
          </span>
        ) : (
          <span className="inline-flex items-center gap-2">
            <CheckCircle2 className="size-4 text-primary" aria-hidden />
            Finished {report.finished_at ? new Date(report.finished_at).toLocaleString("en-GB") : ""}
          </span>
        )}
        <span className="text-muted-foreground">
          Against <span className="text-foreground">{report.baseline_file}</span> with retriever {report.retriever}
        </span>
        {!running && (
          <Button variant="outline" size="sm" className="ml-auto rounded-full font-sans" onClick={() => load(true)}>
            <RotateCcw aria-hidden />
            Run again
          </Button>
        )}
      </div>

      {running && (
        <div className="h-1 overflow-hidden rounded-full bg-secondary" role="progressbar" aria-valuemin={0} aria-valuemax={report.total} aria-valuenow={report.completed}>
          <div className="h-full bg-primary transition-[width] duration-500 ease-out-quart" style={{ width: `${progress * 100}%` }} />
        </div>
      )}

      <dl className="grid gap-3 sm:grid-cols-3">
        <Stat term="Same studies retrieved" value={report.retrieval_matches} of={denominator} />
        <Stat term="Same verdict" value={report.verdict_matches} of={denominator} />
        <Stat term="Both match" value={report.both_match} of={denominator} emphasis />
      </dl>

      {(report.errors > 0 || report.missing_from_baseline > 0) && (
        <p className="text-[13px] text-muted-foreground">
          {report.errors} questions errored. {report.missing_from_baseline} questions were not in the results file and are
          excluded from the counts.
        </p>
      )}

      {report.mismatches.length > 0 && (
        <section aria-labelledby="mismatch-heading">
          <h2 id="mismatch-heading" className="text-[12px] font-medium tracking-[0.08em] text-muted-foreground uppercase">
            Mismatches{report.mismatches.length >= 25 ? ", first 25" : ""}
          </h2>
          <ul className="mt-3 divide-y divide-dashed rounded-xl border bg-card font-mono text-[12px]">
            {report.mismatches.map((m) => (
              <li key={m.question_id} className="flex flex-wrap gap-x-4 gap-y-1 px-5 py-2.5">
                <span className="font-medium tabular-nums">Question {m.question_id}</span>
                <span className="text-muted-foreground">
                  {m.error
                    ? `Error: ${m.error}`
                    : [!m.retrieval_match && "different studies", !m.verdict_match && "different verdict"].filter(Boolean).join(", ")}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function Stat({ term, value, of, emphasis = false }: { term: string; value: number; of: number; emphasis?: boolean }) {
  return (
    <div className={emphasis ? "rounded-xl border border-ink bg-ink px-6 py-5 text-parchment dark:border-border dark:bg-card" : "rounded-xl border bg-card px-6 py-5"}>
      <dt className={emphasis ? "text-[12px] font-medium tracking-[0.08em] text-parchment/60 uppercase" : "text-[12px] font-medium tracking-[0.08em] text-muted-foreground uppercase"}>
        {term}
      </dt>
      <dd className="mt-3 font-display text-[2.5rem] leading-none tabular-nums">
        {value}
        <span className={emphasis ? "text-[1.25rem] text-parchment/50" : "text-[1.25rem] text-muted-foreground"}> / {of}</span>
      </dd>
    </div>
  );
}
