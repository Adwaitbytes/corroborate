#!/usr/bin/env bash
# Installs the published LLM replay cache and embedding caches into bench/.cache/, so `make eval`
# replays every scored run offline. Downloads a pinned revision and refuses any other bytes.
# An existing cache is never overwritten unless FORCE=1.
set -euo pipefail
REPO=Adwaitkeshari/corroborate-eval-cache
REVISION=4f0c2c3d82540984f70a0f66f832e1ba64944369
FILES=(
  "llm-cache.tar.zst 9c3dac217b652182cfa6fc5bcfe279e923172008bcbd7ec2010bbe05d0c02f3b"
  "embedding-cache.tar.zst 89d97069e42ddef2898e1a19ee43fd9e02ac48d47cbc63087d01db64158edfcb"
)
CACHE_DIR="$(cd "$(dirname "$0")/.." && pwd)/bench/.cache"

command -v zstd >/dev/null || { echo "zstd is required (macOS: brew install zstd)" >&2; exit 1; }
if [ -f "$CACHE_DIR/llm.sqlite" ] && [ "${FORCE:-0}" != 1 ]; then
  echo "$CACHE_DIR/llm.sqlite exists; set FORCE=1 to replace it with the published cache" >&2
  exit 1
fi
mkdir -p "$CACHE_DIR"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
for entry in "${FILES[@]}"; do
  read -r name sha <<<"$entry"
  curl -fsSL -o "$WORK/$name" "https://huggingface.co/datasets/${REPO}/resolve/${REVISION}/${name}"
  echo "${sha}  ${WORK}/${name}" | shasum -a 256 -c -
  zstd -dc "$WORK/$name" | tar -xf - -C "$CACHE_DIR"
done
echo "installed into $CACHE_DIR:"
ls -la "$CACHE_DIR" "$CACHE_DIR/embeddings"
