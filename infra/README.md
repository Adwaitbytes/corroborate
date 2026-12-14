# HydraDB for corroborate

`make hydra-up` starts `ghcr.io/hydra-db/hydradb:0.5.0` from `docker-compose.yml`, creates a random token in
`infra/.hydradb/auth-token` (git-ignored) and waits for `/readyz`. `make graph-load` then loads the graph.

| Setting | Value |
|---|---|
| Bolt (SelfGraph connects here) | container port `7687`; host `127.0.0.1:${HYDRA_BOLT_PORT:-7687}` |
| HTTP query API | container `8443`; host `${HYDRA_HTTP_PORT:-8443}` |
| Admin (`/readyz`, `/metrics`) | container `9090`; host `${HYDRA_ADMIN_PORT:-19090}` |
| Data directory in the container | `/data` (`CLOUD_PROVIDER=local`, `LOCAL_PATH=/data`); mount the persistent volume here |
| Auth token | `GRAPH_AUTH_TOKEN_FILE` points at a file holding the token (here `/run/secrets/auth-token`) |
| Container user | uid `10001`; `/data` must be writable by it, or the node serves reads only |
| Telemetry | `GRAPH_USAGE_REPORT_ENABLED=false` |

The node reads its token only from a file. On Fly, write the `HYDRADB_TOKEN` secret to a file at start-up (for
example `printf '%s' "$HYDRADB_TOKEN" > /run/secrets/auth-token`) and point `GRAPH_AUTH_TOKEN_FILE` at it; mount
the Fly volume at `/data`. Off localhost, drop `GRAPH_ALLOW_PLAINTEXT` and use TLS (`neo4j+s://`).

Clients (`bench.graph.store`, `bench.graph.retriever:build_retriever`) read `HYDRADB_URL` (default
`bolt://127.0.0.1:7687`) and `HYDRADB_TOKEN` (default: the local token file). Any Bolt username works; the token
is the password. The graph lives in SelfGraph namespace `medevidence-v1`.

## Fly

The live deployment runs HydraDB inside the API container on Vercel (`infra/deploy.md`). Fly is an
alternative that was never deployed.

`infra/fly.hydradb.toml` is a HydraDB app for a two-app Fly topology: Bolt on `7687` over Fly's private
network only (`HYDRADB_URL=bolt://corroborate-hydradb.internal:7687`), volume `hydradb_data` mounted at `/data`,
and an entrypoint that writes the `HYDRADB_TOKEN` secret to the token file. Untested on Fly (nothing is deployed).
One known risk: Fly creates volumes owned by root and the image runs as uid 10001, the same trap as a Compose
named volume (see `oss/FINDINGS.md` #4). If `/readyz` never turns ready and the log says the create-only probe
failed, run a one-off machine as root to `chown -R 10001:10001 /data` and redeploy.

Bulk load through a tunnel: `fly proxy 17687:7687 --app corroborate-hydradb`, then
`HYDRADB_URL=bolt://127.0.0.1:17687 HYDRADB_TOKEN=... make graph-load` (about 90 s; resumable).

## Benchmark arms

`bench.run` registers `hydragraph`, `hydragraph_traversal_off`, `hydragraph_aggregation_off`,
`hydragraph_vector_seed_off`, `hydragraph_abstention_off`, `hydragraph_memory` (same graph in SelfGraph's
in-memory SQLite store) and `hipporag2`. Graph arms read per-fold thresholds from `results/tuning/hydragraph.json`
(written by `make graph-recall`, tuned only on study recall of the other folds). `build_retriever()` uses the
thresholds most folds chose. Both need `data/raw/medEvidence.csv` (or `MEDEVIDENCE_CSV`), the extracted facts in
`results/graph/findings.jsonl` and the Qwen3-Embedding-0.6B model; vectors come from `bench/.cache/embeddings/`.
