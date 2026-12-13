#!/usr/bin/env bash
# Downloads MedEvidence at the preregistered revision and verifies its checksum.
set -euo pipefail
REVISION=844757da1b09818b84fed23207c6764fbb08cc11
SHA256=14d6d784d6b7bb9ddfc13fded85d09be6b7e029007e648285e9ead8ea647b705
OUT="$(dirname "$0")/../data/raw/medEvidence.csv"
mkdir -p "$(dirname "$OUT")"
if [ ! -f "$OUT" ]; then
  curl -fsSL -o "$OUT" "https://huggingface.co/datasets/clcp/med-evidence/resolve/${REVISION}/medEvidence.csv"
fi
echo "${SHA256}  ${OUT}" | shasum -a 256 -c -
