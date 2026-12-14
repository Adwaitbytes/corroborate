import { describe, expect, it } from "vitest";

import { benchmarkOgFigures } from "./benchmark-figures";
import { SUMMARY, type Summary } from "../../lib/results";

describe("benchmarkOgFigures", () => {
  it("reads the honest headline from summary.json", () => {
    const figures = benchmarkOgFigures(SUMMARY);
    const primary = SUMMARY.comparisons.find((c) => c.family === "primary" && c.subset === "all");
    expect(primary).toBeDefined();
    expect(figures.system.accuracy).toBe(SUMMARY.arms[SUMMARY.primary]?.accuracy.mean?.toFixed(3));
    expect(figures.baseline.accuracy).toBe(SUMMARY.arms[SUMMARY.baseline]?.accuracy.mean?.toFixed(3));
    expect(figures.questions).toBe(primary?.n);
    expect(figures.delta).toBe(`${primary && primary.delta < 0 ? "−" : "+"}${Math.abs((primary?.delta ?? 0) * 100).toFixed(1)}`);
    expect(figures.significant).toBe((primary?.p_value ?? 0) < 0.05);
  });

  it("refuses to render a card when an arm has no measured accuracy", () => {
    const broken: Summary = structuredClone(SUMMARY);
    const arm = broken.arms[broken.primary];
    if (!arm) throw new Error("fixture has no primary arm");
    arm.accuracy.mean = null;
    expect(() => benchmarkOgFigures(broken)).toThrow(/mean accuracy/);
  });
});
