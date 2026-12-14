import { Eyebrow } from "@/components/ui/panel";
import type { CheckResponse, Effect } from "@/lib/api";
import { ANSWER_META, EFFECTS } from "@/lib/effects";
import { cn } from "@/lib/utils";

type Key = Effect | "unreported";

// Bars across all groups, so the chart reads as shares rather than raw counts, like a status overview.
const TOTAL_BARS = 24;

// Directions are told apart by weight and texture, never by red and green: a direction is not a judgement.
const BAR_CLASS: Record<Key, string> = {
  higher: "bg-parchment",
  lower: "bg-[color-mix(in_oklab,var(--primary)_45%,var(--parchment))]",
  "no difference": "bg-parchment/50",
  "uncertain effect": "bg-parchment/25",
  unreported: "bg-parchment/15",
};

/** Each direction's share of the studies as a run of thin bars under a percent chip. Drawn for the ink verdict card. */
export function TallyBar({ tally }: { tally: CheckResponse["tally"] }) {
  if (tally.studies === 0) return null;
  const rows = [
    ...EFFECTS.map((effect) => ({ key: effect as Key, label: ANSWER_META[effect].label, count: tally.by_effect[effect] ?? 0 })),
    { key: "unreported" as const, label: "No finding", count: tally.unreported },
  ].filter((row) => row.count > 0);
  return (
    <figure aria-labelledby="tally-caption" className="flex flex-col">
      <figcaption id="tally-caption">
        <Eyebrow tone="ink">
          How {tally.studies} {tally.studies === 1 ? "study points" : "studies point"}
        </Eyebrow>
      </figcaption>
      <div className="mt-12 flex flex-wrap items-end gap-x-5 gap-y-10" aria-hidden>
        {rows.map((row) => {
          const share = row.count / tally.studies;
          const bars = Math.max(2, Math.round(share * TOTAL_BARS));
          return (
            <div key={row.key} className="relative flex h-24 min-w-12 items-end gap-[3px] border-l border-parchment/70 pl-[5px]">
              <span className="absolute -top-1 left-0 -translate-x-1/2 -translate-y-full rounded-full bg-parchment px-2 py-0.5 font-mono text-[12px] font-medium text-ink tabular-nums">
                {Math.round(share * 100)}%
              </span>
              {Array.from({ length: bars }, (_, i) => (
                <span
                  key={i}
                  className={cn(
                    "h-[62%] w-[3px] rounded-[1px] motion-safe:animate-in motion-safe:fade-in motion-safe:slide-in-from-bottom-3",
                    BAR_CLASS[row.key],
                  )}
                  style={{ animationDelay: `${i * 18}ms`, animationFillMode: "both" }}
                />
              ))}
            </div>
          );
        })}
      </div>
      <ul className="text-[12px] font-medium tracking-[0.08em] mt-5 flex flex-wrap gap-x-4 gap-y-2 text-parchment/75 uppercase">
        {rows.map(({ key, label, count }) => (
          <li key={key} className="flex items-center gap-1.5">
            <span className={cn("size-2 rounded-[1px]", BAR_CLASS[key])} aria-hidden />
            <span>
              {label} <span className="text-parchment tabular-nums">{count}</span>
            </span>
          </li>
        ))}
      </ul>
    </figure>
  );
}
