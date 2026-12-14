#!/bin/sh
# Encode a take's timestamped screencast frames to constant-frame-rate H.264, plus a contact sheet.
set -eu
cd "$(dirname "$0")/.."
name=$1
mkdir -p build
ffmpeg -v error -y -f concat -safe 0 -i "raw/$name/frames.txt" -vf "fps=30,format=yuv420p" -c:v libx264 -preset fast -crf 15 "build/$name.mp4"
ffprobe -v error -show_entries format=duration -show_entries stream=width,height -of csv=p=0 "build/$name.mp4"
ffmpeg -v error -y -i "build/$name.mp4" -vf "fps=1/${2:-4},scale=480:-1,tile=6x6" -frames:v 1 "build/$name-sheet.png"
