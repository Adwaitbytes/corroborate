#!/bin/bash
# Runs once during the image build: loads the evidence graph into a throwaway graph-node, restarts it
# to prove the data survives a reopen, records the retriever's start-up snapshot from that graph, and
# leaves the SlateDB directory and the snapshot for the runtime stage.
set -euo pipefail

log() { printf '%s build-graph %s\n' "$(date -u +%FT%TZ)" "$*" >&2; }

# Build-only token: it never leaves this RUN step, and every running instance makes its own.
HYDRADB_TOKEN=$(python -c 'import secrets; print(secrets.token_urlsafe(32))')
export HYDRADB_TOKEN
mkdir -p "$(dirname "$GRAPH_AUTH_TOKEN_FILE")" "$LOCAL_PATH"
(umask 077 && printf '%s' "$HYDRADB_TOKEN" > "$GRAPH_AUTH_TOKEN_FILE")

node_pid=""

start_node() {
    /usr/local/bin/graph-node &
    node_pid=$!
    python - <<'EOF'
import sys, time, urllib.request
deadline = time.monotonic() + 180
while time.monotonic() < deadline:
    try:
        if urllib.request.urlopen("http://127.0.0.1:9090/readyz", timeout=3).status == 200:
            sys.exit(0)
    except OSError:
        pass
    time.sleep(1)
sys.exit("HydraDB did not become ready within 180 s")
EOF
}

stop_node() {
    kill -TERM "$node_pid"
    # graph-node exits non-zero on SIGTERM; only its having exited matters here.
    wait "$node_pid" || true
}

log "loading the evidence graph"
start_node
python -m bench.graph.load
stop_node

log "verifying the graph after a restart"
start_node
python /srv/build/verify_graph.py
log "recording the retriever's start-up listings"
python -m corroborate_api.graph_snapshot "$CORROBORATE_GRAPH_SNAPSHOT"
stop_node

rm -f "$GRAPH_AUTH_TOKEN_FILE"
du -sh "$LOCAL_PATH" >&2
log "done"
