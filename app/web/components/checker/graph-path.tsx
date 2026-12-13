import { ArrowDown, ArrowRight, ArrowUp } from "lucide-react";
import type { ReactNode } from "react";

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

/** One readable chain, Intervention → Comparator → Outcome ← Studies, instead of a force-directed hairball. */
export function GraphPath({ studies }: { studies: Study[] }) {
  const linked = studies.filter((s) => s.path.length > 0);
  const intervention = mostCommon(linked, "intervention");
  const comparator = mostCommon(linked, "comparator");
  const outcome = mostCommon(linked, "outcome");

  return (
    <section aria-labelledby="graph-heading" className="rounded-xl border bg-card px-5 pt-4 pb-5 sm:px-6">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h3 id="graph-heading" className="text-sm font-medium">
          Graph path
        </h3>
        <p className="text-[13px] text-muted-foreground">
          {linked.length} of {studies.length} {studies.length === 1 ? "study" : "studies"} reached through the evidence graph
        </p>
      </div>

      {linked.length === 0 ? (
        <p className="mt-4 rounded-lg border border-dashed px-4 py-3 text-sm text-muted-foreground">
          None of these studies has a graph finding for this comparison. They were matched on their text only.
        </p>
      ) : (
        <div className="mt-5 grid items-stretch gap-y-2 sm:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)_auto_minmax(0,1.1fr)] sm:gap-x-2">
          <ChainNode kind="Intervention" label={intervention} />
          <Edge label="compared with" horizontal={<ArrowRight />} vertical={<ArrowDown />} />
          <ChainNode kind="Comparator" label={comparator} />
          <Edge label="on outcome" horizontal={<ArrowRight />} vertical={<ArrowDown />} />
          <ChainNode kind="Outcome" label={outcome} emphasis />
          <div className="sm:col-start-5">
            <Edge label="reported by" horizontal={<ArrowUp />} vertical={<ArrowUp />} stacked />
          </div>
          <ul className="space-y-1.5 sm:col-start-5" aria-label="Studies reporting on this outcome">
            {linked.map((study) => {
              const meta = study.effect ? ANSWER_META[study.effect] : null;
              const Icon = meta?.icon;
              return (
                <li key={study.id}>
                  <a
                    href={`#study-${study.id}`}
                    className="flex min-h-9 items-center gap-2 rounded-md border bg-background px-2.5 py-1.5 text-[13px] transition-colors duration-150 hover:border-ring/60 hover:bg-accent/40 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                  >
                    <span className="font-medium tabular-nums">{yearOf(study.date) ?? "n.d."}</span>
                    <span className="truncate text-muted-foreground sm:hidden" aria-hidden>
                      Study {study.id}
                    </span>
                    <span className="sr-only">Study {study.id}</span>
                    <span className="ml-auto inline-flex shrink-0 items-center gap-1 text-foreground">
                      {Icon && <Icon className="size-3.5" aria-hidden />}
                      {meta ? meta.label : "No finding"}
                    </span>
                  </a>
                </li>
              );
            })}
          </ul>
        </div>
      )}
    </section>
  );
}

function ChainNode({ kind, label, emphasis = false }: { kind: string; label: string | null; emphasis?: boolean }) {
  return (
    <div
      className={cn(
        "flex min-w-0 flex-col justify-center rounded-lg border px-3 py-2.5",
        emphasis ? "border-primary/40 bg-accent" : "bg-background",
      )}
    >
      <p className="text-xs text-muted-foreground">{kind}</p>
      <p className={cn("mt-0.5 text-sm leading-snug font-medium text-pretty", !label && "text-muted-foreground")}>
        {label ?? "Not in graph"}
      </p>
    </div>
  );
}

function Edge({
  label,
  horizontal,
  vertical,
  stacked = false,
}: {
  label: string;
  horizontal: ReactNode;
  vertical: ReactNode;
  stacked?: boolean;
}) {
  return (
    <div
      className={cn(
        "flex items-center gap-1.5 pl-3 text-xs text-muted-foreground",
        stacked ? "sm:justify-center sm:pl-0" : "sm:flex-col sm:justify-center sm:gap-0.5 sm:pl-0",
      )}
    >
      <span className="[&_svg]:size-3.5 sm:hidden" aria-hidden>
        {vertical}
      </span>
      <span className="hidden [&_svg]:size-3.5 sm:block" aria-hidden>
        {horizontal}
      </span>
      <span className="whitespace-nowrap">{label}</span>
    </div>
  );
}
