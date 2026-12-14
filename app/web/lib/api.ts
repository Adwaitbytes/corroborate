import { z } from "zod";

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/+$/, "");

export const MIN_CLAIM_CHARS = 8;
export const MAX_CLAIM_CHARS = 500;

export const answerSchema = z.enum(["higher", "lower", "no difference", "uncertain effect", "insufficient data"]);
export type Answer = z.infer<typeof answerSchema>;

export const effectSchema = z.enum(["higher", "lower", "no difference", "uncertain effect"]);
export type Effect = z.infer<typeof effectSchema>;

const pathNodeSchema = z.object({
  kind: z.enum(["intervention", "comparator", "outcome", "study", "finding", "node"]),
  label: z.string(),
});
export type PathNode = z.infer<typeof pathNodeSchema>;

const studySchema = z.object({
  id: z.string(),
  title: z.string(),
  date: z.string(),
  quote: z.string(),
  path: z.array(pathNodeSchema),
  effect: effectSchema.nullable(),
  cited: z.boolean(),
});
export type Study = z.infer<typeof studySchema>;

export const checkResponseSchema = z.object({
  verdict: answerSchema,
  abstained: z.boolean(),
  abstain_reason: z.string().nullable(),
  rationale: z.string(),
  tally: z.object({
    studies: z.number().int(),
    cited: z.number().int(),
    by_effect: z.record(effectSchema, z.number().int()),
    unreported: z.number().int(),
  }),
  studies: z.array(studySchema),
  notes: z.array(z.string()),
  retriever: z.string(),
  as_of: z.string().nullable(),
  latency_ms: z.number(),
  cost_usd: z.number(),
});
export type CheckResponse = z.infer<typeof checkResponseSchema>;

const errorSchema = z.object({ error: z.string(), detail: z.string() });

const mismatchSchema = z.object({
  question_id: z.string(),
  retrieval_match: z.boolean(),
  verdict_match: z.boolean(),
  error: z.string().nullable(),
});

export const parityResponseSchema = z.object({
  status: z.enum(["idle", "running", "done", "failed"]),
  total: z.number().int(),
  completed: z.number().int(),
  retrieval_matches: z.number().int(),
  verdict_matches: z.number().int(),
  both_match: z.number().int(),
  errors: z.number().int(),
  missing_from_baseline: z.number().int(),
  mismatches: z.array(mismatchSchema),
  baseline_file: z.string(),
  retriever: z.string(),
  started_at: z.string().nullable(),
  finished_at: z.string().nullable(),
  duration_ms: z.number().nullable(),
  failure: z.string().nullable(),
});
export type ParityResponse = z.infer<typeof parityResponseSchema>;

export class ApiError extends Error {
  constructor(
    readonly kind: "network" | "unavailable" | "rate_limited" | "invalid_request" | "server" | "malformed",
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, schema: z.ZodType<T>, init: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { ...init, cache: "no-store" });
  } catch (cause) {
    if (cause instanceof DOMException && cause.name === "AbortError") throw cause;
    throw new ApiError("network", "Can't reach the Corroborate API. Check that it is running and try again.");
  }
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const parsed = errorSchema.safeParse(payload);
    const detail = parsed.success ? parsed.data.detail : `The API answered ${response.status}.`;
    if (response.status === 503) throw new ApiError("unavailable", detail);
    if (response.status === 429) throw new ApiError("rate_limited", detail);
    if (response.status === 422) throw new ApiError("invalid_request", detail);
    throw new ApiError("server", detail);
  }
  const parsed = schema.safeParse(payload);
  if (!parsed.success) throw new ApiError("malformed", "The API sent a response this page can't read.");
  return parsed.data;
}

// On Vercel's Container Runtime (Beta) a request can stall on the platform without ever reaching the
// API: in the first load test against a fresh deployment, two batches of 20 requests hung until the
// client gave up, while a health check sent during the stall was answered and three reruns answered all
// 900. So each call gets one retry after a deadline that covers the slowest real answer we measured (a
// free-text claim on a new instance, about 17 s).
const ATTEMPT_TIMEOUT_MS = 30_000;

async function requestWithRetry<T>(path: string, schema: z.ZodType<T>, init: RequestInit): Promise<T> {
  const attempt = async (): Promise<T> => {
    const deadline = AbortSignal.timeout(ATTEMPT_TIMEOUT_MS);
    const signal = init.signal ? AbortSignal.any([init.signal, deadline]) : deadline;
    try {
      return await request(path, schema, { ...init, signal });
    } catch (error) {
      if (deadline.aborted && !init.signal?.aborted) throw new StalledError();
      throw error;
    }
  };
  try {
    return await attempt();
  } catch (error) {
    if (!(error instanceof StalledError)) throw error;
  }
  try {
    return await attempt();
  } catch (error) {
    if (error instanceof StalledError) {
      throw new ApiError("network", "The Corroborate API did not answer in time. Try again in a moment.");
    }
    throw error;
  }
}

class StalledError extends Error {
  constructor() {
    super("request passed its deadline");
    this.name = "StalledError";
  }
}

export function checkClaim(claim: string, asOf: string | null, signal?: AbortSignal): Promise<CheckResponse> {
  return requestWithRetry("/api/check", checkResponseSchema, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(asOf ? { claim, as_of: asOf } : { claim }),
    signal,
  });
}

// The API instance is paused whenever no request is open, so each poll holds the replay open for up
// to this long (the API returns as soon as the run ends).
const PARITY_WAIT_S = 5;

export function fetchParity(rerun: boolean, signal?: AbortSignal): Promise<ParityResponse> {
  const query = new URLSearchParams({ wait: String(PARITY_WAIT_S) });
  if (rerun) query.set("rerun", "true");
  return requestWithRetry(`/api/parity?${query.toString()}`, parityResponseSchema, { method: "GET", signal });
}
