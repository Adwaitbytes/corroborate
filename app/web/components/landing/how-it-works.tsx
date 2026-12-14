import { ArrowRight } from "lucide-react";
import Link from "next/link";

import { arrowNudge, linkButton } from "./link-button";

const STEPS = [
  {
    n: "01",
    title: "Parse the claim",
    body: "The question becomes an intervention, a comparator and an outcome.",
  },
  {
    n: "02",
    title: "Walk the graph",
    body: "HydraDB holds a SelfGraph of 4,606 findings. The walk goes intervention to outcome to finding to study, and every study carries its publication date.",
  },
  {
    n: "03",
    title: "Quote, verbatim",
    body: "Each study contributes the sentence that best matches the claim, copied exactly as published.",
  },
  {
    n: "04",
    title: "Verdict, or abstain",
    body: "Higher, lower, no difference or uncertain, with the studies it rests on. If nothing in the graph answers the claim, it says insufficient data.",
  },
] as const;

// A real answer from the live API for MedEvidence question 0 (retroperitoneal drainage).
const PATH = [
  { kind: "Intervention", label: "retroperitoneal drainage" },
  { kind: "Comparator", label: "no drainage" },
  { kind: "Outcome", label: "lymphocyst and lymphocyst-related morbidity" },
  { kind: "Study", label: "9190979 (1997)" },
  { kind: "Finding", label: "higher (significant)" },
] as const;

const CITED = [
  { id: "9190979", date: "1997-06-01" },
  { id: "12214830", date: "2002-09-07" },
  { id: "17466514", date: "2007-05-01" },
] as const;

const ANNOTATIONS = {
  left: ["Parsed claim", "Dated studies", "Cited vs retrieved"],
  right: ["Verbatim quote", "Graph path", "Abstains when empty"],
} as const;

export function HowItWorks() {
  return (
    <section aria-labelledby="how-heading" className="container-x section-y">
      <div className="reveal mx-auto max-w-3xl text-center">
        <p className="eyebrow">How it works</p>
        <h2 id="how-heading" className="display mt-5 text-d2">How a claim becomes a verdict</h2>
      </div>

      <div className="mt-16 grid items-center gap-8 xl:grid-cols-[1fr_minmax(0,640px)_1fr]">
        <Annotations items={ANNOTATIONS.left} side="left" />
        <EvidenceCard />
        <Annotations items={ANNOTATIONS.right} side="right" />
      </div>

      <ol className="reveal mt-20 grid border-t border-foreground/12 sm:grid-cols-2 lg:grid-cols-4">
        {STEPS.map((step) => (
          <li
            key={step.n}
            className="border-b border-foreground/12 py-7 sm:px-6 sm:odd:pl-0 lg:border-b-0 lg:border-l lg:first:border-l-0 lg:first:pl-0"
          >
            <span className="text-[12px] font-medium text-primary">{step.n}</span>
            <h3 className="mt-3 text-lg font-medium tracking-[-0.01em]">{step.title}</h3>
            <p className="mt-1.5 text-base text-muted-foreground">{step.body}</p>
          </li>
        ))}
      </ol>
      <div className="reveal mt-10 flex justify-center">
        <Link href="/check" className={linkButton({ tone: "primary" })}>
          Try it on this question
          <ArrowRight className={arrowNudge} aria-hidden />
        </Link>
      </div>
    </section>
  );
}

function Annotations({ items, side }: { items: readonly string[]; side: "left" | "right" }) {
  return (
    <ul className="reveal hidden flex-col justify-around gap-16 self-stretch py-16 xl:flex" aria-hidden>
      {items.map((item, index) => (
        <li
          key={item}
          className={`flex items-center ${side === "left" ? "flex-row" : "flex-row-reverse"} ${index === 1 ? "" : side === "left" ? "pl-10" : "pr-10"}`}
        >
          <span className="inline-flex shrink-0 items-center gap-2 rounded-full border border-primary/25 bg-card px-3 py-1.5 text-[12px] font-medium text-primary shadow-[0_6px_18px_-12px_rgba(11,26,122,0.5)]">
            <span className="size-1.5 rounded-full bg-primary" />
            {item}
          </span>
          <span className="relative h-px flex-1 bg-primary/30">
            <span className={`absolute top-1/2 size-1.5 -translate-y-1/2 rounded-full bg-primary ${side === "left" ? "right-0" : "left-0"}`} />
          </span>
        </li>
      ))}
    </ul>
  );
}

function EvidenceCard() {
  return (
    <figure className="reveal relative mx-auto w-full max-w-[640px]">
      <div className="halftone pointer-events-none absolute -inset-4 -z-10 opacity-40 [mask-image:radial-gradient(closest-side,black,transparent)] sm:-inset-10" />
      <div className="overflow-hidden rounded-[10px] border border-[#1e2654] bg-[#0e1440] text-[#efe4cc] shadow-[0_1px_0_rgba(255,255,255,0.04)_inset,0_30px_60px_-30px_rgba(11,26,122,0.55),0_12px_24px_-16px_rgba(14,20,64,0.5)]">
        <div className="flex items-center justify-between border-b border-[#efe4cc]/10 px-5 py-3 text-[12px] font-medium text-[#efe4cc]/55">
          <span>corroborate / check</span>
          <span className="inline-flex items-center gap-1.5">
            <span className="size-1.5 rounded-full bg-[#8fa2ff]" aria-hidden />
            Live API response
          </span>
        </div>

        <div className="px-5 pt-5 sm:px-7 sm:pt-6">
          <p className="text-[12px] font-medium text-[#efe4cc]/50">Claim</p>
          <p className="mt-2 font-display text-[1.45rem] leading-[1.2] tracking-[-0.01em] sm:text-[1.7rem]">
            Is the short-term rate of overall lymphocyst formation higher, lower, or the same when comparing
            retroperitoneal drainage to no drainage?
          </p>
        </div>

        <div className="mt-6 grid gap-0 border-t border-[#efe4cc]/10 sm:grid-cols-[1.05fr_1fr]">
          <div className="px-5 py-5 sm:border-r sm:border-[#efe4cc]/10 sm:px-7">
            <p className="text-[12px] font-medium text-[#efe4cc]/50">Graph path</p>
            <ol className="relative mt-4 space-y-2.5">
              <svg
                className="absolute top-3 bottom-3 left-[5px] h-[calc(100%-1.5rem)] w-px overflow-visible"
                aria-hidden
                preserveAspectRatio="none"
                viewBox="0 0 1 1"
              >
                <line
                  x1="0.5"
                  y1="0"
                  x2="0.5"
                  y2="1"
                  pathLength={1}
                  className="draw-line"
                  stroke="#8fa2ff"
                  strokeOpacity="0.55"
                  strokeWidth="1"
                  vectorEffect="non-scaling-stroke"
                />
              </svg>
              {PATH.map((node) => (
                <li key={node.kind} className="relative flex items-start gap-3">
                  <span className="mt-[9px] size-[11px] shrink-0 rounded-full border border-[#8fa2ff] bg-[#0e1440]" />
                  <span className="min-w-0 rounded-[6px] border border-[#efe4cc]/12 bg-[#efe4cc]/[0.04] px-2.5 py-1.5">
                    <span className="block text-[12px] font-medium text-[#8fa2ff]">
                      {node.kind}
                    </span>
                    <span className="block text-[13px] leading-snug text-[#efe4cc]/90">{node.label}</span>
                  </span>
                </li>
              ))}
            </ol>
          </div>

          <div className="flex flex-col border-t border-[#efe4cc]/10 px-5 py-5 sm:border-t-0 sm:px-7">
            <p className="text-[12px] font-medium text-[#efe4cc]/50">Verbatim quote</p>
            <blockquote className="mt-4 border-l border-[#8fa2ff] pl-4 text-[14px] leading-relaxed text-[#efe4cc]/90">
              &ldquo;One hundred thirty-seven consecutive patients undergoing systematic lymphadenectomy for gynecologic
              malignancies were randomized to receive (Group A, 68) or not (Group B, 69) retroperitoneal
              drainage.&rdquo;
            </blockquote>
            <p className="mt-3 text-[12px] font-medium text-[#efe4cc]/50">
              Study 9190979 · Published 1997-06-01
            </p>

            <p className="mt-6 text-[12px] font-medium text-[#efe4cc]/50">Cited studies</p>
            <ul className="mt-3 space-y-1.5 font-mono text-[12px] text-[#efe4cc]/80">
              {CITED.map((study) => (
                <li key={study.id} className="flex justify-between gap-3 border-b border-[#efe4cc]/12 pb-1.5">
                  <span>{study.id}</span>
                  <span className="text-[#efe4cc]/55">{study.date}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#efe4cc]/10 bg-[#0b1033] px-5 py-4 sm:px-7">
          <div className="flex items-center gap-3">
            <span className="text-[12px] font-medium text-[#efe4cc]/50">Verdict</span>
            <span className="rounded-full border border-[#8fa2ff]/50 bg-[#8fa2ff]/12 px-3 py-1 text-[12px] font-medium text-[#c3ccff]">
              Uncertain effect
            </span>
          </div>
          <span className="text-[12px] font-medium text-[#efe4cc]/55">3 cited of 16 retrieved</span>
        </div>
      </div>
      <figcaption className="mt-4 max-w-[60ch] text-sm text-muted-foreground">
        A real response for MedEvidence question 0. The three trials conflict, so the verdict is uncertain effect rather
        than a guess. Quote and dates as returned by the live API.
      </figcaption>
    </figure>
  );
}
