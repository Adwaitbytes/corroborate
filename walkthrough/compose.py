"""Cut the recorded takes to the narration, burn in captions, mix the voice, and encode one MP4.

The narration is the master clock. Each segment ends at a narration time (`until`, seconds into
voice/narration.m4a); the video runs `lead` seconds ahead of the voice. A clip segment's ranges are
trimmed from its take, and the result is fitted to its slot: a short take holds its last real frame,
a long one plays faster (any visible speed-up carries a label, given in `label`).

Usage: python3 compose.py edit/narrated.json out/corroborate-walkthrough.mp4 [segment-index ...]
Run `node capture/stills.mjs edit/narrated.json` first for the card, caption and label PNGs.
"""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
STILLS = BUILD / "stills"
WORK = BUILD  # caption track and other per-render intermediates; face.py points STILLS and WORK elsewhere
FPS = 30
INK = "0x0E1440"
ENCODE = ["-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-r", str(FPS)]
FADE = 0.12


def run(cmd: list[str]) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *cmd], check=True)


def render_card(seg: dict, dur: float, out: Path, first: bool, last: bool) -> None:
    fades = []
    if first:
        fades.append(f"fade=in:st=0:d=0.6:color={INK}")
    if last:
        fades.append(f"fade=out:st={dur - 0.8:.3f}:d=0.8:color=black")
    vf = ",".join(["format=yuv420p", *fades])
    run(["-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", str(STILLS / f"card-{seg['card']}.png"), "-vf", vf, *ENCODE, str(out)])


def render_clip(seg: dict, dur: float, out: Path) -> str:
    ranges = seg["ranges"]
    src_len = sum(b - a for a, b in ranges)
    graph = [f"[0:v]trim=start={a}:end={b},setpts=PTS-STARTPTS[p{i}]" for i, (a, b) in enumerate(ranges)]
    chain = f"{''.join(f'[p{i}]' for i in range(len(ranges)))}concat=n={len(ranges)}:v=1:a=0"
    speed = src_len / dur
    if speed > 1.0:
        chain += f",setpts=PTS/{speed:.5f}"
    else:
        chain += f",tpad=stop_mode=clone:stop_duration={dur - src_len + 0.1:.3f}"
    chain += f",fps={FPS},format=yuv420p,trim=duration={dur:.3f}"
    inputs = ["-i", str(BUILD / f"{seg['take']}.mp4")]
    if seg.get("label"):
        graph.append(chain + "[base]")
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", str(STILLS / f"label-{seg['label']}.png")]
        graph.append("[base][1:v]overlay=0:0:shortest=1[v]")
    else:
        graph.append(chain + "[v]")
    run([*inputs, "-filter_complex", ";".join(graph), "-map", "[v]", "-t", f"{dur:.3f}", *ENCODE, str(out)])
    note = f"hold {dur - src_len:.2f}s" if speed <= 1.0 else f"speed x{speed:.2f}"
    if 1.12 < speed and not seg.get("label"):
        raise SystemExit(f"{seg['take']}: visible speed-up x{speed:.2f} needs a label")
    return note


def caption_track(captions: list[dict], lead: float, total: float) -> Path:
    """One alpha video holding every caption pill at its narration time."""
    blank = STILLS / "cap-blank.png"
    lines, t = [], 0.0
    for i, cap in enumerate(captions):
        start, end = cap["start"] + lead, cap["end"] + lead
        if start > t:
            lines += [f"file '{blank}'", f"duration {start - t:.3f}"]
        lines += [f"file '{STILLS / f'cap-{i:03d}.png'}'", f"duration {end - start:.3f}"]
        t = end
    lines += [f"file '{blank}'", f"duration {max(0.1, total - t):.3f}", f"file '{blank}'"]
    listing = WORK / "captions.txt"
    listing.write_text("\n".join(lines) + "\n")
    track = WORK / "captions.mov"
    run(["-f", "concat", "-safe", "0", "-i", str(listing), "-vf", f"fps={FPS},format=argb", "-c:v", "qtrle", str(track)])
    return track


def main() -> None:
    edit = json.loads(Path(sys.argv[1]).read_text())
    out = Path(sys.argv[2])
    only = set(sys.argv[3:])
    lead = edit["lead"]
    seg_dir = BUILD / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)
    files, start = [], 0.0
    segments = edit["segments"]
    for i, seg in enumerate(segments):
        end = seg["until"] + lead if "until" in seg else start + seg["dur"]
        dur = round(end - start, 3)
        name = seg.get("card") or seg.get("take")
        path = seg_dir / f"{i:02d}-{name}.mp4"
        note = ""
        if not only or str(i) in only or not path.exists():
            if "card" in seg:
                render_card(seg, dur, path, first=i == 0, last=i == len(segments) - 1)
            else:
                note = render_clip(seg, dur, path)
        print(f"{i:02d} {start:7.2f}s +{dur:6.2f}s {name:10s} {note}", flush=True)
        files.append(path)
        start = end
    total = start
    listing = seg_dir / "concat.txt"
    listing.write_text("".join(f"file '{f}'\n" for f in files))
    joined = BUILD / "joined.mp4"
    run(["-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(joined)])
    captions = json.loads((ROOT / edit["captions"]).read_text())
    track = caption_track(captions, lead, total)
    voice = ROOT / edit["voice"]
    delay = int(lead * 1000)
    # The delay goes before loudnorm: placed after it, the delay was dropped and the voice ran 1.5 s early.
    audio = f"[2:a]adelay=delays={delay}:all=1,loudnorm=I=-16:TP=-1.5:LRA=11,apad,atrim=duration={total:.3f},aformat=sample_rates=48000:channel_layouts=stereo[a]"
    out.parent.mkdir(parents=True, exist_ok=True)
    run(["-i", str(joined), "-i", str(track), "-i", str(voice),
         "-filter_complex", f"[0:v][1:v]overlay=0:0:eof_action=pass,format=yuv420p[v];{audio}",
         "-map", "[v]", "-map", "[a]", *ENCODE, "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.3f}", "-movflags", "+faststart", str(out)])
    print(f"total {total:.2f}s -> {out}")


if __name__ == "__main__":
    main()
