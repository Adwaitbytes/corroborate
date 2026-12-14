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
    detail: "Model cost per question ($0.0021 measured), almost all of it the reader's input tokens.",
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
    <section aria-labelledby="proof-heading" className="container-x section-y">
      <div className="reveal flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="eyebrow">329 studies · 284 questions</p>
          <h2 id="proof-heading" className="display mt-5 max-w-[18ch] text-d2">
            Five numbers from committed results
          </h2>
        </div>
        <p className="max-w-[40ch] text-base text-muted-foreground">
          Every figure comes from a results file in the repository, and the whole evaluation replays offline.
        </p>
      </div>
      <dl className="reveal mt-14 grid grid-cols-2 border-t border-foreground/12 lg:grid-cols-5">
        {PROOFS.map((proof, index) => (
          <div
            key={proof.label}
            className="flex flex-col border-b border-foreground/12 py-7 pr-4 max-lg:odd:border-r max-lg:odd:pr-5 max-lg:even:pl-5 lg:border-b-0 lg:border-l lg:px-6 lg:first:border-l-0 lg:first:pl-0 lg:py-9"
            style={{ transitionDelay: `${index * 60}ms` }}
          >
            <dt className="order-1 text-sm font-medium">{proof.label}</dt>
            <dd className="order-2 mt-4 font-display text-[2.4rem] leading-none tracking-[-0.02em] sm:text-[3.25rem] lg:text-[2.6rem] xl:text-[3rem]">
              <CountUp value={proof.value} decimals={proof.decimals} prefix={proof.prefix} suffix={proof.suffix} />
              {proof.of ? <span className="text-[0.5em] text-muted-foreground">{proof.of}</span> : null}
            </dd>
            <dd className="order-3 mt-4 text-sm text-muted-foreground">{proof.detail}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
