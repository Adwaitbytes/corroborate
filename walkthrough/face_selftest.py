"""End-to-end test of face.py on a synthetic stand-in: a labelled test pattern with the existing AI narration.

The stand-in contains no person. Its picture carries the frame number as a 4x4 block code, so the test can read
back which source frame the camera bubble shows and compare it with the sound at that moment. Retakes, abandoned
lines, a mid-line restart, long pauses, a skipped line, a wrong number and an end pickup are edited in.

Usage: python3 face_selftest.py [--portrait] [--keep]     (everything is written to build/selftest, then deleted)
"""

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent / "voice"))
import face  # noqa: E402
import takes as tk  # noqa: E402

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "build/selftest"
SR, FPS = face.SR, face.FPS
W, H = 640, 360


def narration_sentences(script: tk.Script) -> tuple[np.ndarray, list[tuple[float, float]], list[face.Boundary], list[int], list[tk.Token]]:
    """The AI narration and where each script sentence sits in it."""
    audio = face.read_audio(ROOT / "voice/narration.m4a")
    low = tk.load_wav(ROOT / "voice/narration.m4a")
    words = tk.transcribe(low, WORK / "source-chunks")
    bounds = face.boundaries(words, tk.quiet_intervals(low), len(low) / tk.RATE)
    spoken = tk.tokenize([w.text for w in words], script.vocabulary)
    where = tk.align(spoken, script)
    spans = []
    for i in range(len(script.sentences)):
        take = tk.choose(tk.find_takes(spoken, where, script, i))
        if take is None:
            raise SystemExit(f"stand-in source: line {i} not found")
        spans.append((bounds[spoken[take.parts[0][0]].first].back - 0.04, bounds[spoken[take.parts[-1][1]].last + 1].out + 0.06))
    return audio, spans, bounds, where, spoken


def build(script: tk.Script, portrait: bool) -> tuple[Path, np.ndarray, dict[str, int]]:
    audio, spans, bounds, where, spoken = narration_sentences(script)
    index = {s.text: i for i, s in enumerate(script.sentences)}

    def word_time(sentence: int, nth: int) -> float:
        """Start of the nth token of a sentence in the narration."""
        token = script.sentences[sentence].first + nth
        return bounds[spoken[where.index(token)].first].back

    case = {
        "repeated": index["It checks a clinical claim against the trials behind it."],
        "abandoned": index["Does adding ultrasound to mammography find more cancers in women with dense breasts?"],
        "restarted": index["FDA has sent more than 100 letters on promotional claims since September 2025."],
        "skipped": index["Production matches the benchmark."],
        "wrong": index["The reranker: 59.9."],
        "oracle": index["The oracle, handed the right studies, gets 61.5."],
        "group": index["Retrieval was already saturated."],
        "pickup": index["Load test, 300 requests at concurrency 20."],
    }
    silence = lambda s: np.zeros(int(s * SR), np.float32)  # noqa: E731
    cut = lambda a, b: audio[int(a * SR) : int(b * SR)]  # noqa: E731
    parts = [silence(4.0)]
    for i, sent in enumerate(script.sentences):
        a, b = spans[i]
        if i and sent.paragraph != script.sentences[i - 1].paragraph:
            parts.append(silence(2.0))
        if i == case["skipped"]:
            continue
        if i == case["repeated"]:
            parts += [cut(a, b), silence(1.1)]
        if i == case["abandoned"]:
            parts += [cut(a, word_time(i, 7)), silence(1.5)]
        if i == case["restarted"]:
            parts += [cut(a, word_time(i, 9)), silence(0.9), cut(word_time(i, 4), b), silence(0.4)]
            continue
        if i == case["wrong"]:  # says 61.5 instead of 59.9
            o = case["oracle"]
            parts += [cut(a, word_time(i, 2)), cut(word_time(o, 7), spans[o][1]), silence(0.5)]
            continue
        parts.append(cut(a, b))
        parts.append(silence(0.45))
        if i == case["group"] + 2:
            for j in range(case["group"], i + 1):
                parts += [silence(0.5), cut(*spans[j])]
            parts.append(silence(0.5))
    parts += [silence(2.5), cut(*spans[case["pickup"]]), silence(3.0)]
    sound = np.concatenate(parts)
    sound = sound * 0.5 + np.random.default_rng(1).normal(0, 10 ** (-58 / 20), len(sound)).astype(np.float32)

    frames = int(len(sound) / SR * FPS)
    w, h = (H, W) if portrait else (W, H)
    base = Image.new("RGB", (w, h), (70, 70, 70))
    draw = ImageDraw.Draw(base)
    for x in range(0, w, 40):
        draw.rectangle((x, 0, x + 19, h), fill=(95, 95, 110))
    font = ImageFont.truetype(str(ROOT / "assets/fonts/Geist-600.ttf"), 19)
    cy = int((h - H) * 0.4) + H // 2  # centre of face.py's default crop
    draw.text((w / 2, cy - 138), "TEST PATTERN", font=font, fill="yellow", anchor="mm")
    draw.text((w / 2, cy + 138), "STAND-IN, NOT A PERSON", font=font, fill="yellow", anchor="mm")
    plate = np.asarray(base)
    path = WORK / "upright.mov"
    face.write_wav(WORK / "standin.wav", sound)
    # Variable frame rate (every 7th frame missing) and sound that starts 0.5 s after the picture.
    pipe = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "-",
         "-itsoffset", "0.5", "-ss", "0.5", "-i", str(WORK / "standin.wav"), "-map", "0:v", "-map", "1:a",
         "-vf", f"select='mod(n,7)',scale={w * 2}:{h * 2}" + (",transpose=cclock" if portrait else "") + ",format=yuv420p",
         "-fps_mode", "vfr", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k", str(path)], stdin=subprocess.PIPE)
    assert pipe.stdin
    for n in range(frames):
        img = plate.copy()
        for bit in range(16):
            x, y = w // 2 - 112 + bit % 4 * 56, cy - 112 + bit // 4 * 56
            img[y : y + 56, x : x + 56] = 235 if n >> bit & 1 else 16
        pipe.stdin.write(img.tobytes())
    pipe.stdin.close()
    if pipe.wait():
        raise SystemExit("could not build the stand-in")
    recording = WORK / "standin.mov"
    if portrait:  # stored sideways with a rotation flag, as phones do
        face.ffmpeg("-display_rotation", "-90", "-i", path, "-c", "copy", recording)
    else:
        path.rename(recording)
    return recording, sound, case


def read_code(tile: np.ndarray) -> int:
    side = tile.shape[0]
    unit = side / H
    n = 0
    for bit in range(16):
        x, y = side / 2 + (-84 + bit % 4 * 56) * unit, side / 2 + (-84 + bit // 4 * 56) * unit
        n |= int(tile[int(y) - 3 : int(y) + 4, int(x) - 3 : int(x) + 4].mean() > 125) << bit
    return n


def lip_sync(output: Path, sound: np.ndarray, edit: dict) -> np.ndarray:
    """Sound minus picture, in seconds, sampled across the film."""
    total = face.duration(output)
    voice = face.read_audio(output)
    stamps = subprocess.run(["ffmpeg", "-v", "error", "-i", str(output), "-vf", "select='not(mod(n,15))',format=gray", "-fps_mode", "passthrough", "-f", "rawvideo", "-"],
                            check=True, capture_output=True).stdout
    grid = np.frombuffer(stamps, np.uint8).reshape(-1, 1080, 1920)
    offsets = []
    large, start = [], 0.0
    for seg in edit["segments"]:
        if seg.get("card") in face.LARGE_CARDS:
            large.append((start, seg["until"]))
        start = seg["until"]
    for k in range(2, len(grid)):
        t = k * 15 / FPS
        if t > total - face.END_HOLD - 1:
            break
        x, y, side = face.LARGE if any(a <= t < b for a, b in large) else face.SMALL
        source = read_code(grid[k][y : y + side, x : x + side]) / FPS
        here = voice[int(t * SR) : int((t + 0.25) * SR)]
        lo = int((source - 0.25) * SR)
        there = sound[max(0, lo) : max(0, lo) + SR * 3 // 4]
        if len(here) < SR // 4 or len(there) < SR * 3 // 4 or np.sqrt((here**2).mean()) < 0.02:
            continue
        corr = np.correlate(there, here, "valid") / (np.sqrt(np.convolve(there**2, np.ones(len(here)), "valid")) * np.linalg.norm(here) + 1e-9)
        if corr.max() > 0.7:  # windows that straddle a join match nothing
            offsets.append(corr.argmax() / SR - 0.25)
    return np.array(offsets)


def check(name: str, passed: bool, detail: object = "") -> bool:
    print(f"{'PASS' if passed else 'FAIL'}  {name}  {detail}")
    return passed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--portrait", action="store_true")
    parser.add_argument("--keep", action="store_true", help="leave build/selftest in place to look at")
    args = parser.parse_args()
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    try:
        script = tk.load_script((ROOT / "voice/narration.txt").read_text())
        recording, sound, case = build(script, args.portrait)
        print(f"stand-in: {face.duration(recording):.0f}s")
        output = WORK / "TEST-STAND-IN.mp4"
        began = time.time()
        run = subprocess.run([sys.executable, str(ROOT / "face.py"), str(recording), str(output), "--edit-dir", str(WORK / "edit"), "--work-dir", str(WORK / "work")],
                             capture_output=True, text=True)
        print(run.stdout, run.stderr)
        if run.returncode:
            raise SystemExit("face.py failed")
        took = time.time() - began
        edit = json.loads((WORK / "edit/face.json").read_text())
        captions = " ".join(c["text"] for c in json.loads((WORK / "edit/face-captions.json").read_text()))
        kept = run.stdout.split("KEPT")[1].split("DROPPED")[0]
        text = lambda key: script.sentences[case[key]].text  # noqa: E731
        offsets = lip_sync(output, sound, edit)
        streams = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height,r_frame_rate", "-of", "csv=p=0", str(output)], check=True, capture_output=True, text=True).stdout.split()
        results = [
            check("lip sync within 45 ms", len(offsets) > 250 and np.percentile(abs(offsets), 95) < 0.045, f"n={len(offsets)} median={np.median(offsets) * 1000:+.0f}ms p95={np.percentile(abs(offsets), 95) * 1000:.0f}ms"),
            check("format", streams == ["h264,1920,1080,30/1", "aac,0/0"], streams),
            check("under 5:00", face.duration(output) < 300, face.duration(output)),
            check("last full take kept", f"take 2/2  {text('repeated')}" in kept),
            check("abandoned take dropped", f"take 2/2  {text('abandoned')}" in kept),
            check("group retake", f"take 2/2  {text('group')}" in kept),
            check("end pickup used", f"take 2/2  {text('pickup')}" in kept),
            check("restarted line said once", captions.count("FDA has sent more than 100 letters on promotional claims since September 2025.") == 1),
            check("skipped line reported", text("skipped") in run.stdout.split("NOT FOUND")[1].split("NOTES")[0] and text("skipped") not in captions),
            check("wrong number captioned as said and flagged", "The reranker: 61.5." in captions and "NUMBER DIFFERS" in run.stdout),
            check("no card claims an AI voice", face.END_NOTE in json.dumps(edit) and "clone" not in json.dumps(edit)),
        ]
        print(f"face.py took {took:.0f}s")
        if not all(results):
            raise SystemExit(1)
    finally:
        if not args.keep:
            shutil.rmtree(WORK, ignore_errors=True)


if __name__ == "__main__":
    main()
