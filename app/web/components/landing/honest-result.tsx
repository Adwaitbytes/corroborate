import { ArrowUpRight } from "lucide-react";
import Image from "next/image";

import ruins from "@/public/ruins.webp";

import { LINKS } from "./links";

type Interval = {
  label: string;
  note: string;
  delta: number;
  low: number;
  high: number;
  primary?: boolean;
};

// results/analysis.json, run 1, accuracy difference in percentage points with 95% bootstrap CI (10,000 resamples).
const INTERVALS: Interval[] = [
  {
    label: "HydraDB + SelfGraph vs tuned hybrid + reranker",
    note: "Preregistered primary test, run 1 (0.567 vs 0.599) · p = 0.16",
    delta: -3.2,
    low: -7.6,
    high: 1.2,
    primary: true,
  },
  {
    label: "Perfect retrieval (oracle) vs hybrid + reranker",
    note: "Headroom left for any retriever",
    delta: 0.7,
    low: -4.7,
    high: 5.9,
  },
  {
    label: "Hybrid + reranker vs no retrieval (closed book)",
    note: "Retrieval itself clearly matters",
    delta: 21.1,
    low: 13.3,
    high: 28.8,
  },
];

const MIN = -10;
const MAX = 30;
const TICKS = [-10, 0, 10, 20, 30];
const pos = (value: number) => `${((value - MIN) / (MAX - MIN)) * 100}%`;
const signed = (value: number) => `${value > 0 ? "+" : value < 0 ? "−" : ""}${Math.abs(value).toFixed(1)}`;

const LINK_ITEMS = [
  { label: "README", href: LINKS.readme },
  { label: "Analysis", href: LINKS.analysis },
  { label: "Preregistration", href: LINKS.preregistration },
] as const;

export function HonestResult() {
  return (
    <section aria-labelledby="honest-heading" className="relative isolate mt-28 overflow-hidden bg-[#0b1a7a] text-[#f2e8d5] sm:mt-40">
      <Image src={ruins} alt="" fill sizes="100vw" placeholder="blur" className="-z-20 object-cover object-[70%_center]" />
      <div className="absolute inset-0 -z-10 bg-gradient-to-r from-[#0b1a7a] via-[#0b1a7a]/88 to-[#0b1a7a]/45" />
      <div className="container-x section-y">
        <div className="reveal">
          <p className="eyebrow text-[#f2e8d5]/75">The honest result</p>
          <h2 id="honest-heading" className="display mt-5 max-w-[22ch] text-d2">
            The graph did not win. <span className="text-[#c9c2e0]">We say so up front.</span>
          </h2>
        </div>
        <div className="mt-14 grid gap-14 lg:grid-cols-[1fr_1.1fr] lg:gap-20">
        <div className="reveal">
          <p className="max-w-[52ch] text-lg text-[#f2e8d5]/85">
            The analysis plan was frozen before any system ran. On all 284 questions, HydraDB with SelfGraph averaged 0.567
            over three runs and a tuned hybrid retriever with a reranker averaged 0.609. The gap is not significant in the
            preregistered test; across all three runs the graph is slightly worse (−0.042, 95% CI −0.077 to −0.009).
          </p>
          <p className="mt-4 max-w-[52ch] text-lg text-[#f2e8d5]/85">
            Retrieval is saturated on this benchmark: handing the reader the exact gold studies adds only 0.6 points over
            the best baseline. The bottleneck is reading the evidence, not finding it.
          </p>
          <ul className="mt-8 flex flex-wrap gap-2">
            {LINK_ITEMS.map((item) => (
              <li key={item.label}>
                <a
                  href={item.href}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-full border border-[#f2e8d5]/30 px-3.5 py-1.5 text-[12px] font-medium transition-colors duration-150 hover:border-[#f2e8d5] hover:bg-[#f2e8d5]/8 focus-visible:ring-2 focus-visible:ring-[#f2e8d5] focus-visible:outline-none"
                >
                  {item.label}
                  <ArrowUpRight className="size-3" aria-hidden />
                  <span className="sr-only">(opens in a new tab)</span>
                </a>
              </li>
            ))}
          </ul>
        </div>

        <figure className="reveal self-center rounded-[10px] border border-border bg-card p-5 text-card-foreground shadow-[0_40px_80px_-40px_rgba(0,0,0,0.6)] sm:p-8">
          <div className="flex items-baseline justify-between gap-4">
            <p className="text-sm font-medium">Accuracy, 284 questions, mean of 3 runs</p>
            <p className="font-mono text-[12px] text-muted-foreground">Δ in points · 95% CI</p>
          </div>
          <div className="mt-6 grid grid-cols-2 gap-4 border-b border-foreground/12 pb-6">
            <div>
              <p className="font-display text-[3rem] leading-none tracking-[-0.02em] text-primary">0.567</p>
              <p className="mt-2 text-[13px] text-muted-foreground">HydraDB + SelfGraph</p>
            </div>
            <div>
              <p className="font-display text-[3rem] leading-none tracking-[-0.02em]">0.609</p>
              <p className="mt-2 text-[13px] text-muted-foreground">Tuned hybrid + reranker</p>
            </div>
          </div>

          <ul className="mt-6 space-y-6">
            {INTERVALS.map((row) => (
              <li key={row.label}>
                <div className="flex items-baseline justify-between gap-3">
                  <p className={row.primary ? "text-[14px] font-medium" : "text-[14px]"}>{row.label}</p>
                  <p className="shrink-0 font-mono text-[12px] tabular-nums">
                    {signed(row.delta)}{" "}
                    <span className="text-muted-foreground">
                      [{signed(row.low)}, {signed(row.high)}]
                    </span>
                  </p>
                </div>
                <p className="mt-0.5 text-[13px] text-muted-foreground">{row.note}</p>
                <div className="relative mt-3 h-5" aria-hidden>
                  <div className="absolute inset-x-0 top-1/2 h-px bg-foreground/10" />
                  <div className="absolute top-0 bottom-0 w-px bg-foreground/45" style={{ left: pos(0) }} />
                  <div
                    className={`absolute top-1/2 h-[3px] -translate-y-1/2 rounded-full ${row.primary ? "bg-primary" : "bg-tint"}`}
                    style={{ left: pos(row.low), width: `calc(${pos(row.high)} - ${pos(row.low)})` }}
                  />
                  <div
                    className={`absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rotate-45 ${row.primary ? "bg-primary" : "bg-foreground"}`}
                    style={{ left: pos(row.delta) }}
                  />
                </div>
              </li>
            ))}
          </ul>
          <div className="relative mt-3 h-4 font-mono text-[12px] text-muted-foreground" aria-hidden>
            {TICKS.map((tick) => (
              <span key={tick} className="absolute -translate-x-1/2 tabular-nums" style={{ left: pos(tick) }}>
                {signed(tick).replace(".0", "")}
              </span>
            ))}
          </div>
          <figcaption className="mt-6 text-[13px] leading-relaxed text-muted-foreground">
            Differences and intervals are run 1, the preregistered protocol: cluster bootstrap over Cochrane reviews with
            10,000 resamples; p from McNemar&apos;s test. An interval that crosses zero shows no clear difference.
          </figcaption>
        </figure>
        </div>
      </div>
    </section>
  );
}
