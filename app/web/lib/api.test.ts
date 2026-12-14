import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, checkClaim, fetchParity } from "./api";

const idleReport = {
  status: "idle",
  total: 0,
  completed: 0,
  retrieval_matches: 0,
  verdict_matches: 0,
  both_match: 0,
  errors: 0,
  missing_from_baseline: 0,
  mismatches: [],
  baseline_file: "run1.jsonl",
  retriever: "hydragraph",
  started_at: null,
  finished_at: null,
  duration_ms: null,
  failure: null,
};

type FetchArgs = [input: RequestInfo | URL, init?: RequestInit];

// Each attempt's deadline is a controller the test fires, so no test waits on a real timer.
let deadlines: AbortController[];
const fetchMock = vi.fn<(...args: FetchArgs) => Promise<Response>>();

function rejectOnAbort(signal: AbortSignal | null | undefined, reject: (reason: unknown) => void) {
  signal?.addEventListener("abort", () => reject(signal.reason));
}

function stallBeforeHeaders(...[, init]: FetchArgs): Promise<Response> {
  return new Promise((_, reject) => rejectOnAbort(init?.signal, reject));
}

function stallInBody(...[, init]: FetchArgs): Promise<Response> {
  const body = new ReadableStream({
    start(controller) {
      rejectOnAbort(init?.signal, (reason) => controller.error(reason));
    },
  });
  return Promise.resolve(new Response(body, { status: 200, headers: { "Content-Type": "application/json" } }));
}

function answer(): Promise<Response> {
  return Promise.resolve(Response.json(idleReport));
}

async function passDeadline(attempt: number) {
  await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(attempt));
  deadlines[attempt - 1].abort(new DOMException("deadline passed", "TimeoutError"));
}

beforeEach(() => {
  deadlines = [];
  vi.spyOn(AbortSignal, "timeout").mockImplementation(() => {
    const deadline = new AbortController();
    deadlines.push(deadline);
    return deadline.signal;
  });
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("a call that stalls", () => {
  it("is retried once when no headers arrive", async () => {
    fetchMock.mockImplementationOnce(stallBeforeHeaders).mockImplementationOnce(answer);
    const pending = fetchParity(false);
    await passDeadline(1);
    await expect(pending).resolves.toMatchObject({ status: "idle", retriever: "hydragraph" });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("is retried once when the body stops arriving", async () => {
    fetchMock.mockImplementationOnce(stallInBody).mockImplementationOnce(answer);
    const pending = fetchParity(false);
    await passDeadline(1);
    await expect(pending).resolves.toMatchObject({ status: "idle" });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("fails as a network error when the retry stalls too", async () => {
    fetchMock.mockImplementation(stallBeforeHeaders);
    const pending = fetchParity(false);
    await passDeadline(1);
    await passDeadline(2);
    await expect(pending).rejects.toSatisfy((error) => error instanceof ApiError && error.kind === "network");
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("is not retried when the caller aborts it", async () => {
    fetchMock.mockImplementation(stallBeforeHeaders);
    const caller = new AbortController();
    const pending = fetchParity(false, caller.signal);
    await vi.waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    caller.abort();
    await expect(pending).rejects.toMatchObject({ name: "AbortError" });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});

describe("a call that is answered", () => {
  it("is not retried when the answer is an error", async () => {
    fetchMock.mockResolvedValue(Response.json({ error: "rate_limited", detail: "Slow down." }, { status: 429 }));
    await expect(checkClaim("Aspirin lowers stroke risk", null)).rejects.toMatchObject({
      kind: "rate_limited",
      message: "Slow down.",
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("sends the claim and the cutoff date", async () => {
    fetchMock.mockResolvedValue(Response.json({ error: "server", detail: "x" }, { status: 500 }));
    await expect(checkClaim("Aspirin lowers stroke risk", "2006-12-31")).rejects.toBeInstanceOf(ApiError);
    const [url, init] = fetchMock.mock.calls[0];
    expect(String(url)).toMatch(/\/api\/check$/);
    expect(JSON.parse(String(init?.body))).toEqual({ claim: "Aspirin lowers stroke risk", as_of: "2006-12-31" });
  });
});
