# Hosting the Corroborate backend on Vercel: decision

Author: Adwait Keshari. Written 14 Dec 2026, 23:45 IST, before the first Vercel deploy. Evidence is
quoted from the Vercel plugin skills (`vercel-functions`, `daemons`, `vercel-services`,
`vercel-sandbox`, plugin 0.56.0) and the live docs pages they link to.

## Decision

**One Vercel Function on the Container Runtime (Beta), in its own project `corroborate-api`.**
The image is the single-container design from `infra/hf-space` with one change: the evidence graph
is loaded into HydraDB **while the image builds** and its SlateDB data directory is baked into the
image. Each instance boots `graph-node` on 127.0.0.1 with a fresh random 43-character token, waits
for `/readyz`, then starts FastAPI. No graph load happens at request time, so a cold start is
`graph-node` opening its data plus the Python imports, not the 90 s load.

Added after the first deploys: the retriever listed every treatment, outcome and study entity at
start-up, about 190 paged graph queries that took 21 s of a 24 s cold start on Vercel (logged by
`build_services`). The same build step that loads the graph now records those lists
(`app/api/src/corroborate_api/graph_snapshot.py`), and each instance reads them from a 33 MB file.
Retrieval is unchanged: 40 of 40 sampled questions retrieved identically against the local graph,
and `/api/parity` replays all 284 on the deployment.

- Function CPU: Performance (4 GB / 2 vCPU), set on the project, because the query embedder
  (Qwen3-Embedding-0.6B) loads on the first free-text claim.
- Keep-warm: a Vercel cron hits `/api/health` every 2 minutes so one instance stays up.
- Region: `iad1` (cheapest rate, next to the Anthropic API).
- Web: `NEXT_PUBLIC_API_URL` on the `corroborate` project points at the backend; CORS allows
  `https://corroborate.vercel.app` only.

## Why not the others

| Candidate | Verdict | Evidence |
|---|---|---|
| (a) Python function that spawns `graph-node` from `/tmp` | Rejected | Possible on paper ("Python gets a **500 MB** standard bundle limit … and supports large functions"), but the Python runtime is not the Ubuntu 24.04 that `graph-node` links against (`libgraphblas.so.7`, glibc). Hand-bundling `.so` files is the fragile part the container runtime removes. |
| (b) Daemon for HydraDB + function for the API | Impossible | "Daemons **cannot receive inbound traffic**." and "Services can't bind to daemons, and a daemon can't bind to another daemon." Also "Production only during the beta". |
| (c) Container image as a Function | **Chosen** | "Vercel Functions run **OCI-compatible container images**. This is first-class Docker support: bring a Dockerfile, get an autoscaling function with scale-to-zero and Active CPU pricing." Status: "Container Runtime is available in Beta on all plans". |
| Vercel Sandbox running the image | Fallback only | "Max timeout: 24 hours (Pro/Enterprise)", so it would need a restart job and a proxy that follows the session URL. More moving parts than (c). |

## Facts that shape the design

- **Writable, instance-local disk.** "Files that your app writes belong to one instance and don't
  persist after that instance stops." The graph is read-only at query time, so baking it in is
  enough; the LLM cache that live claims write to is per instance.
- **Port.** "The default port is `80`, and it can be overridden by setting the `PORT` environment
  variable in the project settings." The image runs as uid 1000, so it listens on 8080 and the
  project sets `PORT=8080`.
- **Scale to zero.** "Functions not receiving any traffic for 5 minutes in production … will
  automatically scale down." with "a `SIGTERM` signal with a 30 seconds grace period". Hence the
  2-minute cron and a `SIGTERM` trap that stops both processes.
- **Instances pause between requests.** "After all requests complete, the instance is paused, and
  no CPU or memory charges apply until the next invocation." A background thread (the `/api/parity`
  replay) only advances while a request is in flight, so `/api/parity` gains a bounded `wait`
  parameter that holds the request open until the replay finishes.
- **Memory.** "Pro / Enterprise | 2 GB / 1 vCPU | 4 GB / 2 vCPU"; with Fluid compute it is set on
  the project, not in `vercel.json`.
- **Image limits.** VCR: "Compressed image layer 2 GB", "Total image size 15 GB",
  "Entries per image 2,000,000". The largest layer is the 1.2 GB embedding model.
- **Upload limit.** "the maximum size of the source files that can be uploaded is limited to …
  1 GB for Pro." The staged context is 0.36 GB: the embedding cache (217 MB) and the LLM cache cut
  to run 1 (130 MB), the only run the product reader replays.
- **Build.** 45 minutes per deployment; the image builds remotely on Vercel, so the laptop never
  runs a Docker build.

## Cost on the Pro plan (iad1)

Rates: Active CPU $0.128 per hour, Provisioned Memory $0.0106 per GB-hour, invocations $0.60 per
million, VCR storage $0.10 per GB. Memory is billed only while a request is in flight.

| Item | Estimate for 3 days |
|---|---|
| Keep-warm cron, 2,160 pings at ~20 ms on 4 GB | < $0.01 |
| 1,000 judge checks at ~1 s CPU and ~3 s in flight | ~$0.05 CPU + ~$0.01 memory |
| Load test (300 cached checks) and parity (284 cached checks) | < $0.05 |
| VCR storage, ~4 GB image, a few revisions | ~$1.00 (per month, prorated) |
| Anthropic reader on cache misses | capped at $3.00 headroom per instance (see risks) |

Nothing here approaches $5 unless the reader spend is abused.

## Risks

1. **Spend cap is per instance.** `CORROBORATE_SPEND_CAP_USD` is enforced in-process from the
   shipped LLM cache, so every new instance starts with $3.00 of headroom. Mitigations: the
   per-IP rate limit (30 per minute), and a spend limit on the Anthropic key in the Anthropic
   console, which only Adwait can set.
2. **Parity and rate-limit state are per instance.** Fine at hackathon traffic.
3. **Beta product.** Container Runtime is Beta; if it misbehaves the Sandbox fallback above is
   the next step. Seen after deploy: some requests stalled on the platform without reaching the
   API (`infra/deploy.md`, "Measured"), so the web client gives each call a 30 s deadline and one
   retry.
