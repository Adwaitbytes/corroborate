"use client";

import { Eyebrow } from "@/components/ui/panel";
import { Slider } from "@/components/ui/slider";
import type { Study } from "@/lib/api";
import { ANSWER_META, formatStudyDate, yearOf } from "@/lib/effects";
import { cn } from "@/lib/utils";

type Props = {
  studies: Study[];
  minYear: number;
  maxYear: number;
  cutoffYear: number | null;
  onCutoffChange: (year: number | null) => void;
  onCutoffCommit: (year: number | null) => void;
  disabled: boolean;
};

const TICK_COUNT = 6;
const ROW_PX = 34;

function ticks(minYear: number, maxYear: number): number[] {
  const span = maxYear - minYear;
  if (span <= TICK_COUNT) return Array.from({ length: span + 1 }, (_, i) => minYear + i);
  return Array.from({ length: TICK_COUNT }, (_, i) => Math.round(minYear + (span * i) / (TICK_COUNT - 1)));
}

/** Every study on one time axis; the as-of cutoff slides over the same axis it filters. */
export function EvidenceTimeline({ studies, minYear, maxYear, cutoffYear, onCutoffChange, onCutoffCommit, disabled }: Props) {
  const span = Math.max(1, maxYear - minYear);
  const position = (year: number) => ((year - minYear) / span) * 100;
  const sliderValue = cutoffYear ?? maxYear;
  const toCutoff = (value: number) => (value >= maxYear ? null : value);
  const markerYear = cutoffYear ?? maxYear;
  const dated = studies
    .map((study) => ({ study, year: yearOf(study.date) }))
    .filter((entry): entry is { study: Study; year: number } => entry.year !== null);
  const ordered = [...dated].sort((x, y) => x.study.date.localeCompare(y.study.date));
  const inWindow = dated.filter(({ year }) => cutoffYear === null || year <= cutoffYear).length;

  return (
    <section aria-labelledby="timeline-heading" className="rounded-xl border bg-card">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2 px-5 pt-6 sm:px-8">
        <div>
          <Eyebrow>As of</Eyebrow>
          <h3 id="timeline-heading" className="mt-2.5 font-display text-[1.75rem] leading-[1.05] tracking-[-0.01em]">
            What the evidence said, and when
          </h3>
        </div>
        <p className="font-mono text-[12px] text-muted-foreground tabular-nums" aria-live="polite">
          {cutoffYear === null ? "All evidence to date" : `Published by 31 Dec ${cutoffYear}`} · {inWindow} of {dated.length}
        </p>
      </div>

      <div className="px-5 pb-6 sm:px-8">
        <div className="relative mt-10" style={{ height: `${Math.max(3, ordered.length) * ROW_PX + 16}px` }}>
          {ticks(minYear, maxYear).map((year) => (
            <div key={year} className="absolute inset-y-0 w-px border-l border-dashed border-border" style={{ left: `${position(year)}%` }}>
              <span
                className={cn(
                  "absolute -bottom-6 font-mono text-[10.5px] text-muted-foreground tabular-nums",
                  year === maxYear ? "right-0" : year === minYear ? "left-0" : "-translate-x-1/2",
                )}
              >
                {year}
              </span>
            </div>
          ))}
          <div className="absolute inset-x-0 bottom-0 h-px bg-foreground/25" />
          {cutoffYear !== null && (
            <div
              className="absolute inset-y-0 right-0 bg-[repeating-linear-gradient(135deg,transparent_0_5px,color-mix(in_oklab,var(--muted-foreground)_14%,transparent)_5px_6px)]"
              style={{ left: `${position(Math.min(cutoffYear + 0.5, maxYear))}%` }}
            />
          )}
          <div
            className="absolute -top-3 bottom-0 w-px bg-primary transition-[left] duration-300 ease-out-quart"
            style={{ left: `${position(Math.min(markerYear + (cutoffYear === null ? 0 : 0.5), maxYear))}%` }}
          >
            <span
              className={cn(
                "absolute -top-3 rounded-full bg-primary px-2 py-0.5 font-mono text-[10px] tracking-[0.08em] whitespace-nowrap text-primary-foreground uppercase",
                cutoffYear === null || position(markerYear) > 70 ? "right-0" : "left-0",
              )}
            >
              {cutoffYear === null ? "Today" : `As of ${cutoffYear}`}
            </span>
          </div>
          <ol aria-label="Studies by publication date">
            {ordered.map(({ study, year }, row) => {
              const after = cutoffYear !== null && year > cutoffYear;
              const meta = study.effect ? ANSWER_META[study.effect] : null;
              const Icon = meta?.icon;
              const left = position(year);
              const flip = left > 50;
              return (
                <li key={study.id} className="absolute" style={{ left: `${left}%`, top: `${row * ROW_PX}px` }}>
                  <a
                    href={`#study-${study.id}`}
                    title={study.title}
                    aria-label={`${formatStudyDate(study.date)}, study ${study.id}${meta ? `, reports ${meta.label.toLowerCase()}` : ""}${study.cited ? ", cited" : ""}${after ? ", after the cutoff" : ""}`}
                    className={cn(
                      "flex h-[26px] items-center gap-1.5 rounded-md border py-0.5 pr-2 pl-0.5 font-mono text-[10.5px] whitespace-nowrap shadow-[0_1px_0_color-mix(in_oklab,var(--ink)_6%,transparent)] transition-[opacity,transform,border-color] duration-200 ease-out-quart hover:-translate-y-px hover:border-primary focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
                      flip && "-translate-x-full hover:-translate-x-full",
                      after ? "border-dashed border-foreground/25 bg-card text-muted-foreground opacity-60" : "border-foreground/20 bg-background text-foreground",
                    )}
                  >
                    <span
                      className={cn(
                        "rounded-[4px] px-1.5 py-[3px] tabular-nums",
                        study.cited && !after ? "bg-ink text-parchment dark:bg-primary dark:text-primary-foreground" : "bg-secondary",
                      )}
                    >
                      {formatStudyDate(study.date)}
                    </span>
                    {Icon && <Icon className="size-3" strokeWidth={2.25} aria-hidden />}
                    <span className="max-sm:hidden">Study {study.id}</span>
                  </a>
                </li>
              );
            })}
          </ol>
        </div>

        <div className="mt-12">
          <Slider
            aria-label="Evidence cutoff year"
            min={minYear}
            max={maxYear}
            step={1}
            value={[sliderValue]}
            disabled={disabled}
            onValueChange={(value) => {
              const year = Array.isArray(value) ? value[0] : value;
              if (typeof year === "number") onCutoffChange(toCutoff(year));
            }}
            onValueCommitted={(value) => {
              const year = Array.isArray(value) ? value[0] : value;
              if (typeof year === "number") onCutoffCommit(toCutoff(year));
            }}
          />
          <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 font-mono text-[10.5px] tracking-[0.06em] text-muted-foreground uppercase">
            <span>Drag to re-check the claim as of an earlier year</span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-4 rounded-[3px] bg-ink dark:bg-primary" aria-hidden /> Cited
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-2.5 w-4 rounded-[3px] border border-dashed border-foreground/40" aria-hidden /> After cutoff
            </span>
          </div>
        </div>
      </div>
    </section>
  );
}
