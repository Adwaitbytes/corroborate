import { describe, expect, it } from "vitest";

import type { Effect, Study } from "./api";
import { cumulativeByYear, describeShift, hasEnoughReportedDirections, pluralityShifts } from "./evidence-over-time";

function study(id: string, date: string, effect: Effect | null): Study {
  return { id, title: `Study ${id}`, date, quote: "", path: [], effect, cited: false };
}

describe("cumulativeByYear", () => {
  it("returns nothing for no studies", () => {
    expect(cumulativeByYear([])).toEqual([]);
  });

  it("accumulates running counts per direction, one point per publication year, in year order", () => {
    const points = cumulativeByYear([
      study("c", "2007-05-01", "no difference"),
      study("a", "2001-03-01", "higher"),
      study("b", "2001-09-01", null),
      study("d", "2007-11-30", "lower"),
      study("e", "2012-01-01", "higher"),
    ]);
    expect(points.map((p) => p.year)).toEqual([2001, 2007, 2012]);
    expect(points.map((p) => p.added)).toEqual([2, 2, 1]);
    expect(points.map((p) => p.total)).toEqual([2, 4, 5]);
    expect(points[0]?.counts).toEqual({ higher: 1, lower: 0, "no difference": 0, "uncertain effect": 0, "not reported": 1 });
    expect(points[2]?.counts).toEqual({ higher: 2, lower: 1, "no difference": 1, "uncertain effect": 0, "not reported": 1 });
  });

  it("leaves out undated studies", () => {
    const points = cumulativeByYear([study("a", "", "higher"), study("b", "2003-01-01", "lower")]);
    expect(points).toHaveLength(1);
    expect(points[0]?.total).toBe(1);
  });

  it("reads plurality from reported directions only, and calls a tie mixed", () => {
    const points = cumulativeByYear([
      study("a", "2000-01-01", null),
      study("b", "2001-01-01", "higher"),
      study("c", "2002-01-01", "lower"),
      study("d", "2003-01-01", "lower"),
    ]);
    expect(points.map((p) => p.plurality)).toEqual([null, "higher", "mixed", "lower"]);
  });
});

describe("pluralityShifts", () => {
  it("reports only real changes, not the first direction to appear", () => {
    const points = cumulativeByYear([
      study("a", "2000-01-01", null),
      study("b", "2001-01-01", "higher"),
      study("c", "2004-01-01", "higher"),
      study("d", "2007-01-01", "no difference"),
      study("e", "2007-06-01", "no difference"),
    ]);
    const shifts = pluralityShifts(points);
    expect(shifts).toEqual([{ year: 2007, from: "higher", to: "mixed" }]);
    expect(describeShift(shifts[0]!)).toBe("2007: picture shifts from higher to mixed");
  });

  it("is empty when the leading direction never changes", () => {
    const points = cumulativeByYear([study("a", "2001-01-01", "lower"), study("b", "2005-01-01", "lower")]);
    expect(pluralityShifts(points)).toEqual([]);
  });
});

describe("hasEnoughReportedDirections", () => {
  it("hides the chart until at least two studies report a direction", () => {
    expect(hasEnoughReportedDirections([])).toBe(false);
    expect(hasEnoughReportedDirections([study("a", "2001-01-01", "higher"), study("b", "2002-01-01", null)])).toBe(false);
    expect(hasEnoughReportedDirections([study("a", "2001-01-01", "higher"), study("b", "2002-01-01", "lower")])).toBe(true);
  });
});
