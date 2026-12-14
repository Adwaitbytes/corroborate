import { z } from "zod";

import rawAnalysis from "./results-data/analysis.json";
import rawLoadtest from "./results-data/loadtest.json";
import rawParity from "./results-data/parity.json";
import rawSummary from "./results-data/summary.json";

/**
 * The files in `lib/results-data/` are byte copies of `results/summary.json`, `results/analysis.json`,
 * `results/parity.json` and `results/loadtest.json`, which the benchmark runner, the analysis and the load-test
 * tool write. `results.test.ts` fails
 * if a copy drifts from its source, so no number on the site is ever typed by hand.
 */

const meanSd = z.object({ mean: z.number().nullable(), sd: z.number().nullable(), n_runs: z.number().int() });

const armSummarySchema = z.object({
  arm: z.string(),
  runs: z.number().int().positive(),
  n_questions: z.number().int().positive(),
  accuracy: meanSd,
  macro_f1: meanSd,
  study_recall: meanSd,
  citation_precision: meanSd,
  cost_per_question: meanSd,
  input_tokens_per_question: meanSd,
  output_tokens_per_question: meanSd,
  latency_ms: z.object({ n: z.number().int(), p50: z.number().nullable(), p95: z.number().nullable(), p99: z.number().nullable() }),
});
export type ArmSummary = z.infer<typeof armSummarySchema>;

const comparisonSchema = z.object({
  arm: z.string(),
  baseline: z.string(),
  subset: z.string(),
  family: z.enum(["primary", "secondary"]),
  n: z.number().int(),
  accuracy_arm: z.number(),
  accuracy_baseline: z.number(),
  delta: z.number(),
  ci_low: z.number(),
  ci_high: z.number(),
  mcnemar_b: z.number().int(),
  mcnemar_c: z.number().int(),
  p_value: z.number(),
  p_holm: z.number().nullable(),
  recall_delta: z.number(),
  recall_ci_low: z.number(),
  recall_ci_high: z.number(),
});
export type Comparison = z.infer<typeof comparisonSchema>;

export const summarySchema = z.object({
  baseline: z.string(),
  primary: z.string(),
  resamples: z.number().int(),
  arms: z.record(z.string(), armSummarySchema),
  comparisons: z.array(comparisonSchema),
});
export type Summary = z.infer<typeof summarySchema>;

const parityReportSchema = z.object({
  status: z.string(),
  total: z.number().int(),
  completed: z.number().int(),
  retrieval_matches: z.number().int(),
  verdict_matches: z.number().int(),
  both_match: z.number().int(),
  errors: z.number().int(),
  baseline_file: z.string(),
  retriever: z.string(),
  finished_at: z.string().nullable(),
  duration_ms: z.number().nullable(),
});

export const parityRecordSchema = z.object({
  source: z.string(),
  deployment: z.string(),
  baseline: z.string(),
  note: z.string(),
  report: parityReportSchema,
});
export type ParityRecord = z.infer<typeof parityRecordSchema>;

const loadRunSchema = z.object({
  requests: z.number().int(),
  concurrency: z.number().int(),
  ok: z.number().int(),
  errors: z.number().int(),
  error_breakdown: z.record(z.string(), z.number().int()),
  latency_ms_successful: z.object({ p50: z.number(), p95: z.number(), p99: z.number(), mean: z.number(), max: z.number() }),
  duration_s: z.number(),
  throughput_rps: z.number(),
  finished_at: z.string(),
});
export type LoadRun = z.infer<typeof loadRunSchema>;

export const loadtestSchema = z.object({
  source: z.string(),
  deployment: z.string(),
  note: z.string(),
  first_run: loadRunSchema,
  rerun: loadRunSchema,
});
export type Loadtest = z.infer<typeof loadtestSchema>;

const efficiencyRowSchema = z.object({
  arm: z.string(),
  role: z.enum(["retrieval", "ceiling", "floor"]),
  accuracy_mean: z.number(),
  accuracy_sd: z.number(),
  n_runs: z.number().int(),
  retrieval_ms_p50: z.number().nullable(),
  retrieval_ms_n: z.number().int(),
  cost_per_question_usd: z.number(),
  on_frontier: z.boolean().nullable(),
});
export type EfficiencyRow = z.infer<typeof efficiencyRowSchema>;

/** The post-hoc `efficiency` key of `results/analysis.json`, written by `bench.efficiency`. */
export const efficiencySchema = z.object({
  note: z.string(),
  latency_basis: z.string(),
  cost_basis: z.string(),
  frontier_arms: z.array(z.string()),
  graph_build_cost_usd: z.number().nullable(),
  arms: z.array(efficiencyRowSchema),
});
export type Efficiency = z.infer<typeof efficiencySchema>;

// Parsed at module load: a malformed committed file should fail the build, not render a half-empty page.
export const SUMMARY: Summary = summarySchema.parse(rawSummary);
export const PARITY: ParityRecord = parityRecordSchema.parse(rawParity);
export const LOADTEST: Loadtest = loadtestSchema.parse(rawLoadtest);
export const EFFICIENCY: Efficiency = efficiencySchema.parse(rawAnalysis.efficiency);

export type ArmGroup = "system" | "baseline" | "bound" | "ablation";

type ArmMeta = { name: string; group: ArmGroup; detail: string };

/** Display names for the arm ids in `summary.json`, as defined in PREREGISTRATION.md. */
export const ARM_META: Record<string, ArmMeta> = {
  hydragraph: { name: "HydraDB + SelfGraph", group: "system", detail: "Corroborate. Graph retrieval with finding aggregation and abstention." },
  hybrid_rerank: { name: "Hybrid + reranker", group: "baseline", detail: "bge-reranker-v2-m3 on top of hybrid. The preregistered primary baseline." },
  hybrid: { name: "Hybrid", group: "baseline", detail: "Reciprocal rank fusion of BM25 and dense." },
  hipporag2: { name: "HippoRAG 2", group: "baseline", detail: "Retrieval only, same extracted facts as Corroborate." },
  dense: { name: "Dense", group: "baseline", detail: "Qwen3-Embedding-0.6B." },
  bm25: { name: "BM25", group: "baseline", detail: "Lexical retrieval." },
  oracle: { name: "Oracle evidence", group: "bound", detail: "Each question is handed its relevant studies. A ceiling." },
  closed_book: { name: "Closed-book", group: "bound", detail: "No retrieval. What the reader knows on its own." },
  hydragraph_memory: { name: "Graph, memory variant", group: "ablation", detail: "HydraDB + SelfGraph run through the memory path." },
  hydragraph_abstention_off: { name: "Graph, abstention off", group: "ablation", detail: "Never returns insufficient data." },
  hydragraph_aggregation_off: { name: "Graph, aggregation off", group: "ablation", detail: "Findings are not aggregated before reading." },
  hydragraph_traversal_off: { name: "Graph, traversal off", group: "ablation", detail: "Vector seeds only, no edge walk." },
  hydragraph_vector_seed_off: { name: "Graph, vector seed off", group: "ablation", detail: "Edge walk without vector seeding." },
};

export function armMeta(id: string): ArmMeta {
  return ARM_META[id] ?? { name: id, group: "ablation", detail: "" };
}

export type ArmRow = {
  id: string;
  meta: ArmMeta;
  accuracy: number;
  accuracySd: number;
  macroF1: number | null;
  studyRecall: number | null;
  costPerQuestion: number | null;
  latencyP50: number | null;
  runs: number;
};

/** Arms of one group, best accuracy first. Arms without a measured accuracy are left out, not shown as zero. */
export function armRows(summary: Summary, group: ArmGroup): ArmRow[] {
  const rows: ArmRow[] = [];
  for (const [id, arm] of Object.entries(summary.arms)) {
    const meta = armMeta(id);
    if (meta.group !== group || arm.accuracy.mean === null) continue;
    rows.push({
      id,
      meta,
      accuracy: arm.accuracy.mean,
      accuracySd: arm.accuracy.sd ?? 0,
      macroF1: arm.macro_f1.mean,
      studyRecall: arm.study_recall.mean,
      costPerQuestion: arm.cost_per_question.mean,
      latencyP50: arm.latency_ms.p50,
      runs: arm.runs,
    });
  }
  return rows.sort((a, b) => b.accuracy - a.accuracy);
}

export function primaryComparison(summary: Summary): Comparison {
  const found = summary.comparisons.find((c) => c.family === "primary" && c.subset === "all");
  if (!found) throw new Error("summary.json has no primary comparison");
  return found;
}

/** Comparisons on all questions, primary first, then by effect size. */
export function overallComparisons(summary: Summary): Comparison[] {
  return summary.comparisons
    .filter((c) => c.subset === "all")
    .sort((a, b) => (a.family === b.family ? b.delta - a.delta : a.family === "primary" ? -1 : 1));
}

export function subsetComparisons(summary: Summary, arm: string): Comparison[] {
  return summary.comparisons.filter((c) => c.arm === arm && c.subset !== "all");
}

/** A proportion as a percentage, e.g. 0.5669 -> "56.7%". */
export function pct(value: number, digits = 1): string {
  return `${(value * 100).toFixed(digits)}%`;
}

/** A signed difference in proportions, e.g. -0.0317 -> "−0.032"; uses a true minus sign. */
export function signed(value: number, digits = 3): string {
  const fixed = Math.abs(value).toFixed(digits);
  if (Number(fixed) === 0) return `±${fixed}`;
  return `${value < 0 ? "−" : "+"}${fixed}`;
}

export function formatP(p: number): string {
  if (p < 0.001) return "< 0.001";
  return p.toFixed(p < 0.01 ? 3 : 2);
}

export function formatMs(ms: number): string {
  return ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(ms < 10_000 ? 2 : 1)} s`;
}

export function formatUsd(usd: number): string {
  return `$${usd.toFixed(4)}`;
}
