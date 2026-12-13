# Corroborate app

- `api/`: FastAPI service. `POST /api/check`, `GET /api/parity`, `GET /api/health`. It wraps an injected `bench.types.Retriever` (production: the HydraDB graph retriever) and a reader.
- `web/`: Next.js UI. See `web/README.md`.
- `loadtest/`: 300 requests at concurrency 20 against `/api/check`. Writes `results/loadtest.json`.

## Run locally

```bash
# API on :8000. It reports "degraded" until bench.graph.retriever and bench.reader exist.
cd app/api && uv sync && uv run python -m corroborate_api
uv run pytest && uv run pyright && uv run ruff check .

# Web on :3000
cd app/web && pnpm install && pnpm dev
pnpm lint && pnpm build

# Load test against a running API, with CORROBORATE_RATE_LIMIT=1000 set on the API
uv run app/loadtest/loadtest.py --base-url http://localhost:8000
```

The graph path is read from `Evidence.path`, with elements written as `kind:label`. The kinds are `intervention`, `comparator`, `outcome`, `study` and `finding`. A `finding` label containing `higher`, `lower`, `no difference` or `uncertain effect` sets the study's effect in the tally. Any other element is shown as a plain node.

Deployment: `infra/deploy.md`.
