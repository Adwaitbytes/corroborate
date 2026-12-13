import { Quote } from "lucide-react";

import type { Study } from "@/lib/api";
import { ANSWER_META, formatStudyDate } from "@/lib/effects";

export function EvidenceList({ studies }: { studies: Study[] }) {
  if (studies.length === 0) return null;
  return (
    <section aria-labelledby="evidence-heading">
      <div className="flex flex-col gap-1 sm:flex-row sm:items-baseline sm:justify-between sm:gap-4">
        <h3 id="evidence-heading" className="text-sm font-medium">
          Studies, oldest first
        </h3>
        <p className="text-[13px] text-muted-foreground">Quotes are verbatim from each study record.</p>
      </div>
      <ol className="mt-4 space-y-3">
        {studies.map((study) => (
          <li key={study.id} id={`study-${study.id}`} className="scroll-mt-24">
            <StudyCard study={study} />
          </li>
        ))}
      </ol>
    </section>
  );
}

function StudyCard({ study }: { study: Study }) {
  const effect = study.effect ? ANSWER_META[study.effect] : null;
  const EffectIcon = effect?.icon;
  const trail = study.path.filter((n) => n.kind !== "study" && n.kind !== "finding").map((n) => n.label);
  return (
    <article className="rounded-xl border bg-card px-5 py-4 transition-colors duration-200 target:border-ring target:ring-2 target:ring-ring/30 sm:px-6 sm:py-5">
      <header className="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-[13px]">
        <time dateTime={study.date} className="font-medium tabular-nums">
          {formatStudyDate(study.date)}
        </time>
        {effect && EffectIcon ? (
          <span className="inline-flex items-center gap-1 rounded-md bg-secondary px-1.5 py-0.5 text-secondary-foreground">
            <EffectIcon className="size-3.5" aria-hidden />
            Reports {effect.label.toLowerCase()}
          </span>
        ) : (
          <span className="rounded-md border border-dashed px-1.5 py-0.5 text-muted-foreground">No graph finding</span>
        )}
        {study.cited && (
          <span className="rounded-md bg-accent px-1.5 py-0.5 text-accent-foreground">Cited in verdict</span>
        )}
        <span className="ml-auto text-muted-foreground tabular-nums">Study {study.id}</span>
      </header>
      <h4 className="mt-2.5 text-[15px] leading-snug font-medium text-pretty">{study.title || "Untitled study"}</h4>
      {study.quote && (
        <blockquote className="relative mt-3 border-l-2 border-quote-rule pl-4">
          <Quote className="absolute top-1 -left-[25px] hidden size-3.5 text-muted-foreground/60 sm:block" aria-hidden />
          <p className="font-serif text-[16.5px] leading-[1.65] text-foreground/90">{study.quote}</p>
        </blockquote>
      )}
      {trail.length > 0 && (
        <p className="mt-3 text-[13px] text-muted-foreground">
          <span className="sr-only">Graph path: </span>
          {trail.join(" → ")}
        </p>
      )}
    </article>
  );
}
