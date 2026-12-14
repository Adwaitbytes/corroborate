"use client";

import { Check, Copy, Link2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Chip, Eyebrow } from "@/components/ui/panel";
import type { Study } from "@/lib/api";
import { ANSWER_META, formatStudyDate } from "@/lib/effects";
import { cn } from "@/lib/utils";

export function EvidenceList({ studies }: { studies: Study[] }) {
  if (studies.length === 0) return null;
  return (
    <section aria-labelledby="evidence-heading">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
        <div>
          <Eyebrow>Evidence · oldest first</Eyebrow>
          <h3 id="evidence-heading" className="mt-2.5 font-display text-[1.75rem] leading-[1.05] tracking-[-0.01em]">
            {studies.length} {studies.length === 1 ? "study" : "studies"}, in their own words
          </h3>
        </div>
        <p className="font-mono text-[12px] text-muted-foreground">Quotes are verbatim from each study record</p>
      </div>
      <ol className="mt-6 space-y-4">
        {studies.map((study, index) => (
          <li key={study.id} id={`study-${study.id}`} className="scroll-mt-24">
            <StudyCard study={study} index={index + 1} />
          </li>
        ))}
      </ol>
    </section>
  );
}

function citationFor(study: Study): string {
  return `${study.title || "Untitled study"}. Published ${formatStudyDate(study.date)}. Study ${study.id}.`;
}

function StudyCard({ study, index }: { study: Study; index: number }) {
  const effect = study.effect ? ANSWER_META[study.effect] : null;
  const EffectIcon = effect?.icon;
  const trail = study.path.filter((n) => n.kind !== "study" && n.kind !== "finding").map((n) => n.label);
  return (
    <article
      aria-labelledby={`study-title-${study.id}`}
      className="group/card rounded-xl border bg-card transition-[border-color,box-shadow] duration-200 target:border-primary target:ring-3 target:ring-primary/15"
    >
      <header className="flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-dashed px-5 py-3.5 font-mono text-[11px] tracking-[0.06em] uppercase sm:px-7">
        <span className="text-muted-foreground tabular-nums">{String(index).padStart(2, "0")}</span>
        <time dateTime={study.date} className="text-foreground tabular-nums">
          {formatStudyDate(study.date)}
        </time>
        <span className="text-muted-foreground tabular-nums">Study {study.id}</span>
        <span className="ml-auto flex flex-wrap items-center gap-2">
          {effect && EffectIcon ? (
            <Chip className="border-foreground/20">
              <EffectIcon className="size-3" strokeWidth={2.25} aria-hidden />
              Reports {effect.label.toLowerCase()}
            </Chip>
          ) : (
            <Chip className="border-dashed text-muted-foreground">No graph finding</Chip>
          )}
          {study.cited && <Chip className="border-primary bg-primary text-primary-foreground">Cited</Chip>}
        </span>
      </header>

      <div className="px-5 pt-5 pb-5 sm:px-7 sm:pt-6">
        <h4 id={`study-title-${study.id}`} className="max-w-[70ch] text-[15px] leading-snug font-medium text-pretty">
          {study.title || "Untitled study"}
        </h4>
        {study.quote && (
          <blockquote className="relative mt-5 border-l-2 border-quote-rule pl-5 sm:pl-6">
            <span
              className="pointer-events-none absolute -top-3 left-3 font-display text-[3.25rem] leading-none text-quote-rule/25 select-none sm:left-4"
              aria-hidden
            >
              “
            </span>
            <p className="relative font-display text-[1.3rem] leading-[1.45] text-foreground/90 sm:text-[1.4rem]">{study.quote}</p>
          </blockquote>
        )}
        <footer className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-3">
          {trail.length > 0 && (
            <p className="min-w-0 flex-1 font-mono text-[11px] tracking-[0.04em] text-muted-foreground">
              <span className="sr-only">Graph path: </span>
              {trail.join("  →  ")}
            </p>
          )}
          <div className="ml-auto flex items-center gap-1">
            <a
              href={`#study-${study.id}`}
              className="inline-flex h-8 items-center gap-1.5 rounded-md px-2 font-mono text-[11px] tracking-[0.06em] text-muted-foreground uppercase transition-colors hover:bg-secondary hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
            >
              <Link2 className="size-3.5" aria-hidden />
              Link
              <span className="sr-only"> to study {study.id}</span>
            </a>
            <CopyCitation text={citationFor(study)} />
          </div>
        </footer>
      </div>
    </article>
  );
}

const COPIED_MS = 1600;

function CopyCitation({ text }: { text: string }) {
  const [status, setStatus] = useState<"idle" | "copied" | "failed">("idle");
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setStatus("copied");
    } catch {
      // Clipboard access can be refused (permissions, insecure context); say so rather than pretend.
      setStatus("failed");
    }
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setStatus("idle"), COPIED_MS);
  };

  return (
    <button
      type="button"
      onClick={() => void copy()}
      className={cn(
        "inline-flex h-8 items-center gap-1.5 rounded-md px-2 font-mono text-[11px] tracking-[0.06em] uppercase transition-colors hover:bg-secondary focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
        status === "copied" ? "text-primary" : status === "failed" ? "text-caution" : "text-muted-foreground hover:text-foreground",
      )}
    >
      {status === "copied" ? <Check className="size-3.5" aria-hidden /> : <Copy className="size-3.5" aria-hidden />}
      <span aria-live="polite">{status === "copied" ? "Copied" : status === "failed" ? "Copy blocked" : "Cite"}</span>
    </button>
  );
}
