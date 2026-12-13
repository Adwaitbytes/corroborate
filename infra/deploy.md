# Deploying Corroborate

Author: Adwait Keshari. Nothing here has been deployed and no accounts have been created. These are the steps to follow once the graph retriever and the scored results exist.

## Topology

```
Vercel (app/web, static)  ──HTTPS──▶  Fly.io app "corroborate-api" (FastAPI, app/api/Dockerfile)
                                              │ private network (*.internal)
                                              ▼
                                      Fly.io app "corroborate-hydradb"
                                      (ghcr.io/hydra-db/hydradb:0.5.0 + volume)
```

The API is stateless apart from an in-process rate limiter. It runs as a single machine, so the limiter is exact. HydraDB holds the evidence graph and needs a persistent volume. It is never exposed publicly.

Render works the same way: a private service for HydraDB with a disk, and a web service for the API built from `app/api/Dockerfile` with the repository root as the build context. The Fly.io steps are below.

## What Adwait must provide

| Item | Where it goes |
|---|---|
| Fly.io account and `fly auth login` (a card is required for volumes) | local CLI |
| Vercel account linked to `Adwaitbytes/corroborate` | Vercel dashboard |
| `ANTHROPIC_API_KEY` for the reader. Use a dedicated key with a spend limit. | `fly secrets set` on `corroborate-api` only |
| Final web origin, e.g. `https://corroborate.vercel.app` or a custom domain | `CORROBORATE_WEB_ORIGINS` in `app/api/fly.toml` |
| Region choice (default `iad`) | both `fly.toml` files |

## Before the first deploy

1. The graph stream must ship `bench.graph.retriever:build_retriever()` (returns a `bench.types.Retriever` named `hydragraph`) and the harness stream must ship `bench.reader:build_reader()` (an object with `read(question, retrieval)` that returns `bench.types.Prediction`). If they use other names, set `CORROBORATE_RETRIEVER` and `CORROBORATE_READER` to `module:callable`.
2. If either adds dependencies to `bench/pyproject.toml`, re-lock the API: `cd app/api && uv lock`.
3. Commit `results/hydragraph/run1.jsonl` from the scored run. `/api/parity` stays off until it exists.
4. Write the real numbers to `app/web/public/results.json`, using the schema in `app/web/lib/results.ts`. Until then `/benchmark` shows "Results pending".
5. Write the LLM cache the reader uses into the image or the volume. Parity then replays offline and costs nothing.

## 1. HydraDB

```bash
fly apps create corroborate-hydradb
fly volumes create hydradb_data --app corroborate-hydradb --region iad --size 3
fly deploy --app corroborate-hydradb --image ghcr.io/hydra-db/hydradb:0.5.0 --vm-memory 2048 --no-public-ips
```

Mount the volume at HydraDB's data path and set the port in a `fly.toml` for this app. Take both from `infra/` in the graph stream, which owns the HydraDB configuration. Then load the graph once from a machine that has the extracted facts:

```bash
fly proxy 7001:<hydradb-port> --app corroborate-hydradb   # tunnel for the bulk load
<graph stream's load command, pointed at localhost:7001>
```

## 2. API

```bash
fly apps create corroborate-api
fly secrets set --app corroborate-api ANTHROPIC_API_KEY=... \
  HYDRADB_URL=http://corroborate-hydradb.internal:<hydradb-port>   # variable name: whatever build_retriever reads
fly deploy --config app/api/fly.toml --dockerfile app/api/Dockerfile   # from the repository root
curl https://corroborate-api.fly.dev/api/health
# expect {"status":"ok","retriever":"hydragraph","reader":true,"parity":true}
```

The image downloads MedEvidence at the preregistered revision and fails the build if the checksum differs. It runs as a non-root user and serves on port 8000.

## 3. Web (Vercel)

1. Import the repository. Set the root directory to `app/web`. The framework is Next.js and the package manager is pnpm.
2. Set the environment variable `NEXT_PUBLIC_API_URL=https://corroborate-api.fly.dev` for Production and Preview.
3. Deploy. Put the resulting origin in `CORROBORATE_WEB_ORIGINS` (comma-separated, so Preview origins can be added) and run `fly deploy` on the API again.

## 4. Verify

```bash
curl -s -X POST https://corroborate-api.fly.dev/api/check -H 'content-type: application/json' \
  -d '{"claim":"Is total polyp detection higher, lower, or the same when comparing chromoscopy to conventional endoscopy?"}'
curl -s https://corroborate-api.fly.dev/api/parity            # starts the replay; poll until status is "done"
fly secrets set --app corroborate-api CORROBORATE_RATE_LIMIT=1000   # only while load testing
uv run app/loadtest/loadtest.py --base-url https://corroborate-api.fly.dev   # writes results/loadtest.json
fly secrets unset --app corroborate-api CORROBORATE_RATE_LIMIT
```

Load-test the real stack only. Each `/api/check` that misses the cache is a paid reader call, so 300 requests cost about 300 times the per-question cost shown on `/benchmark`.

## Configuration reference (API)

| Variable | Default | Meaning |
|---|---|---|
| `CORROBORATE_WEB_ORIGINS` | `http://localhost:3000` | CORS allow-list, comma-separated |
| `CORROBORATE_RATE_LIMIT` / `_WINDOW_S` | `30` / `60` | Requests per client IP per window, applied to `/api/check` and `/api/parity` |
| `CORROBORATE_TRUST_PROXY` | `0` (`1` in the image) | Take the client IP from `X-Forwarded-For`. Enable only behind a proxy you control. |
| `CORROBORATE_RETRIEVER` | `bench.graph.retriever:build_retriever` | Retriever factory |
| `CORROBORATE_READER` | `bench.reader:build_reader` | Reader factory |
| `CORROBORATE_DATASET` | `data/raw/medEvidence.csv` | Questions used for parity |
| `CORROBORATE_PARITY_BASELINE` | `results/hydragraph/run1.jsonl` | Committed results that parity compares against |
