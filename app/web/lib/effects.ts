import { ArrowDown, ArrowUp, CircleSlash, Equal, type LucideIcon, Waves } from "lucide-react";

import type { Answer, Effect } from "@/lib/api";

type AnswerMeta = { label: string; icon: LucideIcon; sentence: string };

export const ANSWER_META: Record<Answer, AnswerMeta> = {
  higher: { label: "Higher", icon: ArrowUp, sentence: "The evidence shows a higher rate with the intervention." },
  lower: { label: "Lower", icon: ArrowDown, sentence: "The evidence shows a lower rate with the intervention." },
  "no difference": { label: "No difference", icon: Equal, sentence: "The evidence shows no meaningful difference." },
  "uncertain effect": {
    label: "Uncertain effect",
    icon: Waves,
    sentence: "Studies exist, but they don't settle the direction of the effect.",
  },
  "insufficient data": {
    label: "Insufficient data",
    icon: CircleSlash,
    sentence: "There isn't enough evidence to support or refute this claim.",
  },
};

export const EFFECTS: readonly Effect[] = ["higher", "lower", "no difference", "uncertain effect"];

export function formatStudyDate(iso: string): string {
  const parsed = new Date(`${iso}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime())) return iso || "Undated";
  return parsed.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
}

export function yearOf(iso: string): number | null {
  const year = Number.parseInt(iso.slice(0, 4), 10);
  return Number.isFinite(year) ? year : null;
}
