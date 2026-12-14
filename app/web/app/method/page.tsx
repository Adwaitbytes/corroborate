import type { Metadata } from "next";

import { pageMetadata } from "@/app/page-metadata";
import Link from "next/link";

import { HalftoneHero } from "@/components/ui/halftone-hero";
import { Eyebrow, InkPanel, SectionHeading } from "@/components/ui/panel";
import { cn } from "@/lib/utils";

export const metadata: Metadata = pageMetadata({ title: "Method", description: "How Corroborate turns trial reports into an evidence graph in HydraDB and reads a verdict from the findings it retrieves, with the preregistered protocol it was tested under.", path: "/method" });

const STEPS = [
  {
    title: "Extract findings once",
    body: "A small model reads every study and records each comparison it reports as a finding: intervention, comparator, outcome, direction, significance and sample size. The extraction is cached and frozen.",
  },
  {
    title: "Store them as a graph",
    body: "Findings load into HydraDB as nodes and edges: Intervention → Comparator → Outcome ← Study. Each study keeps its title, publication date and full text.",
  },
  {
    title: "Walk the graph for your claim",
    body: "Your claim is matched to an intervention, comparator and outcome. The retriever follows those edges to every study that reports on the comparison, then aggregates their findings.",
  },
  {
    title: "Read and decide",
    body: "One reader model, the same prompt as every benchmark arm, picks one of five labels and cites the studies it used. Quotes on the page are verbatim sentences from those studies.",
  },
  {
    title: "Abstain when the evidence is missing",
    body: "If no study reports on the comparison, or none is dated on or before your as-of date, Corroborate returns insufficient data instead of a guess.",
  },
] as const;

const LABELS = ["Higher", "Lower", "No difference", "Uncertain effect", "Insufficient data"] as const;

export default function MethodPage() {
  return (
    <>
      <HalftoneHero image="caryatids" eyebrow="Method" title="Every verdict stands on a sentence.">
        Corroborate answers comparative questions about clinical evidence: is an outcome higher, lower or the same with one
        intervention versus another. It is built for medical, legal and regulatory reviewers who must trace every claim back
        to a source.
      </HalftoneHero>

      <div className="container-x section-y space-y-24">
        <section aria-labelledby="schema-heading">
          <SectionHeading id="schema-heading" eyebrow="The evidence graph" title="One finding, five nodes" />
          <SchemaDiagram />
        </section>

        <section aria-labelledby="steps-heading">
          <SectionHeading id="steps-heading" eyebrow="Pipeline" title="From claim to verdict in five steps" />
          <ol className="mt-10 border-t">
            {STEPS.map((step, index) => (
              <li key={step.title} className="grid gap-x-10 gap-y-2 border-b py-8 sm:grid-cols-[6rem_minmax(0,18rem)_minmax(0,1fr)]">
                <span className="font-display text-[3rem] leading-none text-tint tabular-nums" aria-hidden>
                  {String(index + 1).padStart(2, "0")}
                </span>
                <h3 className="font-display text-[1.6rem] leading-[1.1] text-balance">{step.title}</h3>
                <p className="max-w-[62ch] text-[15px] leading-relaxed text-foreground/80">{step.body}</p>
              </li>
            ))}
          </ol>
        </section>

        <InkPanel aria-labelledby="labels-heading" className="p-6 sm:p-10">
          <Eyebrow tone="ink">The reader chooses one of</Eyebrow>
          <h2 id="labels-heading" className="sr-only">
            Answer labels
          </h2>
          <ul className="mt-6 flex flex-wrap gap-x-6 gap-y-3">
            {LABELS.map((label, i) => (
              <li
                key={label}
                className={cn(
                  "font-display text-[2rem] leading-none sm:text-[2.75rem]",
                  i === LABELS.length - 1 ? "text-parchment/55 italic" : "text-parchment",
                )}
              >
                {label}
                {i < LABELS.length - 1 && <span className="text-parchment/30">,</span>}
              </li>
            ))}
          </ul>
          <p className="mt-8 max-w-[62ch] text-[15px] leading-relaxed text-parchment/75">
            A direction is not a judgement, so the site never colours higher or lower as good or bad. Insufficient data is an
            abstention, shown apart from the four answers.
          </p>
        </InkPanel>

        <section aria-labelledby="limits-heading" className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
          <SectionHeading id="limits-heading" eyebrow="Limits" title="What a verdict cannot tell you" className="self-start" />
          <div>
            <ul className="space-y-4 text-[15px] leading-relaxed text-foreground/85">
              {[
                "The corpus is the 329 studies behind the MedEvidence benchmark, not the full literature.",
                "Study records are mostly abstracts. A verdict can be no better than what the abstract reports.",
                "Verdicts support a reviewer's judgement. They are not medical advice.",
              ].map((item) => (
                <li key={item} className="flex gap-4 border-b pb-4">
                  <span className="mt-2.5 h-px w-4 shrink-0 bg-foreground/50" aria-hidden />
                  {item}
                </li>
              ))}
            </ul>
            <p className="mt-6 text-[15px] text-foreground/80">
              Measured accuracy is on the{" "}
              <Link href="/benchmark" className="font-medium text-primary underline-offset-4 hover:underline">
                benchmark page
              </Link>
              . The{" "}
              <Link href="/parity" className="font-medium text-primary underline-offset-4 hover:underline">
                parity check
              </Link>{" "}
              shows this deployment reproduces those results.
            </p>
          </div>
        </section>
      </div>
    </>
  );
}

/** Intervention → Comparator → Outcome ← Finding ← Study, as chips on hairlines around a centre card. */
function SchemaDiagram() {
  const left = [
    ["Intervention", "Chromoscopy"],
    ["Comparator", "Conventional endoscopy"],
  ] as const;
  const right = [
    ["Finding", "Direction · n"],
    ["Study", "Title · date"],
  ] as const;
  return (
    <figure className="relative mt-10 overflow-hidden rounded-xl border bg-card px-4 py-10 sm:px-10 sm:py-14">
      <div className="halftone pointer-events-none absolute inset-0 opacity-[0.07]" aria-hidden />
      <div className="relative grid items-center gap-6 md:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] md:gap-0">
        <ul className="space-y-4 md:space-y-10">
          {left.map(([kind, label]) => (
            <SchemaChip key={kind} kind={kind} label={label} side="left" />
          ))}
        </ul>
        <div className="relative mx-auto w-full max-w-[17rem] rounded-xl bg-primary p-1.5 text-primary-foreground shadow-[0_24px_48px_-24px_color-mix(in_oklab,var(--primary)_70%,transparent)] md:mx-8 md:w-[17rem]">
          <div className="rounded-lg bg-card px-4 py-3 text-foreground">
            <p className="text-[12px] font-medium tracking-[0.08em] text-muted-foreground uppercase">Outcome</p>
            <p className="mt-1 text-[15px] font-medium">Total polyp detection</p>
          </div>
          <div className="px-4 pt-4 pb-3">
            <p className="text-[12px] font-medium tracking-[0.08em] text-primary-foreground/70 uppercase">Edges walked</p>
            <ul className="mt-2 space-y-1 border-l border-primary-foreground/30 pl-3 font-mono text-[12px]">
              <li>intervention → comparator</li>
              <li>comparator → outcome</li>
              <li>outcome ← finding ← study</li>
            </ul>
          </div>
        </div>
        <ul className="space-y-4 md:space-y-10">
          {right.map(([kind, label]) => (
            <SchemaChip key={kind} kind={kind} label={label} side="right" />
          ))}
        </ul>
      </div>
      <figcaption className="text-[12px] font-medium tracking-[0.08em] relative mt-10 text-center text-muted-foreground uppercase">
        Example comparison from the benchmark · one finding per study per comparison
      </figcaption>
    </figure>
  );
}

function SchemaChip({ kind, label, side }: { kind: string; label: string; side: "left" | "right" }) {
  return (
    <li className={cn("relative flex items-center gap-3", side === "left" ? "md:justify-end" : "md:flex-row-reverse md:justify-end")}>
      <span className="inline-flex min-w-0 items-center gap-2 rounded-full bg-ink py-1.5 pr-3.5 pl-1.5 text-[13px] text-parchment dark:bg-secondary dark:text-foreground">
        <span className="text-[12px] font-medium tracking-[0.08em] rounded-full bg-parchment/15 px-2 py-0.5 uppercase">{kind}</span>
        <span className="truncate">{label}</span>
      </span>
      <span className="hidden h-px w-10 shrink-0 bg-foreground/35 md:block lg:w-16" aria-hidden />
      <span className="hidden size-1.5 shrink-0 rounded-full bg-primary md:block" aria-hidden />
    </li>
  );
}
