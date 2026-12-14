import { CountUp } from "./count-up";

type Proof = {
  label: string;
  value: number;
  decimals?: number;
  prefix?: string;
  suffix?: string;
  of?: string;
  detail: string;
};

// Every figure here is copied from results/*.json, README.md or docs/REPRODUCE.md.
const PROOFS: Proof[] = [
  {
    label: "Production parity",
    value: 284,
    of: "/284",
    detail: "Benchmark questions replayed on the live deployment. Retrieval and verdict match the scored run on all of them.",
  },
  {
    label: "Findings extracted",
    value: 4606,
    detail: "From 329 trials. Every kept quote is a verbatim span of its source; 13 that were not were dropped.",
  },
  {
    label: "Cost per check",
    value: 0.002,
    decimals: 3,
    prefix: "~$",
    detail: "Reader cost per question ($0.0021 measured). Retrieval adds no model call.",
  },
  {
    label: "HydraDB retrieval p50",
    value: 64,
    suffix: " ms",
    detail: "Graph walk with no cross-encoder at query time. p95 366 ms, mean of three runs.",
  },
  {
    label: "Fresh-clone replay",
    value: 11050,
    of: "/11,076",
    detail: "Records replay exactly, offline, from the public cache. The 26 that differ trace to one duplicated question.",
  },
];

export function ProofBand() {
  return (
    <section aria-labelledby="proof-heading" className="mx-auto max-w-[1240px] px-5 pt-24 sm:px-8 sm:pt-32">
      <div className="reveal flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <h2 id="proof-heading" className="display max-w-[16ch] text-[2.6rem] sm:text-[3.6rem]">
          Measured, <span className="tail">not claimed.</span>
        </h2>
        <p className="max-w-[40ch] text-[15px] leading-relaxed text-muted-foreground">
          Every figure comes from a committed results file, and the whole evaluation replays offline.
        </p>
      </div>
      <dl className="reveal mt-12 grid border-t border-dashed border-foreground/20 sm:grid-cols-2 lg:grid-cols-5">
        {PROOFS.map((proof, index) => (
          <div
            key={proof.label}
            className="flex flex-col border-b border-dashed border-foreground/20 py-7 sm:px-6 sm:first:pl-0 lg:border-b-0 lg:border-l lg:first:border-l-0 lg:py-9"
            style={{ transitionDelay: `${index * 60}ms` }}
          >
            <dt className="eyebrow order-1">{proof.label}</dt>
            <dd className="order-2 mt-4 font-display text-[3rem] leading-none tracking-[-0.02em] sm:text-[3.25rem] lg:text-[2.6rem] xl:text-[3rem]">
              <CountUp value={proof.value} decimals={proof.decimals} prefix={proof.prefix} suffix={proof.suffix} />
              {proof.of ? <span className="text-[0.5em] text-tint">{proof.of}</span> : null}
            </dd>
            <dd className="order-3 mt-4 text-[13.5px] leading-relaxed text-muted-foreground">{proof.detail}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
