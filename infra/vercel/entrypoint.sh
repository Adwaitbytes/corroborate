#!/bin/bash
# Boots HydraDB from the graph baked into the image, then serves the API on $PORT.
# uvicorn binds the port only after the app (and its HydraDB connection) is built, so Vercel routes no
# request to an instance that cannot answer it.
set -euo pipefail

log() { printf '%s corroborate-entrypoint %s\n' "$(date -u +%FT%TZ)" "$*" >&2; }
booted=$(date +%s%N)

# HydraDB never leaves the instance, so a fresh random token per boot is enough; graph-node reads it
# from a file, and bench reads HYDRADB_TOKEN.
HYDRADB_TOKEN=$(python -c 'import secrets; print(secrets.token_urlsafe(32))')
export HYDRADB_TOKEN
(umask 077 && printf '%s' "$HYDRADB_TOKEN" > "$GRAPH_AUTH_TOKEN_FILE")

# Start-up reads the caches and the graph at random; one sequential pass in the background pulls them
# into the page cache first. The log line shows how long a fresh instance takes to read them.
(
    started=$(date +%s%N)
    find /srv/bench/.cache /srv/snapshot "$LOCAL_PATH" -type f -exec cat {} + > /dev/null 2>&1
    log "pre-read caches and graph in $(( ($(date +%s%N) - started) / 1000000 )) ms"
) &

/usr/local/bin/graph-node &
graph_pid=$!
api_pid=""

# Vercel sends SIGTERM on scale-in with a 30 s grace period; stop both processes cleanly.
shutdown() {
    log "SIGTERM: stopping"
    kill -TERM "$graph_pid" ${api_pid:+"$api_pid"} 2>/dev/null || true
}
trap shutdown TERM INT

python - "$graph_pid" <<'EOF'
import os, sys, time, urllib.request
graph_pid = int(sys.argv[1])
deadline = time.monotonic() + 60
while time.monotonic() < deadline:
    try:
        if urllib.request.urlopen("http://127.0.0.1:9090/readyz", timeout=2).status == 200:
            sys.exit(0)
    except OSError:
        pass
    try:
        os.kill(graph_pid, 0)
    except ProcessLookupError:
        sys.exit("graph-node exited during start-up")
    time.sleep(0.1)
sys.exit("HydraDB did not become ready within 60 s")
EOF
log "HydraDB ready after $(( ($(date +%s%N) - booted) / 1000000 )) ms"

python -m corroborate_api &
api_pid=$!

# Either process exiting ends the instance, so Vercel replaces it instead of serving half a stack.
set +e
wait -n "$graph_pid" "$api_pid"
status=$?
log "a process exited with status $status; stopping"
kill -TERM "$graph_pid" "$api_pid" 2>/dev/null
wait
exit "$status"
