import { readFileSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

import { EFFICIENCY, LOADTEST, PARITY, SUMMARY, armRows, formatP, overallComparisons, pct, primaryComparison, signed } from "./results";

const REPO_RESULTS = join(__dirname, "..", "..", "..", "results");
const COPIES = join(__dirname, "results-data");

describe("committed results", () => {
  it.each(["summary.json", "analysis.json", "parity.json", "loadtest.json"])("%s is an exact copy of results/%s", (file) => {
    expect(readFileSync(join(COPIES, file), "utf8")).toBe(readFileSync(join(REPO_RESULTS, file), "utf8"));
  });

  it("reads the preregistered primary comparison", () => {
    const primary = primaryComparison(SUMMARY);
    expect(primary.arm).toBe("hydragraph");
    expect(primary.baseline).toBe("hybrid_rerank");
    expect(signed(primary.delta)).toBe("−0.032");
    expect(signed(primary.ci_low)).toBe("−0.076");
    expect(signed(primary.ci_high)).toBe("+0.012");
    expect(formatP(primary.p_value)).toBe("0.16");
  });

  it("puts the primary comparison first", () => {
    expect(overallComparisons(SUMMARY)[0]?.family).toBe("primary");
  });

  it("groups arms and sorts each group by accuracy", () => {
    const baselines = armRows(SUMMARY, "baseline");
    expect(baselines[0]?.id).toBe("hybrid_rerank");
    expect(baselines.map((r) => r.accuracy)).toEqual([...baselines.map((r) => r.accuracy)].sort((a, b) => b - a));
    expect(armRows(SUMMARY, "system").map((r) => r.id)).toEqual(["hydragraph"]);
  });

  it("reads the post-hoc efficiency frontier", () => {
    expect(EFFICIENCY.frontier_arms).toEqual(["hybrid_rerank", "bm25", "hybrid"]);
    const graph = EFFICIENCY.arms.find((r) => r.arm === "hydragraph");
    expect(graph?.on_frontier).toBe(false);
    expect(EFFICIENCY.arms.filter((r) => r.role !== "retrieval").every((r) => r.on_frontier === null)).toBe(true);
  });

  it("reads parity and both load-test runs", () => {
    expect(PARITY.report.both_match).toBe(284);
    expect(LOADTEST.first_run.ok).toBe(260);
    expect(LOADTEST.rerun.ok).toBe(300);
  });
});

describe("formatters", () => {
  it("uses a true minus sign and a plus sign", () => {
    expect(signed(-0.0317)).toBe("−0.032");
    expect(signed(0.0116)).toBe("+0.012");
    expect(signed(0)).toBe("±0.000");
  });

  it("formats proportions and p-values", () => {
    expect(pct(0.5669014)).toBe("56.7%");
    expect(formatP(0.0026)).toBe("0.003");
    expect(formatP(1.5e-8)).toBe("< 0.001");
  });
});
