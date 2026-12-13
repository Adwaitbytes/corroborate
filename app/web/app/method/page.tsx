import type { Metadata } from "next";
import Link from "next/link";

import { PageIntro } from "@/components/page-intro";

export const metadata: Metadata = { title: "Method" };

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

export default function MethodPage() {
  return (
    <div className="mx-auto max-w-3xl px-5 pt-14 pb-24 sm:px-8 sm:pt-20">
      <PageIntro title="How it works">
        Corroborate answers comparative questions about clinical evidence: is an outcome higher, lower or the same with
        one intervention versus another. It is built for medical, legal and regulatory reviewers who must trace every
        claim back to a source.
      </PageIntro>

      <ol className="mt-12 space-y-8">
        {STEPS.map((step, index) => (
          <li key={step.title} className="grid grid-cols-[2rem_1fr] gap-x-4">
            <span className="text-sm font-semibold text-muted-foreground tabular-nums" aria-hidden>
              {index + 1}
            </span>
            <div>
              <h2 className="text-[17px] font-semibold tracking-[-0.01em]">{step.title}</h2>
              <p className="mt-1.5 max-w-[62ch] text-[15px] leading-relaxed text-foreground/80">{step.body}</p>
            </div>
          </li>
        ))}
      </ol>

      <section aria-labelledby="limits-heading" className="mt-14 border-t pt-8">
        <h2 id="limits-heading" className="text-[17px] font-semibold tracking-[-0.01em]">
          Limits
        </h2>
        <ul className="mt-3 max-w-[62ch] list-disc space-y-2 pl-5 text-[15px] leading-relaxed text-foreground/80">
          <li>The corpus is the 329 studies behind the MedEvidence benchmark, not the full literature.</li>
          <li>Study records are mostly abstracts. A verdict can be no better than what the abstract reports.</li>
          <li>Verdicts support a reviewer&apos;s judgement. They are not medical advice.</li>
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
      </section>
    </div>
  );
}
