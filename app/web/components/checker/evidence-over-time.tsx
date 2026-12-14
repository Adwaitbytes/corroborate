import { ticks } from "@/components/checker/evidence-timeline";
import { Eyebrow } from "@/components/ui/panel";
import type { Study } from "@/lib/api";
import {
  cumulativeByYear,
  describeShift,
  DIRECTIONS,
  hasEnoughReportedDirections,
  type Direction,
  pluralityShifts,
  type YearPoint,
} from "@/lib/evidence-over-time";
import { cn } from "@/lib/utils";

type Props = {
  studies: Study[];
  minYear: number;
  maxYear: number;
  cutoffYear: number | null;
};

// Same ramp as the tally bar, inverted for a light card: ink and ultramarine for the two directions, fading
// greys for the answers that settle less. Never red/green: these are directions, not good or bad.
const BAND: Record<Direction, { label: string; fill: string; swatch: string }> = {
  higher: { label: "Higher", fill: "fill-foreground", swatch: "bg-foreground" },
  lower: { label: "Lower", fill: "fill-primary", swatch: "bg-primary" },
  "no difference": { label: "No difference", fill: "fill-foreground/45", swatch: "bg-foreground/45" },
  "uncertain effect": { label: "Uncertain effect", fill: "fill-foreground/20", swatch: "bg-foreground/20" },
  "not reported": {
    label: "No finding",
    fill: "fill-foreground/[0.09]",
    swatch: "bg-foreground/[0.07] ring-1 ring-inset ring-foreground/25",
  },
};

const VIEW_W = 1000;
const VIEW_H = 100;

function bandBounds(point: YearPoint, index: number): [number, number] {
  let below = 0;
  for (let i = 0; i < index; i++) below += point.counts[DIRECTIONS[i] as Direction];
  return [below, below + point.counts[DIRECTIONS[index] as Direction]];
}

/** Running count of each retrieved trial's reported direction, by publication year. Descriptive, not a verdict. */
export function EvidenceOverTime({ studies, minYear, maxYear, cutoffYear }: Props) {
  // A chart that is mostly "No finding" reads as broken; the tally already reports how few studies have a direction.
  if (!hasEnoughReportedDirections(studies)) return null;
  const points = cumulativeByYear(studies);
  const last = points.at(-1);
  if (!last) return null;

  const shifts = pluralityShifts(points);
  const undated = studies.length - last.total;
  const span = Math.max(1, maxYear - minYear);
  const position = (year: number) => (Math.min(Math.max(year, minYear), maxYear) - minYear) / span;
  const height = (count: number) => VIEW_H - (count / last.total) * VIEW_H;
  const markerYear = cutoffYear ?? maxYear;
  const markerLeft = position(Math.min(markerYear + (cutoffYear === null ? 0 : 0.5), maxYear)) * 100;
  const atMarker = points.filter((p) => p.year <= markerYear).at(-1);
  const reported = last.total - last.counts["not reported"];

  // Step-after: a year's trials count from the start of that year until the next year with trials.
  const stepPath = (edge: (point: YearPoint) => [number, number]) => {
    const segments = points.map((point, i) => {
      const next = points[i + 1];
      return { x0: position(point.year) * VIEW_W, x1: next ? position(next.year) * VIEW_W : VIEW_W, bounds: edge(point) };
    });
    const top = segments.map(({ x0, x1, bounds }) => `L${x0},${height(bounds[1])}L${x1},${height(bounds[1])}`).join("");
    const bottom = [...segments]
      .reverse()
      .map(({ x0, x1, bounds }) => `L${x1},${height(bounds[0])}L${x0},${height(bounds[0])}`)
      .join("");
    const first = segments[0];
    return first ? `M${first.x0},${height(first.bounds[0])}${top}${bottom}Z` : "";
  };
  const totalLine = points
    .map((point, i) => {
      const x0 = position(point.year) * VIEW_W;
      const x1 = points[i + 1] ? position((points[i + 1] as YearPoint).year) * VIEW_W : VIEW_W;
      const prev = i === 0 ? 0 : (points[i - 1] as YearPoint).total;
      return `${i === 0 ? "M" : "L"}${x0},${height(prev)}L${x0},${height(point.total)}L${x1},${height(point.total)}`;
    })
    .join("");

  const firstYear = points[0]?.year ?? last.year;
  const summary = `${last.total} dated trials published ${firstYear} to ${last.year}.`;

  return (
    <section aria-labelledby="over-time-heading" className="rounded-xl border bg-card">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2 px-5 pt-6 sm:px-8">
        <div>
          <Eyebrow>Evidence over time</Eyebrow>
          <h3 id="over-time-heading" className="mt-3 font-display text-[2rem] leading-[1.05] tracking-[-0.015em]">
            What the retrieved trials said, by year
          </h3>
        </div>
        <p className="text-[14px] text-muted-foreground tabular-nums">
          {last.total} trials · {firstYear}–{last.year}
        </p>
      </div>
      <p className="mt-3 max-w-[62ch] px-5 text-[14px] leading-relaxed text-muted-foreground sm:px-8">
        A running count of the direction each trial reported, stacked by publication year. It describes what was
        retrieved for this claim. It is not a verdict.
      </p>

      <figure className="px-5 pb-6 sm:px-8">
        <div className="relative mt-12 mb-8 h-44 sm:h-52">
          {ticks(minYear, maxYear).map((year) => (
            <div
              key={year}
              className="absolute inset-y-0 w-px border-l border-dashed border-border"
              style={{ left: `${position(year) * 100}%` }}
            >
              <span
                className={cn(
                  "absolute -bottom-6 font-mono text-[12px] text-muted-foreground tabular-nums",
                  year === maxYear ? "right-0" : year === minYear ? "left-0" : "-translate-x-1/2",
                )}
              >
                {year}
              </span>
            </div>
          ))}
          <div className="absolute inset-x-0 top-0 h-px border-t border-dashed border-border" />
          <span className="absolute top-0 left-0 -translate-y-[calc(100%+4px)] font-mono text-[12px] text-muted-foreground tabular-nums">
            {last.total}
          </span>

          <svg
            viewBox={`0 0 ${VIEW_W} ${VIEW_H}`}
            preserveAspectRatio="none"
            role="img"
            aria-label={`Stacked step chart. ${summary} See the table that follows for the counts per year.`}
            className="absolute inset-0 size-full overflow-visible motion-safe:animate-in motion-safe:fade-in motion-safe:duration-500"
          >
            {DIRECTIONS.map((direction, index) => (
              <path
                key={direction}
                d={stepPath((point) => bandBounds(point, index))}
                className={cn(BAND[direction].fill, "stroke-card")}
                strokeWidth={1}
                vectorEffect="non-scaling-stroke"
              />
            ))}
            <path d={totalLine} className="fill-none stroke-foreground" strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
            {shifts.map((shift) => (
              <line
                key={shift.year}
                x1={position(shift.year) * VIEW_W}
                x2={position(shift.year) * VIEW_W}
                y1={0}
                y2={VIEW_H}
                className="stroke-foreground/50"
                strokeWidth={1}
                strokeDasharray="2 3"
                vectorEffect="non-scaling-stroke"
              />
            ))}
          </svg>

          <div className="absolute inset-x-0 bottom-0 h-px bg-foreground/25" />
          {cutoffYear !== null && (
            <div
              className="absolute inset-y-0 right-0 bg-[repeating-linear-gradient(135deg,transparent_0_5px,color-mix(in_oklab,var(--muted-foreground)_22%,transparent)_5px_6px)]"
              style={{ left: `${markerLeft}%` }}
            />
          )}

          <ol aria-hidden>
            {points.map((point) => (
              <li
                key={point.year}
                title={`${point.year}: ${point.added} new ${point.added === 1 ? "trial" : "trials"}, ${point.total} in total`}
                className="absolute size-2 -translate-x-1/2 translate-y-1/2 rounded-full bg-card ring-[1.5px] ring-foreground"
                style={{ left: `${position(point.year) * 100}%`, bottom: `${(point.total / last.total) * 100}%` }}
              />
            ))}
          </ol>

          <div
            className="absolute -top-3 bottom-0 w-px bg-primary transition-[left] duration-300 ease-out-quart"
            style={{ left: `${markerLeft}%` }}
          >
            <span
              className={cn(
                "absolute -top-3 rounded-full bg-primary px-2 py-0.5 text-[12px] font-medium tracking-[0.08em] whitespace-nowrap text-primary-foreground uppercase",
                markerLeft > 70 ? "right-0" : "left-0",
              )}
            >
              {cutoffYear === null ? "Today" : `As of ${cutoffYear}`}
            </span>
          </div>
        </div>

        <figcaption className="space-y-4">
          <ul className="flex flex-wrap gap-x-5 gap-y-2 text-[12px] font-medium tracking-[0.08em] text-muted-foreground uppercase">
            {DIRECTIONS.map((direction) => (
              <li key={direction} className="flex items-center gap-1.5">
                <span className={cn("h-2.5 w-4 rounded-[3px]", BAND[direction].swatch)} aria-hidden />
                {BAND[direction].label}
                <span className="font-mono text-foreground tabular-nums">{atMarker?.counts[direction] ?? 0}</span>
              </li>
            ))}
          </ul>
          <p className="text-[14px] text-muted-foreground">
            <span className="font-mono text-foreground tabular-nums">{reported}</span> of{" "}
            <span className="font-mono text-foreground tabular-nums">{last.total}</span> trials report a direction
            for this comparison in the graph.
          </p>
          {shifts.length > 0 && (
            <ul aria-label="Where the leading direction changed" className="space-y-1 font-mono text-[12px] text-foreground/80">
              {shifts.map((shift) => (
                <li key={shift.year}>{describeShift(shift)}</li>
              ))}
            </ul>
          )}
          {undated > 0 && (
            <p className="text-[12px] text-muted-foreground">
              {undated} undated {undated === 1 ? "trial is" : "trials are"} left out of the chart.
            </p>
          )}
        </figcaption>

        {/* Tables ignore width: 1px, so the clip lives on a wrapper. */}
        <div className="sr-only">
          <table>
            <caption>Running count of reported directions by publication year</caption>
            <thead>
              <tr>
                <th scope="col">Year</th>
                <th scope="col">New trials</th>
                {DIRECTIONS.map((direction) => (
                  <th key={direction} scope="col">
                    {BAND[direction].label}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {points.map((point) => (
                <tr key={point.year}>
                  <th scope="row">{point.year}</th>
                  <td>{point.added}</td>
                  {DIRECTIONS.map((direction) => (
                    <td key={direction}>{point.counts[direction]}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </figure>
    </section>
  );
}
