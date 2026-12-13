"use client";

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

/** Every study on one time axis; the as-of cutoff slides over the same axis it filters. */
export function EvidenceTimeline({ studies, minYear, maxYear, cutoffYear, onCutoffChange, onCutoffCommit, disabled }: Props) {
  const span = Math.max(1, maxYear - minYear);
  const position = (year: number) => ((year - minYear) / span) * 100;
  const sliderValue = cutoffYear ?? maxYear;
  const toCutoff = (value: number) => (value >= maxYear ? null : value);
  const label = cutoffYear === null ? "All evidence to date" : `Evidence published by end of ${cutoffYear}`;
  const dated = studies
    .map((study) => ({ study, year: yearOf(study.date) }))
    .filter((entry): entry is { study: Study; year: number } => entry.year !== null);

  return (
    <section aria-labelledby="timeline-heading" className="rounded-xl border bg-card px-5 pt-4 pb-5 sm:px-6">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h3 id="timeline-heading" className="text-sm font-medium">
          What the evidence said, and when
        </h3>
        <p className="text-[13px] text-muted-foreground tabular-nums" aria-live="polite">
          {label}
        </p>
      </div>

      <div className="relative mt-6 h-12" aria-hidden={dated.length === 0}>
        <div className="absolute inset-x-0 top-1/2 h-px bg-border" />
        {cutoffYear !== null && (
          <div
            className="absolute inset-y-0 right-0 bg-[repeating-linear-gradient(135deg,transparent_0_5px,color-mix(in_oklab,var(--muted-foreground)_12%,transparent)_5px_6px)]"
            style={{ left: `${position(Math.min(cutoffYear + 0.5, maxYear))}%` }}
          />
        )}
        {dated.map(({ study, year }) => {
          const after = cutoffYear !== null && year > cutoffYear;
          const meta = study.effect ? ANSWER_META[study.effect] : null;
          const Icon = meta?.icon;
          return (
            <a
              key={study.id}
              href={`#study-${study.id}`}
              title={`${formatStudyDate(study.date)}: ${study.title}`}
              aria-label={`${formatStudyDate(study.date)}, study ${study.id}${meta ? `, reports ${meta.label.toLowerCase()}` : ""}${after ? ", after the cutoff" : ""}`}
              className={cn(
                "absolute top-1/2 grid size-7 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full border bg-card text-foreground shadow-sm transition-[opacity,transform] duration-200 ease-out-quart hover:scale-110 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
                after && "border-dashed text-muted-foreground opacity-60",
                study.cited && !after && "border-primary/60 text-primary",
              )}
              style={{ left: `${position(year)}%` }}
            >
              {Icon ? <Icon className="size-3.5" strokeWidth={2.25} aria-hidden /> : <span className="size-1.5 rounded-full bg-muted-foreground" />}
            </a>
          );
        })}
      </div>

      <div className="mt-4">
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
        <div className="mt-2 flex justify-between text-xs text-muted-foreground tabular-nums">
          <span>{minYear}</span>
          <span>{maxYear}</span>
        </div>
      </div>
    </section>
  );
}
