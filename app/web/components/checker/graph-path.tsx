"use client";

import { useEffect, useState } from "react";

import { Eyebrow } from "@/components/ui/panel";
import type { PathNode, Study } from "@/lib/api";
import { ANSWER_META, yearOf } from "@/lib/effects";
import { cn } from "@/lib/utils";

type ChainKind = "intervention" | "comparator" | "outcome";

function mostCommon(studies: Study[], kind: ChainKind): string | null {
  const counts = new Map<string, number>();
  for (const study of studies) {
    const node = study.path.find((n: PathNode) => n.kind === kind);
    if (node) counts.set(node.label, (counts.get(node.label) ?? 0) + 1);
  }
  let best: string | null = null;
  let bestCount = 0;
  for (const [label, count] of counts) {
    if (count > bestCount) [best, bestCount] = [label, count];
  }
  return best;
}

/**
 * The comparison the claim matched, as a centre card, with every study that reports on it as a chip on a
 * hairline into the card. Studies alternate sides by date; on narrow screens the chips wrap under the card.
 */
export function GraphPath({ studies }: { studies: Study[] }) {
  const linked = studies.filter((s) => s.path.length > 0);
  const intervention = mostCommon(linked, "intervention");
  const comparator = mostCommon(linked, "comparator");
  const outcome = mostCommon(linked, "outcome");
  const withFinding = linked.filter((s) => s.effect !== null).length;
  const left = linked.filter((_, i) => i % 2 === 0);
  const right = linked.filter((_, i) => i % 2 === 1);
  const [drawn, setDrawn] = useState(false);

  useEffect(() => {
    const frame = requestAnimationFrame(() => setDrawn(true));
    return () => cancelAnimationFrame(frame);
  }, []);

  return (
    <section aria-labelledby="graph-heading" className="@container">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
        <div>
          <Eyebrow>Graph path</Eyebrow>
          <h3 id="graph-heading" className="mt-3 font-display text-[2rem] leading-[1.05] tracking-[-0.015em]">
            How the claim reached the evidence
          </h3>
        </div>
        <p className="text-[14px] text-muted-foreground tabular-nums">
          {linked.length} of {studies.length} {studies.length === 1 ? "study" : "studies"} via the graph
        </p>
      </div>

      {linked.length === 0 ? (
        <p className="mt-6 rounded-xl border bg-card px-5 py-4 text-[15px] text-muted-foreground">
          None of these studies has a graph finding for this comparison. They were matched on their text only.
        </p>
      ) : (
        <div className="relative mt-6 overflow-hidden rounded-xl border bg-card px-4 py-8 sm:px-6 sm:py-10">
          <div className="halftone pointer-events-none absolute inset-0 opacity-[0.06]" aria-hidden />
          <div className="relative grid items-center gap-y-6 @2xl:grid-cols-[minmax(0,1fr)_minmax(0,15.5rem)_minmax(0,1fr)]">
            <StudyColumn studies={left} side="left" drawn={drawn} />
            <div className="row-start-1 rounded-xl bg-primary p-1.5 text-primary-foreground shadow-[0_24px_48px_-24px_color-mix(in_oklab,var(--primary)_70%,transparent)] motion-safe:animate-in motion-safe:fade-in motion-safe:zoom-in-95 motion-safe:duration-500 @2xl:col-start-2">
              <div className="rounded-lg bg-card px-3.5 py-3 text-foreground">
                <p className="text-[12px] font-medium tracking-[0.08em] text-muted-foreground uppercase">Outcome</p>
                <p className="mt-1 text-[14.5px] leading-snug font-medium text-pretty">{outcome ?? "Not in graph"}</p>
              </div>
              <dl className="space-y-3 px-3.5 pt-4 pb-3">
                <div>
                  <dt className="text-[12px] font-medium tracking-[0.08em] text-primary-foreground/70 uppercase">Intervention</dt>
                  <dd className="mt-0.5 text-[13.5px] leading-snug text-pretty">{intervention ?? "Not in graph"}</dd>
                </div>
                <div className="border-l border-primary-foreground/30 pl-3">
                  <dt className="text-[12px] font-medium tracking-[0.08em] text-primary-foreground/70 uppercase">Compared with</dt>
                  <dd className="mt-0.5 text-[13.5px] leading-snug text-pretty">{comparator ?? "Not in graph"}</dd>
                </div>
                <div className="flex items-center justify-between border-t border-primary-foreground/20 pt-3 font-mono text-[12px] tabular-nums">
                  <dt className="text-primary-foreground/70 uppercase">Findings</dt>
                  <dd>
                    {withFinding} of {linked.length}
                  </dd>
                </div>
              </dl>
            </div>
            <StudyColumn studies={right} side="right" drawn={drawn} />
          </div>
          <p className="text-[12px] font-medium tracking-[0.08em] relative mt-8 text-center text-muted-foreground uppercase">
            Filled chip: the study reports a finding on this comparison · outlined: matched without one
          </p>
        </div>
      )}
    </section>
  );
}

function StudyColumn({ studies, side, drawn }: { studies: Study[]; side: "left" | "right"; drawn: boolean }) {
  return (
    <ul
      className={cn(
        "flex flex-wrap gap-2 @2xl:flex-col @2xl:flex-nowrap @2xl:gap-2.5",
        side === "left" ? "@2xl:col-start-1 @2xl:items-end" : "@2xl:col-start-3 @2xl:items-start",
      )}
      aria-label={side === "left" ? "Studies, first half" : "Studies, second half"}
    >
      {studies.map((study, index) => {
        const meta = study.effect ? ANSWER_META[study.effect] : null;
        const Icon = meta?.icon;
        return (
          <li key={study.id} className={cn("flex items-center", side === "right" && "@2xl:flex-row-reverse")}>
            <a
              href={`#study-${study.id}`}
              aria-label={`Study ${study.id}, ${yearOf(study.date) ?? "undated"}, ${meta ? `reports ${meta.label.toLowerCase()}` : "no finding"}`}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-full py-1 pr-3 pl-1 font-mono text-[12px] whitespace-nowrap transition-[transform,background-color,border-color] duration-150 ease-out-quart hover:-translate-y-px focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
                meta
                  ? "bg-ink text-parchment hover:bg-primary dark:bg-primary dark:text-primary-foreground"
                  : "border border-foreground/20 bg-background text-foreground hover:border-primary hover:text-primary",
              )}
            >
              <span
                className={cn(
                  "grid h-5 min-w-5 place-items-center rounded-full px-1.5 tabular-nums",
                  meta ? "bg-parchment/15 dark:bg-primary-foreground/15" : "bg-secondary",
                )}
              >
                {Icon ? <Icon className="size-3" strokeWidth={2.25} aria-hidden /> : (yearOf(study.date) ?? "n.d.")}
              </span>
              {meta ? `${yearOf(study.date) ?? "n.d."} · ${meta.label}` : `Study ${study.id}`}
            </a>
            <span
              className={cn(
                "hidden h-px w-10 shrink-0 bg-foreground/35 transition-transform duration-500 ease-out-quart @2xl:block @4xl:w-14",
                side === "left" ? "origin-left" : "origin-right",
                drawn ? "scale-x-100" : "scale-x-0",
              )}
              style={{ transitionDelay: `${200 + index * 50}ms` }}
              aria-hidden
            />
            <span className="hidden size-1.5 shrink-0 rounded-full bg-primary @2xl:block" aria-hidden />
          </li>
        );
      })}
    </ul>
  );
}
