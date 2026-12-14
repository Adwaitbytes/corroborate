"use client";

import { AlertTriangle, ArrowRight, CalendarDays, LoaderCircle, RotateCcw, X } from "lucide-react";
import { type FormEvent, useCallback, useEffect, useId, useRef, useState, useSyncExternalStore } from "react";

import { EvidenceList } from "@/components/checker/evidence-list";
import { EvidenceOverTime } from "@/components/checker/evidence-over-time";
import { EvidenceTimeline } from "@/components/checker/evidence-timeline";
import { GraphPath } from "@/components/checker/graph-path";
import { VerdictPanel } from "@/components/checker/verdict-panel";
import { Button } from "@/components/ui/button";
import { Eyebrow, INK_PANEL } from "@/components/ui/panel";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, type CheckResponse, MAX_CLAIM_CHARS, MIN_CLAIM_CHARS, type Study, checkClaim } from "@/lib/api";
import { formatStudyDate, yearOf } from "@/lib/effects";
import { cn } from "@/lib/utils";

// Real questions from the MedEvidence benchmark, so every example has studies behind it.
const EXAMPLES = [
  {
    short: "Drainage · lymphocysts",
    claim:
      "Is the short-term rate of overall lymphocyst formation higher, lower, or the same when comparing retroperitoneal drainage to no drainage?",
  },
  {
    short: "Chromoscopy · polyp detection",
    claim: "Is total polyp detection higher, lower, or the same when comparing chromoscopy to conventional endoscopy?",
  },
  {
    short: "PJ vs PG · pancreatic fistula",
    claim:
      "Is the overall risk of postoperative pancreatic fistula higher, lower, or the same when comparing Pancreatojejunostomy (PJ) to Pancreatogastrostomy (PG)?",
  },
  {
    short: "Ultrasound · dense breasts",
    claim:
      "Is the breast cancer detection rate in women with dense breasts higher, lower, or the same when comparing screening with a combination of mammography and ultrasonography to screening with mammography alone?",
  },
] as const;

const TODAY_ISO = new Date().toISOString().slice(0, 10);
const CURRENT_YEAR = new Date().getUTCFullYear();
const CUTOFF_DEBOUNCE_MS = 250;
// Matches the per-attempt deadline in lib/api.ts, after which the request is retried once.
const RETRY_AFTER_S = 30;

type State =
  | { phase: "idle" }
  | { phase: "loading"; claim: string; previous: CheckResponse | null }
  | { phase: "error"; claim: string; error: ApiError }
  | { phase: "done"; claim: string; result: CheckResponse };

const subscribeNoop = () => () => {};
function useIsMac(): boolean {
  return useSyncExternalStore(
    subscribeNoop,
    () => /Mac|iPhone|iPad/.test(navigator.platform),
    () => true,
  );
}

function mergeStudies(seen: Study[], incoming: Study[]): Study[] {
  const byId = new Map(seen.map((s) => [s.id, s]));
  for (const study of incoming) if (!byId.has(study.id)) byId.set(study.id, study);
  return [...byId.values()];
}

export function ClaimChecker() {
  const [draft, setDraft] = useState("");
  const [asOf, setAsOf] = useState<string | null>(null);
  const [state, setState] = useState<State>({ phase: "idle" });
  // Every study any check of this claim has returned, so moving the cutoff never hides what exists later.
  const [seen, setSeen] = useState<Study[]>([]);
  const controller = useRef<AbortController | null>(null);
  const cutoffTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const inputId = useId();
  const hintId = useId();
  const dateId = useId();
  const isMac = useIsMac();

  useEffect(
    () => () => {
      clearTimeout(cutoffTimer.current);
      controller.current?.abort();
    },
    [],
  );

  const run = useCallback(async (claim: string, cutoff: string | null) => {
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
      const result = await checkClaim(claim, cutoff, ctrl.signal);
      setSeen((prev) => mergeStudies(prev, result.studies));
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
    setSeen([]);
    void run(trimmed, asOf);
  };

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    submit(draft);
  };

  const claimTooShort = draft.trim().length < MIN_CLAIM_CHARS;
  const busy = state.phase === "loading";
  const activeClaim = state.phase === "idle" ? null : state.claim;
  const shown = state.phase === "done" ? state.result : state.phase === "loading" ? state.previous : null;

  const cutoffYear = asOf ? yearOf(asOf) : null;
  const years = seen.map((s) => yearOf(s.date)).filter((y): y is number => y !== null);
  const minYear = years.length > 0 ? Math.min(...years) - 1 : CURRENT_YEAR - 30;
  const asOfLabel = asOf === null ? `To ${formatStudyDate(TODAY_ISO)}` : `To ${formatStudyDate(asOf)}`;

  return (
    <div className="space-y-14">
      <form onSubmit={onSubmit} aria-describedby={hintId} className="max-w-3xl">
        <label htmlFor={inputId} className="sr-only">
          Claim or question to check
        </label>
        <div className="rounded-xl border border-foreground/15 bg-card shadow-[0_1px_0_color-mix(in_oklab,var(--ink)_5%,transparent),0_18px_40px_-28px_color-mix(in_oklab,var(--ink)_45%,transparent)] transition-[border-color,box-shadow] duration-200 focus-within:border-primary focus-within:ring-4 focus-within:ring-primary/12">
          <textarea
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
            placeholder="Is lymphocyst formation higher, lower or the same with retroperitoneal drainage than without?"
            className="field-sizing-content block min-h-36 w-full resize-none bg-transparent px-5 pt-5 pb-3 font-display text-[1.5rem] leading-[1.35] tracking-[-0.005em] text-foreground outline-none placeholder:text-muted-foreground/70 sm:px-7 sm:pt-6 sm:text-[1.75rem]"
          />
          <div className="flex flex-wrap items-center gap-x-3 gap-y-3 border-t border-foreground/15 px-4 py-3 sm:px-5">
            <div className="flex items-center gap-2">
              <label
                htmlFor={dateId}
                className="text-[12px] font-medium tracking-[0.08em] flex items-center gap-1.5 text-muted-foreground uppercase"
              >
                <CalendarDays className="size-3.5" aria-hidden />
                As of
              </label>
              <input
                id={dateId}
                type="date"
                max={TODAY_ISO}
                value={asOf ?? ""}
                onChange={(e) => setAsOf(e.target.value || null)}
                className="h-8 rounded-md border border-foreground/15 bg-background px-2 font-mono text-[12px] text-foreground tabular-nums transition-colors outline-none hover:border-foreground/30 focus-visible:border-primary focus-visible:ring-3 focus-visible:ring-primary/20 dark:[color-scheme:dark]"
              />
              {asOf && (
                <button
                  type="button"
                  onClick={() => setAsOf(null)}
                  className="grid size-7 place-items-center rounded-md text-muted-foreground hover:bg-secondary hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                >
                  <X className="size-3.5" aria-hidden />
                  <span className="sr-only">Clear the as-of date</span>
                </button>
              )}
            </div>
            <p id={hintId} className="sr-only">
              Name an intervention, a comparator and an outcome
            </p>
            <span className="ml-auto hidden font-mono text-[12px] text-muted-foreground tabular-nums sm:inline" aria-hidden>
              {draft.length}/{MAX_CLAIM_CHARS}
            </span>
            <Button type="submit" disabled={claimTooShort || busy} className="h-10 gap-2 rounded-full px-5 text-[14px] max-sm:ml-auto">
              {busy ? <LoaderCircle className="animate-spin" aria-hidden /> : null}
              {busy ? "Checking" : "Check claim"}
              {!busy && (
                <kbd className="hidden rounded border border-primary-foreground/30 px-1.5 py-px font-mono text-[12px] font-normal opacity-85 sm:inline">
                  {isMac ? "⌘" : "Ctrl"} ↵
                </kbd>
              )}
            </Button>
          </div>
        </div>
      </form>

      {state.phase === "idle" && (
        <section aria-labelledby="examples-heading" className="max-w-3xl space-y-10">
          <div>
            <Eyebrow as="h2" id="examples-heading">
              Try a question from the benchmark
            </Eyebrow>
            <ul className="mt-4 flex flex-wrap gap-2">
              {EXAMPLES.map((example) => (
                <li key={example.short}>
                  <button
                    type="button"
                    title={example.claim}
                    onClick={() => {
                      setDraft(example.claim);
                      submit(example.claim);
                    }}
                    className="group inline-flex h-9 items-center gap-2 rounded-full border border-foreground/15 bg-card px-4 text-[14px] text-foreground/85 transition-[border-color,background-color,color,transform] duration-150 hover:border-primary hover:text-primary focus-visible:ring-3 focus-visible:ring-ring/40 focus-visible:outline-none active:scale-[0.98]"
                  >
                    {example.short}
                    <ArrowRight className="size-3.5 opacity-50 transition-transform duration-150 group-hover:translate-x-0.5 group-hover:opacity-100" aria-hidden />
                    <span className="sr-only">: {example.claim}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
          <EmptyState />
        </section>
      )}

      <div aria-live="polite" aria-busy={busy} className="space-y-12">
        {state.phase === "error" && <div className="max-w-3xl"><ErrorPanel error={state.error} onRetry={() => void run(state.claim, asOf)} /></div>}
        {busy && !shown && <LoadingState />}
        {shown && activeClaim && (
          <div
            className={cn(
              "grid gap-12 transition-opacity duration-200 lg:grid-cols-[400px_minmax(0,1fr)]",
              busy && "pointer-events-none opacity-55",
            )}
          >
            <div className={RAIL_CLASS}>
              <VerdictPanel result={shown} claim={activeClaim} asOfLabel={asOfLabel} edited={draft.trim() !== activeClaim} />
              {shown.studies.length > 0 && <GraphPath key={shown.studies.map((s) => s.id).join()} studies={shown.studies} />}
            </div>
            <div className="min-w-0 space-y-12">
            {seen.length > 0 && (
              <EvidenceOverTime studies={seen} minYear={minYear} maxYear={CURRENT_YEAR} cutoffYear={cutoffYear} />
            )}
            {seen.length > 0 && (
              <EvidenceTimeline
                studies={seen}
                minYear={minYear}
                maxYear={CURRENT_YEAR}
                cutoffYear={cutoffYear}
                disabled={false}
                onCutoffChange={(year) => setAsOf(year === null ? null : `${year}-12-31`)}
                onCutoffCommit={(year) => {
                  // Arrow-key nudges commit on every press; wait for the user to settle.
                  clearTimeout(cutoffTimer.current);
                  cutoffTimer.current = setTimeout(
                    () => void run(activeClaim, year === null ? null : `${year}-12-31`),
                    CUTOFF_DEBOUNCE_MS,
                  );
                }}
              />
            )}
            <EvidenceList studies={shown.studies} />
            {shown.notes.length > 0 && (
              <section aria-labelledby="notes-heading" className="border-t pt-6">
                <Eyebrow as="h3" id="notes-heading">
                  Retriever notes
                </Eyebrow>
                <ul className="mt-3 space-y-1.5 text-[13px] leading-relaxed text-muted-foreground">
                  {shown.notes.map((note) => (
                    <li key={note}>— {note}</li>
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

// At lg the verdict and graph path stay in view while the evidence scrolls; the rail scrolls on its own if taller.
const RAIL_CLASS =
  "min-w-0 space-y-12 lg:sticky lg:top-24 lg:max-h-[calc(100dvh-7rem)] lg:self-start lg:overflow-y-auto lg:overscroll-contain lg:pr-1 lg:[scrollbar-width:thin]";

function EmptyState() {
  const parts = [
    ["01", "Verdict", "Higher, lower, no difference, uncertain, or an abstention when the evidence is missing."],
    ["02", "Graph path", "The intervention, comparator and outcome the claim matched, and every finding on it."],
    ["03", "Sources", "Each study with its date and a verbatim quote, so every verdict traces to a sentence."],
  ] as const;
  return (
    <div className="grid gap-px overflow-hidden rounded-xl border bg-border sm:grid-cols-3">
      {parts.map(([n, title, body]) => (
        <div key={n} className="bg-background px-5 py-6 sm:px-6">
          <p className="font-mono text-[12px] text-muted-foreground tabular-nums">{n}</p>
          <p className="mt-3 font-display text-[1.5rem] leading-none">{title}</p>
          <p className="mt-2.5 text-[14px] leading-relaxed text-muted-foreground">{body}</p>
        </div>
      ))}
    </div>
  );
}

// What /api/check does for every claim, in order. Shown as a description, not as fake progress: the API
// answers in one response, so the page can't know which step is running.
const PIPELINE = ["Match claim to graph", "Walk findings to studies", "Read with one model"] as const;

function LoadingState() {
  const [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    const started = performance.now();
    const id = setInterval(() => setElapsed(Math.floor((performance.now() - started) / 1000)), 250);
    return () => clearInterval(id);
  }, []);
  const retrying = elapsed >= RETRY_AFTER_S;

  return (
    <div className="grid gap-12 lg:grid-cols-[400px_minmax(0,1fr)]" role="status" aria-label="Checking the evidence">
      <section className={cn("overflow-hidden rounded-xl", INK_PANEL)}>
        <div>
          <div className="p-6 sm:p-8">
            <Eyebrow tone="ink" className="flex items-center gap-2">
              <LoaderCircle className="size-3.5 animate-spin" aria-hidden />
              Checking · <span className="font-mono tabular-nums">{elapsed}s</span>
            </Eyebrow>
            <div className="mt-6 space-y-3">
              <Skeleton className="h-4 w-11/12 bg-parchment/10" />
              <Skeleton className="h-4 w-3/5 bg-parchment/10" />
            </div>
            <Skeleton className="mt-10 h-16 w-64 max-w-full bg-parchment/12" />
            <Skeleton className="mt-4 h-4 w-80 max-w-full bg-parchment/10" />
          </div>
          <div className="border-t border-parchment/12 p-6 sm:p-8">
            <Eyebrow tone="ink">The API is</Eyebrow>
            <ol className="mt-5 space-y-3">
              {PIPELINE.map((step, i) => (
                <li key={step} className="flex items-center gap-3 text-[14px] text-parchment/85">
                  <span className="font-mono text-[12px] text-parchment/50 tabular-nums">0{i + 1}</span>
                  <span
                    className="h-px w-6 bg-parchment/30 motion-safe:animate-pulse"
                    style={{ animationDelay: `${i * 300}ms` }}
                    aria-hidden
                  />
                  {step}
                </li>
              ))}
            </ol>
            <p className="mt-6 text-[13px] leading-relaxed text-parchment/65">
              {retrying
                ? `No answer after ${RETRY_AFTER_S} s, so the request is being sent once more.`
                : "Usually under a second for a benchmark question; a new claim can take up to about 20 s."}
            </p>
          </div>
        </div>
      </section>
      <div className="min-w-0 space-y-4">
        <Skeleton className="h-3 w-40" />
        {[0, 1].map((i) => (
          <div key={i} className="space-y-4 rounded-xl border bg-card p-6">
            <Skeleton className="h-3 w-56" />
            <Skeleton className="h-4 w-4/5" />
            <Skeleton className="h-14 w-full" />
          </div>
        ))}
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
    <div role="alert" className="flex flex-wrap items-start gap-4 rounded-xl border border-caution-border bg-caution-surface px-5 py-5 sm:px-7">
      <AlertTriangle className="mt-1 size-4 shrink-0 text-caution" aria-hidden />
      <div className="min-w-0 flex-1">
        <p className="font-display text-[1.5rem] leading-tight text-caution">{ERROR_TITLE[error.kind]}</p>
        <p className="mt-1 text-[14px] leading-relaxed text-foreground/80">{error.message}</p>
      </div>
      {error.kind !== "invalid_request" && (
        <Button variant="outline" onClick={onRetry} className="rounded-full border-caution-border bg-transparent">
          <RotateCcw aria-hidden />
          Try again
        </Button>
      )}
    </div>
  );
}
