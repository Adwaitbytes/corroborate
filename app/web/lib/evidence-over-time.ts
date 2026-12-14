import type { Effect, Study } from "./api";
import { yearOf } from "./effects";

/** A study's direction as the graph reports it; `not reported` when the study has no finding on the comparison. */
export type Direction = Effect | "not reported";

export const DIRECTIONS: readonly Direction[] = ["higher", "lower", "no difference", "uncertain effect", "not reported"];

/** Leading direction among studies that report one; `mixed` when two or more directions tie for the lead. */
export type Plurality = Effect | "mixed";

export type YearPoint = {
  year: number;
  /** Studies first published in this year. */
  added: number;
  /** Running totals per direction, up to and including this year. */
  counts: Record<Direction, number>;
  total: number;
  /** `null` until at least one study reports a direction. */
  plurality: Plurality | null;
};

export type PluralityShift = { year: number; from: Plurality; to: Plurality };

function emptyCounts(): Record<Direction, number> {
  return { higher: 0, lower: 0, "no difference": 0, "uncertain effect": 0, "not reported": 0 };
}

function pluralityOf(counts: Record<Direction, number>): Plurality | null {
  let best = 0;
  let leaders: Effect[] = [];
  for (const direction of DIRECTIONS) {
    if (direction === "not reported") continue;
    const n = counts[direction];
    if (n > best) [best, leaders] = [n, [direction]];
    else if (n === best && n > 0) leaders.push(direction);
  }
  if (best === 0) return null;
  return leaders.length === 1 ? (leaders[0] as Effect) : "mixed";
}

/**
 * How the evidence picture accumulated: one point per publication year, with running counts per direction.
 * Undated studies are left out (the caller reports how many). Purely descriptive; it is not a verdict.
 */
export function cumulativeByYear(studies: readonly Study[]): YearPoint[] {
  const byYear = new Map<number, Direction[]>();
  for (const study of studies) {
    const year = yearOf(study.date);
    if (year === null) continue;
    const list = byYear.get(year) ?? [];
    list.push(study.effect ?? "not reported");
    byYear.set(year, list);
  }
  const counts = emptyCounts();
  let total = 0;
  const points: YearPoint[] = [];
  for (const year of [...byYear.keys()].sort((a, b) => a - b)) {
    const added = byYear.get(year) ?? [];
    for (const direction of added) counts[direction] += 1;
    total += added.length;
    points.push({ year, added: added.length, counts: { ...counts }, total, plurality: pluralityOf(counts) });
  }
  return points;
}

/** Years where the leading reported direction changed. The first direction to appear is not a shift. */
export function pluralityShifts(points: readonly YearPoint[]): PluralityShift[] {
  const shifts: PluralityShift[] = [];
  let previous: Plurality | null = null;
  for (const point of points) {
    if (point.plurality !== null && previous !== null && point.plurality !== previous) {
      shifts.push({ year: point.year, from: previous, to: point.plurality });
    }
    if (point.plurality !== null) previous = point.plurality;
  }
  return shifts;
}

/** Fewest studies with a reported direction before the chart says more than the tally already does. */
export const MIN_REPORTED_FOR_CHART = 2;

export function hasEnoughReportedDirections(studies: readonly Study[]): boolean {
  return studies.filter((study) => study.effect !== null).length >= MIN_REPORTED_FOR_CHART;
}

export function describeShift(shift: PluralityShift): string {
  return `${shift.year}: picture shifts from ${shift.from} to ${shift.to}`;
}
