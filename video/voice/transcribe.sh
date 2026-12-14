#!/usr/bin/env bash
# Word timings for each narration line with whisper.cpp (large-v3-turbo), one file at a time.
# Usage: voice/transcribe.sh [line-id ...]   (run from video/). Writes voice/words/<id>.json.
set -euo pipefail
MODEL="$HOME/.cache/whisper/ggml-large-v3-turbo.bin"
if [ $# -gt 0 ]; then IDS=("$@"); else IDS=($(ls assets/voice/*.wav | xargs -n1 basename | sed 's/\.wav$//')); fi
for id in "${IDS[@]}"; do
  ffmpeg -loglevel error -y -i "assets/voice/$id.wav" -ar 16000 -ac 1 "voice/words/$id.16k.wav"
  whisper-cli -m "$MODEL" -l en -ml 1 -sow -oj -of "voice/words/$id" -f "voice/words/$id.16k.wav" > /dev/null 2>&1
  rm -f "voice/words/$id.16k.wav"
  echo "ok $id"
done
