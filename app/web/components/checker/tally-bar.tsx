import type { CheckResponse } from "@/lib/api";
import { ANSWER_META, EFFECTS } from "@/lib/effects";

const SEGMENT_CLASS: Record<(typeof EFFECTS)[number] | "unreported", string> = {
  higher: "bg-chart-1",
  lower: "bg-chart-2",
  "no difference": "bg-chart-3",
  "uncertain effect": "bg-chart-4",
  unreported: "bg-[repeating-linear-gradient(135deg,var(--chart-5)_0_4px,transparent_4px_8px)] border border-border",
};

export function TallyBar({ tally }: { tally: CheckResponse["tally"] }) {
  if (tally.studies === 0) return null;
  const rows = [
    ...EFFECTS.map((effect) => ({ key: effect, label: ANSWER_META[effect].label, icon: ANSWER_META[effect].icon, count: tally.by_effect[effect] ?? 0 })),
    { key: "unreported" as const, label: "No graph finding", icon: null, count: tally.unreported },
  ].filter((row) => row.count > 0);

  return (
    <figure aria-labelledby="tally-caption">
      <figcaption id="tally-caption" className="text-sm font-medium">
        How the {tally.studies} {tally.studies === 1 ? "study" : "studies"} point
      </figcaption>
      <div className="mt-3 flex h-2.5 gap-0.5 overflow-hidden rounded-full" aria-hidden>
        {rows.map((row) => (
          <span key={row.key} className={SEGMENT_CLASS[row.key]} style={{ flexGrow: row.count }} />
        ))}
      </div>
      <ul className="mt-3 flex flex-wrap gap-x-5 gap-y-1.5 text-[13px] text-muted-foreground">
        {rows.map(({ key, label, icon: Icon, count }) => (
          <li key={key} className="flex items-center gap-1.5">
            <span className={`size-2 rounded-full ${SEGMENT_CLASS[key]}`} aria-hidden />
            {Icon && <Icon className="size-3.5" aria-hidden />}
            <span>
              {label} <span className="font-medium text-foreground tabular-nums">{count}</span>
            </span>
          </li>
        ))}
      </ul>
    </figure>
  );
}
