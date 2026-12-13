import { z } from "zod";

/**
 * Shape of `public/results.json`, written by the benchmark runner (`bench/`) after the scored run.
 * Until then the file holds `{ "status": "pending" }` and the page says so instead of showing numbers.
 */
const armSchema = z.object({
  id: z.string(),
  name: z.string(),
  role: z.enum(["primary", "baseline", "ceiling", "control", "ablation"]),
  accuracy_mean: z.number().min(0).max(1),
  accuracy_sd: z.number().min(0),
  macro_f1: z.number().min(0).max(1).nullable(),
  recall: z.number().min(0).max(1).nullable(),
  cost_per_question_usd: z.number().min(0).nullable(),
  latency_p50_ms: z.number().min(0).nullable(),
});
export type Arm = z.infer<typeof armSchema>;

const hypothesisSchema = z.object({
  id: z.string(),
  statement: z.string(),
  result: z.enum(["supported", "not supported"]),
  difference: z.number(),
  ci_low: z.number(),
  ci_high: z.number(),
  p_value: z.number().min(0).max(1),
});
export type Hypothesis = z.infer<typeof hypothesisSchema>;

export const resultsSchema = z.discriminatedUnion("status", [
  z.object({ status: z.literal("pending"), note: z.string().optional() }),
  z.object({
    status: z.literal("final"),
    generated_at: z.string(),
    questions: z.number().int().positive(),
    runs: z.number().int().positive(),
    reader_model: z.string(),
    arms: z.array(armSchema).min(1),
    hypotheses: z.array(hypothesisSchema),
  }),
]);
export type Results = z.infer<typeof resultsSchema>;

export type LoadedResults = { kind: "ok"; results: Results } | { kind: "invalid"; issue: string };

export function parseResults(raw: unknown): LoadedResults {
  const parsed = resultsSchema.safeParse(raw);
  if (parsed.success) return { kind: "ok", results: parsed.data };
  return { kind: "invalid", issue: parsed.error.issues[0]?.message ?? "unknown schema error" };
}

/** Arms and hypotheses as frozen in PREREGISTRATION.md, shown while results are pending. */
export const PREREGISTERED_ARMS = [
  { name: "Closed-book", role: "Control", detail: "No retrieval. Shows what the reader knows on its own." },
  { name: "BM25", role: "Baseline", detail: "Lexical retrieval." },
  { name: "Dense retrieval", role: "Baseline", detail: "Qwen3-Embedding-0.6B." },
  { name: "Hybrid", role: "Baseline", detail: "Reciprocal rank fusion of BM25 and dense, cross-fit tuned." },
  { name: "Hybrid + reranker", role: "Primary baseline", detail: "bge-reranker-v2-m3 on top of hybrid." },
  { name: "HippoRAG 2", role: "Baseline", detail: "Retrieval only, same extracted facts as Corroborate." },
  { name: "HydraDB + SelfGraph", role: "Primary system", detail: "Corroborate. Graph retrieval with finding aggregation and abstention." },
  { name: "Oracle evidence", role: "Ceiling", detail: "Each question is handed its relevant studies." },
] as const;

export const PREREGISTERED_HYPOTHESES = [
  { id: "H1", statement: "Corroborate's accuracy is higher than hybrid + reranker on all 284 questions." },
  { id: "H2", statement: "The margin is larger on the 155 questions with two or more relevant studies than on the 129 single-study questions." },
  { id: "H3", statement: "Corroborate recalls more of the relevant studies at the same context budget." },
] as const;
