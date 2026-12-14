#!/bin/sh
# Fly mounts volumes owned by root, but graph-node runs as uid 10001 and serves reads only if it
# cannot write /data (oss/FINDINGS.md #4). The node reads its token only from a file, while Fly
# secrets arrive as environment variables.
set -eu
: "${HYDRADB_TOKEN:?HYDRADB_TOKEN secret is not set}"
: "${GRAPH_AUTH_TOKEN_FILE:?GRAPH_AUTH_TOKEN_FILE is not set}"
chown -R 10001:10001 "${LOCAL_PATH:-/data}"
token_dir=$(dirname "$GRAPH_AUTH_TOKEN_FILE")
mkdir -p "$token_dir"
chown 10001:10001 "$token_dir"
chmod 0700 "$token_dir"
(umask 077 && printf '%s' "$HYDRADB_TOKEN" > "$GRAPH_AUTH_TOKEN_FILE")
chown 10001:10001 "$GRAPH_AUTH_TOKEN_FILE"
unset HYDRADB_TOKEN
exec setpriv --reuid=10001 --regid=10001 --clear-groups /usr/local/bin/graph-node "$@"
