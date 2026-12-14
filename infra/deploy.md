# Deploying Corroborate

Author: Adwait Keshari. This is what is live as of 15 Dec 2026. Why Vercel's Container Runtime and
not a daemon, a sandbox or a Python function: [`infra/vercel/DECISION.md`](vercel/DECISION.md).

## What is live

| Piece | URL | Vercel project |
|---|---|---|
| Web (Next.js, `app/web`) | https://corroborate.vercel.app | `corroborate` |
| API (FastAPI + HydraDB, one container) | https://corroborate-backend.vercel.app (alias https://corroborate-api-pi.vercel.app) | `corroborate-api` |

Both projects are in the `adwaitbytes-projects` team, region `iad1`.

```
browser ──HTTPS──▶ corroborate.vercel.app (static Next.js)
   │
   └─HTTPS (CORS)──▶ corroborate-backend.vercel.app
                      one Vercel Function, Container Runtime (Beta), Performance CPU (4 GB / 2 vCPU)
                      ┌────────────────────────────────────────────────────────────────┐
                      │ corroborate-entrypoint                                         │
                      │   graph-node (HydraDB 0.5.0) on 127.0.0.1:7687, random token   │
                      │     data: SlateDB directory baked in at build time             │
                      │   uvicorn corroborate_api on :8080 ──bolt──▶ graph-node        │
                      │     reader: claude-haiku-5-5, cache-first (run 1 shipped)      │
                      └────────────────────────────────────────────────────────────────┘
```

Every instance runs its own HydraDB. The graph (329 studies, 4,606 findings, 16,441 synonym edges in
SelfGraph namespace `medevidence-v1`) is loaded while the image builds, then the node is restarted and
every study is checked against the extracted facts (`verify_graph.py`); the build fails on any gap.
At run time the graph is read-only, so instances need no shared storage. HydraDB listens on loopback
only and its token is generated per instance at start-up; it is never reachable from outside.

The same build step records the retriever's start-up listings (every treatment, outcome and study
entity) into `/srv/snapshot/graph-startup.npz`, so an instance does not page through the graph before
it can answer; that listing was 21 s of a 24 s cold start. Retrieval itself still queries HydraDB.

## Files

| File | Role |
|---|---|
| `infra/vercel/Dockerfile` | Staged as `Dockerfile.vercel`, which selects Vercel's container build. Stages: dependencies and the embedding model, graph load, runtime. |
| `infra/vercel/build-graph.sh` | Build step: start a throwaway `graph-node`, run `bench.graph.load`, restart, verify, record the start-up snapshot. |
| `app/api/src/corroborate_api/graph_snapshot.py` | Writes the start-up snapshot at build time; the production retriever factory reads it. |
| `infra/vercel/verify_graph.py` | Fails the build unless every study and its findings are in the graph after a restart. |
| `infra/vercel/entrypoint.sh` | Per instance: token, `graph-node`, wait for `/readyz`, then the API; `SIGTERM` stops both. |
| `infra/vercel/vercel.json` | Region `iad1`; a cron hits `/api/health` every 2 minutes. |
| `infra/vercel/deploy.py` | Stages the build context outside the repo, configures the project and deploys. |

## Deploy the API

```bash
bench/.venv/bin/python infra/vercel/deploy.py --context ~/corroborate-api-context
```

The script (run on bench's interpreter, so the spend cap uses bench's own cost accounting):

1. Stages the context outside the repository: sources, MedEvidence, the extracted facts, the tuned
   thresholds, the scored run that parity compares against, and `bench/.cache` as `cache/` (the Vercel
   CLI never uploads directories named `.cache`). SQLite caches are copied with the online backup API;
   the LLM cache keeps run 1 only, the run the product reader replays. About 0.36 GB.
2. Links the directory to `corroborate-api` and sets the project to the `container` framework preset
   with Performance CPU.
3. Sets the production variables below. `ANTHROPIC_API_KEY` comes from `.env` over stdin and is stored
   as a sensitive variable; nothing is printed.
4. Runs `vercel deploy --prod`. The image builds remotely on Vercel (about 10 minutes, most of it the
   graph load and the image push); the laptop never runs Docker.

Flags: `--skip-env` leaves project variables alone, `--refresh-caches` re-snapshots the caches,
`--dry-run` stages only, `--runtime-env KEY=VALUE` sets a variable for that deployment only.

## Production variables (`corroborate-api`)

| Variable | Value | Why |
|---|---|---|
| `ANTHROPIC_API_KEY` | sensitive | Reader calls on cache misses |
| `CORROBORATE_SPEND_CAP_USD` | `8.45` | Cost already recorded in the shipped LLM cache ($5.45) plus $3.00 |
| `CORROBORATE_WEB_ORIGINS` | `https://corroborate.vercel.app` | CORS allow-list |
| `PORT` | `8080` | The container runs as uid 1000, so it cannot bind port 80 |

Set in the image: `CORROBORATE_TRUST_PROXY=1` (Vercel's edge sets `X-Forwarded-For`),
`CORROBORATE_RETRIEVER=corroborate_api.graph_snapshot:build_retriever` with
`CORROBORATE_GRAPH_SNAPSHOT=/srv/snapshot/graph-startup.npz`, `CORROBORATE_DATASET`,
`CORROBORATE_PARITY_BASELINE=/srv/results/hydragraph/run1.jsonl`, `HF_HUB_OFFLINE=1` (the embedding
model is baked in), `RUST_LOG=error`.

The web project has one variable, `NEXT_PUBLIC_API_URL=https://corroborate-backend.vercel.app`
(Production). It is read at build time, so changing it needs a web redeploy:

```bash
cd app/web && vercel deploy --prod --scope adwaitbytes-projects
```

## Verify

```bash
API=https://corroborate-backend.vercel.app
curl -s $API/api/health
# {"status":"ok","retriever":"hydragraph","reader":true,"parity":true}
curl -s -X POST $API/api/check -H 'content-type: application/json' \
  -d '{"claim":"Is total polyp detection higher, lower, or the same when comparing chromoscopy to conventional endoscopy?"}'
curl -s "$API/api/parity?wait=280"   # starts the replay and holds the request until it ends
```

An instance is paused whenever no request is open, so the parity replay only advances while a request
is in flight. `wait` (seconds, at most 280) holds the request until the replay finishes; the web page's
poll sends `wait=5`. The parity state lives in one instance, so poll the same deployment.

## Load test

The rate limit is 30 checks per minute per client IP. To raise it for the test window only, deploy
once with a deployment-scoped override, test, then promote the previous deployment back:

```bash
bench/.venv/bin/python infra/vercel/deploy.py --context ~/corroborate-api-context --skip-env \
  --runtime-env CORROBORATE_RATE_LIMIT=1000
uv run app/loadtest/loadtest.py --base-url https://corroborate-backend.vercel.app   # results/loadtest.json
vercel promote <previous deployment URL> --scope adwaitbytes-projects
```

The project's variables never change, so promotion restores the normal limit at once. The load test
uses exact benchmark questions, which replay from the shipped cache and cost nothing at Anthropic.

## Measured (15 Dec 2026)

From a client in India (Vercel edge `bom1`) to the API in `iad1`, deployment `corroborate-p6be5ahae`.

| What | Result |
|---|---|
| New instance: HydraDB ready | 0.30 to 0.32 s |
| New instance: API services built | 3.9 to 5.1 s (retriever 1.3 to 1.8 s, reader 2.4 to 2.9 s, parity 0.3 to 0.4 s); 23.5 to 24.3 s before the start-up snapshot |
| `GET /api/health` | 0.69 to 1.17 s round trip |
| `POST /api/check`, benchmark question | 2.36 s round trip, 941 ms inside the API; 25 in a row: p50 0.52 s, max 1.35 s |
| `POST /api/check`, free-text claim | 17.3 s on a new instance (embedding model load and one Haiku call, $0.0023); 3.7 to 4.5 s warm |
| `GET /api/parity?wait=280` | 284 of 284 match on retrieval, verdict and both, 0 errors, replay 74.9 s: `results/parity.json` |
| Load test, 300 checks at concurrency 20 | First run on a fresh deployment: 260 ok, 40 failed (below). Rerun: 300 ok, p50 485 ms, p95 633 ms, p99 764 ms, max 793 ms, 7.4 s in all: `results/loadtest.json` |

**Stalled requests.** In the first load test, two batches of 20 requests stalled on the platform: one
ended in 20 connection errors, the other hung until the 120 s client timeout. None of the 40 is in
Vercel's request log, which holds the other 260 (all 200), so they never reached the API, and a health
check sent during the second stall was answered. Four later runs at the same load answered all 1,200.
The same stall was seen twice before the load test (a health check that hung 60 s, a browser preflight
that waited about 75 s) and could not be reproduced on demand. The cause is inside the Container
Runtime (Beta) and unknown, so the web app gives every call a 30 s deadline and retries it once
(`app/web/lib/api.ts`); a stalled call costs a reader about 30 s instead of hanging.

## Operations

- Logs: `vercel logs --scope adwaitbytes-projects` from the linked context directory. Container
  output is broadcast to every request in flight on the instance, so a line's request id is not
  necessarily the request that caused it.
- Roll back: `vercel promote <deployment URL>` or `vercel rollback`. A rollback turns off automatic
  promotion of later production deploys until one is promoted by hand.
- Cost and risks: `infra/vercel/DECISION.md`. In short, Vercel costs stay well under $5 for the
  hackathon window; the open risk is reader spend, capped at $3.00 of headroom per instance. Set a
  spend limit on the Anthropic key in the Anthropic console as the hard stop.

## Configuration reference (API)

| Variable | Default | Meaning |
|---|---|---|
| `CORROBORATE_WEB_ORIGINS` | `http://localhost:3000` | CORS allow-list, comma-separated |
| `CORROBORATE_RATE_LIMIT` / `_WINDOW_S` | `30` / `60` | Requests per client IP per window, applied to `/api/check` and `/api/parity` |
| `CORROBORATE_TRUST_PROXY` | `0` (`1` in the image) | Take the client IP from `X-Forwarded-For`. Enable only behind a proxy you control. |
| `CORROBORATE_SPEND_CAP_USD` | `35` (bench default) | Refuse reader calls once the spend recorded in the LLM cache reaches this |
| `CORROBORATE_RETRIEVER` | `bench.graph.retriever:build_retriever` | Retriever factory |
| `CORROBORATE_GRAPH_SNAPSHOT` | unset | Start-up snapshot read by `corroborate_api.graph_snapshot:build_retriever`; unset, that factory lists the graph like the benchmark one |
| `CORROBORATE_READER` | `bench.reader:build_reader` | Reader factory |
| `CORROBORATE_DATASET` | `data/raw/medEvidence.csv` | Questions used for parity |
| `CORROBORATE_PARITY_BASELINE` | `results/hydragraph/run1.jsonl` | Committed results that parity compares against |

## Other targets

`infra/fly.hydradb.toml` and `infra/hf-space/` are earlier deployment targets kept for reference. They
are not deployed.
