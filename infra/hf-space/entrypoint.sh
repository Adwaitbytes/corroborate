#!/bin/bash
# Boots HydraDB, rebuilds the evidence graph (the Space disk is not persistent), then serves the API.
# While the graph loads, loading.py answers on the app port with 503 {"status":"loading"}.
set -euo pipefail

log() { printf '%s corroborate-entrypoint %s\n' "$(date -u +%FT%TZ)" "$*" >&2; }

python /srv/loading.py &
loading_pid=$!

# HydraDB never leaves the container, so a fresh random token per boot is enough; graph-node reads
# it from a file, and bench reads HYDRADB_TOKEN.
HYDRADB_TOKEN=$(python -c 'import secrets; print(secrets.token_urlsafe(32))')
export HYDRADB_TOKEN
(umask 077 && printf '%s' "$HYDRADB_TOKEN" > "$GRAPH_AUTH_TOKEN_FILE")

/usr/local/bin/graph-node &
graph_pid=$!

log "waiting for HydraDB /readyz"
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

# The load is resumable, so a transient failure is retried rather than ending the boot.
for attempt in 1 2 3; do
    log "loading the evidence graph (attempt $attempt)"
    if python -m bench.graph.load; then
        loaded=1
        break
    fi
    loaded=0
    sleep 5
done
if [ "$loaded" != 1 ]; then
    log "graph load failed three times"
    exit 1
fi

kill "$loading_pid"
wait "$loading_pid" || true

log "starting the API on ${HOST}:${PORT}"
python -m corroborate_api &
api_pid=$!

# Either process exiting ends the container, so the Space restarts instead of serving half a stack.
set +e
wait -n "$graph_pid" "$api_pid"
status=$?
log "a process exited with status $status; stopping"
kill "$graph_pid" "$api_pid" 2>/dev/null
exit "$status"
