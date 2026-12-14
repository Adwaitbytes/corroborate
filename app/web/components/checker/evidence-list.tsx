"use client";

import { Check, ChevronDown, Copy, Link2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Chip, Eyebrow } from "@/components/ui/panel";
import type { Study } from "@/lib/api";
import { ANSWER_META, formatStudyDate } from "@/lib/effects";
import { cn } from "@/lib/utils";

export function EvidenceList({ studies }: { studies: Study[] }) {
  const details = useRef<HTMLDetailsElement>(null);

  // Timeline and graph chips link to #study-<id>; a set-aside study must be revealed before the browser can scroll to it.
  useEffect(() => {
    const reveal = () => {
      const id = decodeURIComponent(window.location.hash.slice(1));
      const target = id ? document.getElementById(id) : null;
      if (!target || !details.current?.contains(target) || details.current.open) return;
      details.current.open = true;
      target.scrollIntoView({ block: "start" });
    };
    window.addEventListener("hashchange", reveal);
    return () => window.removeEventListener("hashchange", reveal);
  }, []);

  if (studies.length === 0) return null;
  // The API returns studies oldest first; keep that order within each group.
  const cited = studies.filter((s) => s.cited);
  const setAside = studies.filter((s) => !s.cited);
  return (
    <section aria-labelledby="evidence-heading">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-2">
        <div>
          <Eyebrow>Evidence · cited first</Eyebrow>
          <h3 id="evidence-heading" className="mt-3 font-display text-[2rem] leading-[1.05] tracking-[-0.015em]">
            {cited.length} cited of {studies.length} {studies.length === 1 ? "study" : "studies"} read
          </h3>
        </div>
        <p className="text-[14px] text-muted-foreground">Quotes are verbatim from each study record</p>
      </div>
      {cited.length > 0 ? (
        <StudyList studies={cited} className="mt-6" />
      ) : (
        <p className="mt-6 rounded-xl border bg-card p-6 text-[15px] text-muted-foreground">
          The verdict cites none of these studies.
        </p>
      )}
      {setAside.length > 0 && (
        <details ref={details} className="group/details mt-6 rounded-xl border bg-card/60 open:bg-transparent">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-4 rounded-xl px-6 py-4 text-[14px] font-medium transition-colors hover:bg-secondary/60 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none [&::-webkit-details-marker]:hidden">
            <span>
              Read and set aside <span className="font-mono text-muted-foreground tabular-nums">({setAside.length})</span>
            </span>
            <ChevronDown className="size-4 text-muted-foreground transition-transform duration-200 group-open/details:rotate-180" aria-hidden />
          </summary>
          <StudyList studies={setAside} className="px-0 pt-2" />
        </details>
      )}
    </section>
  );
}

function StudyList({ studies, className }: { studies: Study[]; className?: string }) {
  return (
    <ol className={cn("space-y-4", className)}>
      {studies.map((study) => (
        <li key={study.id} id={`study-${study.id}`} className="scroll-mt-24">
          <StudyCard study={study} />
        </li>
      ))}
    </ol>
  );
}

function citationFor(study: Study): string {
  return `${study.title || "Untitled study"}. Published ${formatStudyDate(study.date)}. Study ${study.id}.`;
}

function StudyCard({ study }: { study: Study }) {
  const effect = study.effect ? ANSWER_META[study.effect] : null;
  const EffectIcon = effect?.icon;
  const trail = study.path.filter((n) => n.kind !== "study" && n.kind !== "finding").map((n) => n.label);
  return (
    <article
      aria-labelledby={`study-title-${study.id}`}
      className="rounded-xl border bg-card p-6 transition-[border-color,box-shadow] duration-200 target:border-primary target:ring-3 target:ring-primary/15"
    >
      <header className="flex flex-wrap items-center gap-x-3 gap-y-2 text-[12px] leading-none">
        <time dateTime={study.date} className="font-mono text-foreground tabular-nums">
          {formatStudyDate(study.date)}
        </time>
        <span className="font-mono text-muted-foreground tabular-nums">Study {study.id}</span>
        <span className="ml-auto inline-flex items-center gap-2">
          {effect && EffectIcon ? (
            <Chip className="border-foreground/20">
              <EffectIcon className="size-3" strokeWidth={2.25} aria-hidden />
              Reports {effect.label.toLowerCase()}
            </Chip>
          ) : (
            <Chip className="text-muted-foreground">No graph finding</Chip>
          )}
          {study.cited && <Chip className="border-primary bg-primary text-primary-foreground">Cited</Chip>}
        </span>
      </header>
      <h4 id={`study-title-${study.id}`} className="mt-4 max-w-[70ch] text-[15px] leading-snug font-medium text-pretty">
        {study.title || "Untitled study"}
      </h4>
      {study.quote && (
        <blockquote className="mt-4 border-l-2 border-quote-rule pl-5">
          <p className="font-display text-[20px] leading-[1.4] text-foreground/90">“{study.quote}”</p>
        </blockquote>
      )}
      <footer className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-3">
        {trail.length > 0 && (
          <p className="min-w-0 flex-1 text-[12px] text-muted-foreground">
            <span className="sr-only">Graph path: </span>
            {trail.join("  →  ")}
          </p>
        )}
        <div className="ml-auto flex items-center gap-1">
          <a
            href={`#study-${study.id}`}
            className="inline-flex h-9 items-center gap-1.5 rounded-md px-2.5 text-[14px] font-medium text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
          >
            <Link2 className="size-4" aria-hidden />
            Link
            <span className="sr-only"> to study {study.id}</span>
          </a>
          <CopyCitation text={citationFor(study)} />
        </div>
      </footer>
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
        "inline-flex h-9 items-center gap-1.5 rounded-md px-2.5 text-[14px] font-medium transition-colors hover:bg-secondary focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none",
        status === "copied" ? "text-primary" : status === "failed" ? "text-caution" : "text-muted-foreground hover:text-foreground",
      )}
    >
      {status === "copied" ? <Check className="size-4" aria-hidden /> : <Copy className="size-4" aria-hidden />}
      <span aria-live="polite">{status === "copied" ? "Copied" : status === "failed" ? "Copy blocked" : "Cite"}</span>
    </button>
  );
}
