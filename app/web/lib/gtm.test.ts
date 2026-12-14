import { describe, expect, it } from "vitest";

import {
  PRICE_POINTS,
  READER_PRICE,
  STRONGER_READER_PRICE,
  costScenarios,
  formatCostUsd,
  formatMarginPct,
  grossMargin,
  readerCostUsd,
  readerTokens,
} from "./gtm";
import { SUMMARY } from "./results";

describe("GTM unit economics", () => {
  const tokens = readerTokens();

  it("uses the token means GTM.md quotes", () => {
    expect(Math.round(tokens.input)).toBe(17_767);
    expect(Math.round(tokens.output)).toBe(671);
  });

  it("reproduces the measured $0.0021 per check on claude-haiku-5-5", () => {
    const cost = readerCostUsd(tokens, READER_PRICE);
    expect(cost.toFixed(4)).toBe("0.0021");
    expect(cost).toBeCloseTo(SUMMARY.arms.hydragraph?.cost_per_question.mean ?? Number.NaN, 5);
  });

  it("prices the stronger reader at $0.042 per comparison", () => {
    expect(readerCostUsd(tokens, STRONGER_READER_PRICE).toFixed(3)).toBe("0.042");
  });

  it("gives the cost per claim GTM.md states", () => {
    expect(costScenarios(tokens).map((s) => formatCostUsd(s.cost))).toEqual(["$0.0022", "$0.0066", "$0.127"]);
  });

  it("matches the gross-margin table in GTM.md, section 8", () => {
    const table = PRICE_POINTS.map((point) => costScenarios(tokens).map((s) => formatMarginPct(grossMargin(point.price, s.cost))));
    expect(table).toEqual([
      ["99.9%", "99.8%", "95.8%"],
      ["99.9%", "99.7%", "94.9%"],
      ["99.6%", "98.7%", "74.1%"],
    ]);
  });

  it("refuses an arm with no token data", () => {
    expect(() => readerTokens(SUMMARY, "no-such-arm")).toThrow(/no-such-arm/);
  });
});
