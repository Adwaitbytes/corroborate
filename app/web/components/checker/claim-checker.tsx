"use client";

import { AlertTriangle, CornerDownLeft, LoaderCircle, RotateCcw } from "lucide-react";
import { type FormEvent, useCallback, useEffect, useId, useRef, useState } from "react";

import { EvidenceList } from "@/components/checker/evidence-list";
import { EvidenceTimeline } from "@/components/checker/evidence-timeline";
import { GraphPath } from "@/components/checker/graph-path";
import { TallyBar } from "@/components/checker/tally-bar";
import { VerdictPanel } from "@/components/checker/verdict-panel";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { ApiError, type CheckResponse, MAX_CLAIM_CHARS, MIN_CLAIM_CHARS, checkClaim } from "@/lib/api";
import { formatStudyDate, yearOf } from "@/lib/effects";

// Real questions from the MedEvidence benchmark, so every example has studies behind it.
const EXAMPLES = [
  "Is the short-term rate of overall lymphocyst formation higher, lower, or the same when comparing retroperitoneal drainage to no drainage?",
  "Is total polyp detection higher, lower, or the same when comparing chromoscopy to conventional endoscopy?",
  "Is the overall risk of postoperative pancreatic fistula higher, lower, or the same when comparing Pancreatojejunostomy (PJ) to Pancreatogastrostomy (PG)?",
  "Is the breast cancer detection rate in women with dense breasts higher, lower, or the same when comparing screening with a combination of mammography and ultrasonography to screening with mammography alone?",
] as const;

const CURRENT_YEAR = new Date().getUTCFullYear();
const CUTOFF_DEBOUNCE_MS = 250;
const TODAY_LABEL = formatStudyDate(new Date().toISOString().slice(0, 10));

type State =
  | { phase: "idle" }
  | { phase: "loading"; claim: string; previous: CheckResponse | null }
  | { phase: "error"; claim: string; error: ApiError }
  | { phase: "done"; claim: string; result: CheckResponse };

export function ClaimChecker() {
  const [draft, setDraft] = useState("");
  const [state, setState] = useState<State>({ phase: "idle" });
  // The undated run anchors the timeline, so dragging the cutoff never hides what exists later.
  const [fullResult, setFullResult] = useState<CheckResponse | null>(null);
  const [cutoff, setCutoff] = useState<number | null>(null);
  const controller = useRef<AbortController | null>(null);
  const cutoffTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const inputId = useId();
  const hintId = useId();

  useEffect(
    () => () => {
      clearTimeout(cutoffTimer.current);
      controller.current?.abort();
    },
    [],
  );

  const run = useCallback(async (claim: string, cutoffYear: number | null, anchor: boolean) => {
    controller.current?.abort();
    const ctrl = new AbortController();
    controller.current = ctrl;
    setState((prev) => ({
      phase: "loading",
      claim,
      // Keep the last answer on screen through back-to-back requests, so controls never unmount mid-drag.
      previous: prev.phase === "done" ? prev.result : prev.phase === "loading" ? prev.previous : null,
    }));
    try {
      const result = await checkClaim(claim, cutoffYear === null ? null : `${cutoffYear}-12-31`, ctrl.signal);
      if (anchor) setFullResult(result);
      setState({ phase: "done", claim, result });
    } catch (error) {
      if (ctrl.signal.aborted) return;
      setState({
        phase: "error",
        claim,
        error: error instanceof ApiError ? error : new ApiError("server", "Something went wrong reading the response."),
      });
    }
  }, []);

  const submit = (claim: string) => {
    clearTimeout(cutoffTimer.current);
    const trimmed = claim.trim();
    if (trimmed.length < MIN_CLAIM_CHARS) return;
    setCutoff(null);
    setFullResult(null);
    void run(trimmed, null, true);
  };

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    submit(draft);
  };

  const claimTooShort = draft.trim().length < MIN_CLAIM_CHARS;
  const busy = state.phase === "loading";
  const activeClaim = state.phase === "idle" ? null : state.claim;
  const shown = state.phase === "done" ? state.result : state.phase === "loading" ? state.previous : null;

  const years = (fullResult?.studies ?? []).map((s) => yearOf(s.date)).filter((y): y is number => y !== null);
  const minYear = years.length > 0 ? Math.min(...years) - 1 : CURRENT_YEAR - 30;
  const asOfLabel = cutoff === null ? `All studies to ${TODAY_LABEL}` : `Studies to 31 Dec ${cutoff}`;

  return (
    <div className="space-y-10">
      <form onSubmit={onSubmit} className="space-y-3" aria-describedby={hintId}>
        <label htmlFor={inputId} className="sr-only">
          Claim or question to check
        </label>
        <div className="group rounded-xl border bg-card shadow-[0_1px_0_rgba(16,24,32,0.04)] transition-[border-color,box-shadow] duration-200 focus-within:border-ring focus-within:ring-3 focus-within:ring-ring/20">
          <Textarea
            id={inputId}
            value={draft}
            maxLength={MAX_CLAIM_CHARS}
            rows={3}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
                e.preventDefault();
                submit(draft);
              }
            }}
            placeholder="Is the rate of lymphocyst formation higher, lower or the same with retroperitoneal drainage vs no drainage?"
            className="min-h-28 resize-none border-0 bg-transparent px-4 pt-3.5 font-serif text-[18px] leading-[1.55] shadow-none placeholder:text-muted-foreground/80 focus-visible:ring-0 sm:px-5 sm:pt-4 md:text-[18px] dark:bg-transparent"
          />
          <div className="flex items-center justify-between gap-3 border-t border-border/70 px-3 py-2 sm:px-4">
            <p id={hintId} className="text-xs text-muted-foreground">
              Name an intervention, a comparator and an outcome.
            </p>
            <span className="ml-auto hidden text-xs text-muted-foreground tabular-nums sm:inline" aria-hidden>
              {draft.length}/{MAX_CLAIM_CHARS}
            </span>
            <Button type="submit" disabled={claimTooShort || busy} className="h-9 px-3 sm:h-8">
              {busy ? <LoaderCircle className="animate-spin" aria-hidden /> : null}
              Check claim
              {!busy && (
                <kbd className="ml-1 hidden items-center gap-0.5 rounded border border-primary-foreground/25 px-1 text-[11px] font-normal opacity-80 sm:inline-flex">
                  ⌘<CornerDownLeft className="size-3" aria-hidden />
                </kbd>
              )}
            </Button>
          </div>
        </div>
      </form>

      {state.phase === "idle" && (
        <section aria-labelledby="examples-heading">
          <h2 id="examples-heading" className="text-sm font-medium">
            Try a question from the benchmark
          </h2>
          <ul className="mt-3 divide-y rounded-xl border bg-card">
            {EXAMPLES.map((example) => (
              <li key={example}>
                <button
                  type="button"
                  onClick={() => {
                    setDraft(example);
                    submit(example);
                  }}
                  className="w-full px-4 py-3 text-left text-[15px] leading-snug text-foreground/85 transition-colors duration-150 first:rounded-t-xl last:rounded-b-xl hover:bg-secondary/60 hover:text-foreground focus-visible:relative focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none sm:px-5"
                >
                  {example}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <div aria-live="polite" aria-busy={busy} className="space-y-6">
        {state.phase === "error" && (
          <ErrorPanel error={state.error} onRetry={() => void run(state.claim, cutoff, fullResult === null)} />
        )}
        {busy && !shown && <ResultSkeleton />}
        {shown && activeClaim && (
          <div className={busy ? "pointer-events-none opacity-60 transition-opacity duration-200" : "transition-opacity duration-200"}>
            <div className="space-y-6">
              <VerdictPanel result={shown} claim={activeClaim} asOfLabel={asOfLabel} edited={draft.trim() !== activeClaim} />
              <TallyBar tally={shown.tally} />
              {fullResult && fullResult.studies.length > 0 && (
                <EvidenceTimeline
                  studies={fullResult.studies}
                  minYear={minYear}
                  maxYear={CURRENT_YEAR}
                  cutoffYear={cutoff}
                  disabled={false}
                  onCutoffChange={setCutoff}
                  onCutoffCommit={(year) => {
                    // Arrow-key nudges commit on every press; wait for the user to settle.
                    clearTimeout(cutoffTimer.current);
                    cutoffTimer.current = setTimeout(() => void run(activeClaim, year, false), CUTOFF_DEBOUNCE_MS);
                  }}
                />
              )}
              {shown.studies.length > 0 && <GraphPath studies={shown.studies} />}
              <EvidenceList studies={shown.studies} />
              {shown.notes.length > 0 && (
                <section aria-labelledby="notes-heading" className="text-[13px] text-muted-foreground">
                  <h3 id="notes-heading" className="font-medium text-foreground">
                    Retriever notes
                  </h3>
                  <ul className="mt-1.5 list-disc space-y-1 pl-5">
                    {shown.notes.map((note) => (
                      <li key={note}>{note}</li>
                    ))}
                  </ul>
                </section>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

const ERROR_TITLE: Record<ApiError["kind"], string> = {
  network: "Can't reach the API",
  unavailable: "Evidence graph offline",
  rate_limited: "Too many checks",
  invalid_request: "Claim not accepted",
  server: "The check failed",
  malformed: "Unreadable response",
};

function ErrorPanel({ error, onRetry }: { error: ApiError; onRetry: () => void }) {
  return (
    <div role="alert" className="flex items-start gap-3 rounded-xl border border-destructive/30 bg-destructive/5 px-5 py-4">
      <AlertTriangle className="mt-0.5 size-4 shrink-0 text-destructive" aria-hidden />
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium">{ERROR_TITLE[error.kind]}</p>
        <p className="mt-0.5 text-sm text-muted-foreground">{error.message}</p>
      </div>
      {error.kind !== "invalid_request" && (
        <Button variant="outline" size="sm" onClick={onRetry}>
          <RotateCcw aria-hidden />
          Retry
        </Button>
      )}
    </div>
  );
}

function ResultSkeleton() {
  return (
    <div className="space-y-6" aria-label="Checking the evidence">
      <div className="rounded-xl border bg-card p-6 sm:p-7">
        <div className="flex gap-4">
          <Skeleton className="size-11 rounded-lg" />
          <div className="flex-1 space-y-2">
            <Skeleton className="h-3.5 w-16" />
            <Skeleton className="h-7 w-48" />
            <Skeleton className="h-4 w-72 max-w-full" />
          </div>
        </div>
        <div className="mt-6 grid grid-cols-3 gap-4 border-t pt-5">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-8" />
          ))}
        </div>
      </div>
      {[0, 1].map((i) => (
        <div key={i} className="space-y-3 rounded-xl border bg-card px-6 py-5">
          <Skeleton className="h-3.5 w-40" />
          <Skeleton className="h-4 w-4/5" />
          <Skeleton className="h-14 w-full" />
        </div>
      ))}
    </div>
  );
}
