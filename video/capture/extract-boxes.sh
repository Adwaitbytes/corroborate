#!/usr/bin/env bash
# Turns the storageState file capture.js leaves behind into assets/screens/boxes.json.
set -euo pipefail
S="$(cd "$(dirname "$0")/.." && pwd)/assets/screens"
jq '[.origins[].localStorage[] | select(.name == "filmBoxes") | .value | fromjson][0]' "$S/.boxes-storage.json" > "$S/boxes.json"
rm -f "$S/.boxes-storage.json"
jq -r 'keys | length | "\(.) shots in boxes.json"' "$S/boxes.json"
