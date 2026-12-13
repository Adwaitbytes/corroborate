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
