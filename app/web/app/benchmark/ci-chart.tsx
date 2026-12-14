import { cn } from "@/lib/utils";
import { signed } from "@/lib/results";

export type CiRow = {
  key: string;
  label: string;
  sublabel?: string;
  delta: number;
  low: number;
  high: number;
  emphasis?: boolean;
};

const STEP = 0.05;

/**
 * A forest plot: each row is a difference against one baseline with its 95% CI. Ink and ultramarine only;
 * a row is emphasised for being preregistered, never coloured for its direction.
 */
export function CiChart({ rows, caption, axisLabel }: { rows: CiRow[]; caption: string; axisLabel: string }) {
  const lo = Math.floor(Math.min(0, ...rows.map((r) => r.low)) / STEP) * STEP;
  const hi = Math.ceil(Math.max(0, ...rows.map((r) => r.high)) / STEP) * STEP;
  const span = hi - lo || STEP;
  const x = (v: number) => ((v - lo) / span) * 100;
  const ticks: number[] = [];
  for (let t = lo; t <= hi + 1e-9; t += STEP) ticks.push(Math.round(t * 100) / 100);

  return (
    <figure>
      <figcaption className="sr-only">{caption}</figcaption>
      <div role="table" aria-label={caption} className="text-[13px]">
        <div role="rowgroup">
          {rows.map((row) => {
            const spansZero = row.low <= 0 && row.high >= 0;
            return (
              <div
                key={row.key}
                role="row"
                className={cn(
                  "grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1.5 border-b border-dashed py-3 sm:grid-cols-[11rem_minmax(0,1fr)_10.5rem]",
                  row.emphasis && "border-solid border-foreground/25",
                )}
              >
                <div role="rowheader" className="min-w-0">
                  <p className={cn("truncate", row.emphasis ? "font-medium text-foreground" : "text-foreground/80")}>{row.label}</p>
                  {row.sublabel && <p className="truncate font-mono text-[10.5px] text-muted-foreground">{row.sublabel}</p>}
                </div>
                <div role="cell" className="relative order-last col-span-2 h-6 sm:order-none sm:col-span-1" aria-hidden>
                  {ticks.map((t) => (
                    <span
                      key={t}
                      className={cn("absolute inset-y-0 w-px", t === 0 ? "bg-foreground/45" : "border-l border-dashed border-border")}
                      style={{ left: `${x(t)}%` }}
                    />
                  ))}
                  <span
                    className={cn("absolute top-1/2 h-[2px] -translate-y-1/2 rounded-full", row.emphasis ? "bg-primary" : "bg-foreground/55")}
                    style={{ left: `${x(row.low)}%`, width: `${x(row.high) - x(row.low)}%` }}
                  />
                  {[row.low, row.high].map((v) => (
                    <span
                      key={v}
                      className={cn("absolute top-1/2 h-2.5 w-px -translate-y-1/2", row.emphasis ? "bg-primary" : "bg-foreground/55")}
                      style={{ left: `${x(v)}%` }}
                    />
                  ))}
                  <span
                    className={cn(
                      "absolute top-1/2 -translate-x-1/2 -translate-y-1/2 rounded-full border-2",
                      row.emphasis ? "size-3.5 border-primary" : "size-2.5 border-foreground/70",
                      spansZero ? "bg-background" : row.emphasis ? "bg-primary" : "bg-foreground/70",
                    )}
                    style={{ left: `${x(row.delta)}%` }}
                  />
                </div>
                <p role="cell" className="text-right font-mono text-[11.5px] whitespace-nowrap text-muted-foreground tabular-nums">
                  <span className={cn(row.emphasis && "text-foreground")}>{signed(row.delta)}</span>{" "}
                  [{signed(row.low)}, {signed(row.high)}]
                </p>
              </div>
            );
          })}
        </div>
      </div>
      <div className="grid grid-cols-[minmax(0,1fr)] gap-x-4 pt-2 sm:grid-cols-[11rem_minmax(0,1fr)_10.5rem]" aria-hidden>
        <span className="hidden sm:block" />
        <div className="relative h-5">
          {ticks.map((t) => (
            <span
              key={t}
              className="absolute -translate-x-1/2 font-mono text-[10.5px] text-muted-foreground tabular-nums"
              style={{ left: `${x(t)}%` }}
            >
              {t === 0 ? "0" : signed(t, 2)}
            </span>
          ))}
        </div>
      </div>
      <p className="mt-2 font-mono text-[10.5px] tracking-[0.08em] text-muted-foreground uppercase sm:pl-[calc(11rem+1rem)]">
        {axisLabel} · open dot: CI includes zero
      </p>
    </figure>
  );
}
