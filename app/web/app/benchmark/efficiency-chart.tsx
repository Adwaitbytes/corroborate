import { armMeta, type Efficiency, type EfficiencyRow } from "@/lib/results";

const W = 720;
const H = 400;
const PAD = { left: 56, right: 20, top: 20, bottom: 52 };
const Y_STEP = 0.02;

type Plotted = EfficiencyRow & { retrieval_ms_p50: number };

// Hand-placed so the three sub-millisecond arms, which sit almost on top of each other, stay legible.
const LABEL: Record<string, { dx: number; dy: number; anchor: "start" | "end" }> = {
  hybrid_rerank: { dx: -10, dy: -10, anchor: "end" },
  bm25: { dx: 9, dy: -9, anchor: "start" },
  hybrid: { dx: -10, dy: 4, anchor: "end" },
  dense: { dx: 9, dy: 16, anchor: "start" },
};
const DEFAULT_LABEL = { dx: 10, dy: 4, anchor: "start" } as const;

function isPlotted(row: EfficiencyRow): row is Plotted {
  return row.role === "retrieval" && row.retrieval_ms_p50 !== null && row.retrieval_ms_p50 > 0;
}

function decadeLabel(ms: number): string {
  return ms >= 1 ? ms.toLocaleString("en-GB") : String(ms);
}

/**
 * Answer accuracy against retrieval p50 latency (log scale) for the six retrieval arms, with the
 * accuracy-latency frontier drawn as a staircase. Post-hoc and descriptive: it ranks means only.
 */
export function EfficiencyChart({ efficiency, caption }: { efficiency: Efficiency; caption: string }) {
  const points = efficiency.arms.filter(isPlotted);
  const ceiling = efficiency.arms.find((r) => r.role === "ceiling");
  if (points.length === 0) return null;

  const logs = points.map((p) => Math.log10(p.retrieval_ms_p50));
  const loDec = Math.floor(Math.min(...logs));
  const hiDec = Math.ceil(Math.max(...logs));
  const accs = points.flatMap((p) => [p.accuracy_mean - p.accuracy_sd, p.accuracy_mean + p.accuracy_sd]);
  if (ceiling) accs.push(ceiling.accuracy_mean);
  const yLo = Math.floor(Math.min(...accs) / Y_STEP) * Y_STEP;
  const yHi = Math.ceil(Math.max(...accs) / Y_STEP) * Y_STEP;
  const plotW = W - PAD.left - PAD.right;
  const plotH = H - PAD.top - PAD.bottom;
  const x = (ms: number) => PAD.left + ((Math.log10(ms) - loDec) / (hiDec - loDec || 1)) * plotW;
  const y = (acc: number) => PAD.top + ((yHi - acc) / (yHi - yLo || Y_STEP)) * plotH;

  const yTicks: number[] = [];
  for (let t = yLo; t <= yHi + 1e-9; t += Y_STEP) yTicks.push(Math.round(t * 100) / 100);
  const decades: number[] = [];
  for (let d = loDec; d <= hiDec; d++) decades.push(10 ** d);

  const frontier = points.filter((p) => p.on_frontier).sort((a, b) => a.retrieval_ms_p50 - b.retrieval_ms_p50);
  const stairs = frontier
    .map((p, i) =>
      i === 0
        ? `M${x(p.retrieval_ms_p50)},${y(p.accuracy_mean)}`
        : `H${x(p.retrieval_ms_p50)}V${y(p.accuracy_mean)}`,
    )
    .join("");

  const description = points
    .map(
      (p) =>
        `${armMeta(p.arm).name}: accuracy ${p.accuracy_mean.toFixed(3)} ± ${p.accuracy_sd.toFixed(3)}, retrieval p50 ${p.retrieval_ms_p50.toFixed(1)} ms, ${p.on_frontier ? "on" : "not on"} the frontier`,
    )
    .join("; ");

  return (
    <figure>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="h-auto w-full overflow-visible"
        role="img"
        aria-labelledby="efficiency-title efficiency-desc"
      >
        <title id="efficiency-title">{caption}</title>
        <desc id="efficiency-desc">{description}.</desc>

        {yTicks.map((t) => (
          <g key={t}>
            <line x1={PAD.left} x2={W - PAD.right} y1={y(t)} y2={y(t)} className="stroke-border" strokeWidth={1} />
            <text x={PAD.left - 10} y={y(t) + 4} textAnchor="end" className="fill-muted-foreground font-mono text-[11px] tabular-nums">
              {t.toFixed(2)}
            </text>
          </g>
        ))}
        {decades.map((ms) => (
          <g key={ms}>
            <line x1={x(ms)} x2={x(ms)} y1={PAD.top} y2={H - PAD.bottom} className="stroke-border" strokeDasharray="2 4" strokeWidth={1} />
            <text x={x(ms)} y={H - PAD.bottom + 18} textAnchor="middle" className="fill-muted-foreground font-mono text-[11px] tabular-nums">
              {decadeLabel(ms)}
            </text>
          </g>
        ))}

        {ceiling && (
          <g>
            <line
              x1={PAD.left}
              x2={W - PAD.right}
              y1={y(ceiling.accuracy_mean)}
              y2={y(ceiling.accuracy_mean)}
              className="stroke-foreground/40"
              strokeDasharray="1 4"
              strokeLinecap="round"
              strokeWidth={1.5}
            />
            <text x={PAD.left + 8} y={y(ceiling.accuracy_mean) - 7} className="fill-muted-foreground text-[11px]">
              Oracle ceiling {ceiling.accuracy_mean.toFixed(3)} (gold studies, no retrieval)
            </text>
          </g>
        )}

        {stairs && <path d={stairs} fill="none" className="stroke-primary/70" strokeWidth={1.5} strokeDasharray="5 4" />}

        {points.map((p) => {
          const px = x(p.retrieval_ms_p50);
          const py = y(p.accuracy_mean);
          const label = LABEL[p.arm] ?? DEFAULT_LABEL;
          return (
            <g key={p.arm}>
              <line
                x1={px}
                x2={px}
                y1={y(p.accuracy_mean + p.accuracy_sd)}
                y2={y(p.accuracy_mean - p.accuracy_sd)}
                className="stroke-primary/45"
                strokeWidth={1.5}
              />
              <circle
                cx={px}
                cy={py}
                r={p.on_frontier ? 5.5 : 5}
                className={p.on_frontier ? "fill-primary stroke-primary" : "fill-background stroke-primary"}
                strokeWidth={2}
              />
              <text
                x={px + label.dx}
                y={py + label.dy}
                textAnchor={label.anchor}
                className={p.arm === "hydragraph" ? "fill-foreground text-[12px] font-medium" : "fill-foreground/75 text-[12px]"}
              >
                {armMeta(p.arm).name}
              </text>
            </g>
          );
        })}

        <text x={PAD.left + plotW / 2} y={H - 10} textAnchor="middle" className="fill-muted-foreground text-[12px]">
          Retrieval p50, ms (log scale)
        </text>
        <text
          transform={`translate(14 ${PAD.top + plotH / 2}) rotate(-90)`}
          textAnchor="middle"
          className="fill-muted-foreground text-[12px]"
        >
          Answer accuracy
        </text>
      </svg>
      <figcaption className="text-[12px] font-medium tracking-[0.08em] mt-3 text-muted-foreground uppercase">
        Mean of 3 runs · bars ±1 sd · filled: on the accuracy-latency frontier
      </figcaption>
    </figure>
  );
}
