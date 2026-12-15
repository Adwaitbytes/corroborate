"""Build the presenter version of the walkthrough from one raw camera recording of voice/narration.txt.

Transcribes the recording, keeps the last good take of every line, cuts camera and sound together, re-times the
existing edit (edit/narrated.json) to the new voice, and composites the camera as a rounded bubble.

Usage: python3 face.py <recording> out/corroborate-walkthrough-face.mp4 [--focus X Y] [--zoom Z]
Writes edit/face.json, edit/face-captions.json, a contact sheet and a report next to the output.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent / "voice"))
import align as captions_lib
import compose
import takes as tk

ROOT = Path(__file__).resolve().parent
FPS = compose.FPS
SR = 48000
GAP_SENTENCE, GAP_PARAGRAPH, GAP_RESTART = 0.35, 0.6, 0.2
LONG_PAUSE, KEPT_PAUSE = 0.8, 0.4  # pauses inside a sentence
LEAD, TAIL, END_HOLD = 0.8, 1.2, 4.0
LIMIT = 298.0  # seconds; the hackathon maximum is 5:00
MAX_TEMPO = 1.12
CAM = 720  # side of the square camera intermediate
SMALL = (1600, 756, 280)  # x, y, side: bottom-right, right of the widest caption pill
LARGE = (1250, 250, 520)  # title and end cards: the empty right half
LARGE_CARDS = {"title", "close"}
END_NOTE = "Presented by Adwait Keshari. All footage is real screen recording."
SCRIPT_CAPTIONS_NOTE = " Captions follow the script."
AI_VOICE = re.compile(r"\b(AI|clone[ds]?|cloned|synthetic|generated voice|Tabi|Mistral|Voxtral|text-to-speech|TTS)\b", re.IGNORECASE)


def ffmpeg(*args: object) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], check=True, capture_output=True, text=True)
    return float(out.stdout)


# ---------------------------------------------------------------- input


def ingest(recording: Path, work: Path, focus: tuple[float, float], zoom: float) -> None:
    """Square constant-rate camera file and clean 48 kHz voice, both starting at the recording's time zero."""
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(recording)], check=True, capture_output=True, text=True)
    streams = json.loads(probe.stdout)["streams"]
    video = next((s for s in streams if s["codec_type"] == "video"), None)
    if video is None or not any(s["codec_type"] == "audio" for s in streams):
        raise SystemExit(f"{recording}: needs both a video and an audio track")
    hdr = video.get("color_transfer") in ("arib-std-b67", "smpte2084")
    before = ["-init_hw_device", "videotoolbox"] if hdr else []
    # HDR phone footage looks washed out unless converted to SDR.
    sdr = "format=p010le,hwupload,scale_vt=color_matrix=bt709:color_primaries=bt709:color_transfer=bt709,hwdownload,format=p010le," if hdr else ""
    fx, fy = focus
    crop = f"crop='min(iw,ih)/{zoom}':'min(iw,ih)/{zoom}':'(iw-ow)*{fx}':'(ih-oh)*{fy}'"
    ffmpeg(*before, "-i", recording, "-map", "0:v:0", "-an",
           "-vf", f"{sdr}fps={FPS}:start_time=0,{crop},scale={CAM}:{CAM}:flags=lanczos,setsar=1,format=yuv420p",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-g", "1", "-bf", "0", work / "camera-full.mp4")
    pad = "aresample=async=1:first_pts=0"
    ffmpeg("-i", recording, "-map", "0:a:0", "-vn", "-af", pad, "-ac", "1", "-ar", SR, work / "raw.wav")
    ffmpeg("-i", work / "raw.wav", "-af", "highpass=f=80,afftdn=nr=10:nf=-45:tn=1", "-ac", "1", "-ar", SR, work / "clean.wav")


def read_audio(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.float32)


def remove_lag(clean: np.ndarray, raw: np.ndarray) -> np.ndarray:
    """Undo any delay the denoiser added, so the voice stays on the lips."""
    size = 1 << 20
    at = max(0, len(raw) // 2 - size // 2)
    a, b = clean[at : at + size], raw[at : at + size]
    corr = np.fft.irfft(np.fft.rfft(a, 2 * size) * np.conj(np.fft.rfft(b, 2 * size)))
    lag = int(corr.argmax())
    lag = lag - 2 * size if lag > size else lag
    if abs(lag) > SR // 5:
        raise SystemExit(f"denoised audio is {lag / SR:.3f}s off the original; refusing to guess the sync")
    return np.roll(clean, -lag) if lag else clean


def transcript(recording: Path, low: np.ndarray, script: tk.Script, work: Path) -> tk.Reading:
    """Cached by file identity, so a re-run with another crop skips whisper."""
    stat = recording.stat()
    key = f"{recording.resolve()}|{stat.st_size}|{stat.st_mtime_ns}"
    cache = work / "transcript.json"
    if cache.exists():
        saved = json.loads(cache.read_text())
        if saved["key"] == key:
            return tk.read([tk.Word(*w) for w in saved["words"]], script)
    words = tk.transcribe(low, work / "chunks")
    if not words:
        raise SystemExit("no speech found in the recording")
    reading = tk.relisten(tk.read(words, script), low, script, work / "relisten")
    cache.write_text(json.dumps({"key": key, "words": [[w.start, w.end, w.text] for w in reading.words]}))
    return reading


def write_wav(path: Path, audio: np.ndarray) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-c:a", "pcm_f32le", str(path)], input=audio.astype("<f4").tobytes(), check=True)


# ---------------------------------------------------------------- cutting


@dataclass(frozen=True)
class Boundary:
    """The quiet between two neighbouring spoken words: speech stops at `out` and resumes at `back`."""

    out: float
    back: float


@dataclass
class Clip:
    start: int  # source frames, end exclusive
    end: int


@dataclass
class Cut:
    clips: list[Clip]
    word_times: dict[int, tuple[float, float]]  # spoken word -> time in the cut


def boundaries(words: list[tk.Word], quiet: list[tuple[float, float]], length: float) -> list[Boundary]:
    """boundary[i] lies before word i; the last one lies after the final word."""
    out: list[Boundary] = []
    for i in range(len(words) + 1):
        floor = out[-1].back if out else 0.0
        prev, nxt = (words[i - 1] if i else None), (words[i] if i < len(words) else None)
        lo = max(floor, prev.start + min(0.1, (prev.end - prev.start) / 2)) if prev else 0.0
        hi = nxt.end if nxt else length
        target = nxt.start if nxt else hi

        def fit(q: tuple[float, float], lo: float = lo, hi: float = hi, target: float = target, nxt: tk.Word | None = nxt) -> float:
            """Overlap with the window, less the distance from where whisper put the word."""
            away = max(0.0, q[0] - target, target - q[1]) if nxt else 0.0
            # A pause that outlasts the word comes after it, unless whisper placed the whole word inside the pause.
            after = nxt is not None and q[1] > nxt.end - 0.05 and q[0] > target
            return -1.0 if after else min(q[1], hi) - max(q[0], lo) - 0.6 * away

        best = max((q for q in quiet if q[1] > lo and q[0] < hi), key=fit, default=None)
        if best and fit(best) > 0:
            out.append(Boundary(max(best[0], floor), best[1]))
        else:
            point = max(lo, target)
            out.append(Boundary(point, point))
    return out


def plan_cut(pieces: list[tuple[int, int, float]], words: list[tk.Word], quiet: list[tuple[float, float]], length: float, squeeze: float) -> Cut:
    """pieces: (first word, last word, wanted gap before) in playing order."""
    bounds = boundaries(words, quiet, length)
    # Split a piece where the speaker paused for long inside a line.
    split: list[tuple[int, int, float]] = []
    for a, b, gap in pieces:
        start = a
        for i in range(a + 1, b + 1):
            if bounds[i].back - bounds[i].out > LONG_PAUSE:
                split.append((start, i - 1, gap))
                start, gap = i, KEPT_PAUSE
        split.append((start, b, gap))
    spans: list[list[float]] = []
    for n, (a, _, gap) in enumerate(split):
        gap *= squeeze
        before = bounds[a]
        if n == 0:
            spans.append([max(before.out, before.back - LEAD), 0.0])
            continue
        last = split[n - 1][1]
        after = bounds[last + 1]
        if last + 1 == a and before.back - before.out <= gap + 0.1:
            spans[-1][1] = spans[-1][1] or 0.0
            spans.append([-1.0, 0.0])  # joined: no cut here
            continue
        room_out, room_in = after.back - after.out, before.back - before.out
        tail = min(room_out, gap / 2)
        head = min(room_in, gap - tail)
        tail = min(room_out, gap - head)
        spans[-1][1] = after.out + tail
        spans.append([before.back - head, 0.0])
    end = bounds[split[-1][1] + 1]
    spans[-1][1] = min(end.out + TAIL, max(end.back, end.out + 0.1), length)
    clips: list[Clip] = []
    owner: list[int] = []
    for start, stop in spans:
        if start < 0:
            clips[-1].end = round(stop * FPS) if stop else clips[-1].end
        else:
            clips.append(Clip(round(start * FPS), round(stop * FPS)))
        owner.append(len(clips) - 1)
    at = np.cumsum([0] + [c.end - c.start for c in clips]) / FPS
    times: dict[int, tuple[float, float]] = {}
    for (a, b, _), c in zip(split, owner):
        shift = at[c] - clips[c].start / FPS
        for i in range(a, b + 1):
            t0 = bounds[i].back if i == a else words[i].start
            t1 = bounds[i + 1].out if i == b else words[i].end
            t0 = min(max(t0, clips[c].start / FPS), clips[c].end / FPS)
            times[i] = (t0 + shift, max(t0, min(t1, clips[c].end / FPS)) + shift)
    return Cut(clips, times)


def cut_audio(clean: np.ndarray, clips: list[Clip], fade: float = 0.015) -> np.ndarray:
    """Join clips with a short crossfade centred on each join; the length stays frame-exact."""
    half = int(SR * fade / 2)
    step = SR // FPS
    total = sum(c.end - c.start for c in clips) * step
    out = np.zeros(total + 2 * half, np.float32)
    padded = np.pad(clean, (half, half + step * 2))
    ramp = (np.arange(2 * half) + 0.5) / (2 * half)
    at = 0
    for c in clips:
        n = (c.end - c.start) * step
        piece = padded[c.start * step : c.start * step + n + 2 * half].copy()
        piece = np.pad(piece, (0, n + 2 * half - len(piece)))
        piece[: 2 * half] *= ramp
        piece[-2 * half :] *= ramp[::-1]
        out[at : at + len(piece)] += piece
        at += n
    return out[half : half + total]


def cut_camera(clips: list[Clip], work: Path, tempo: float) -> Path:
    listing = work / "camera.txt"
    # Every source frame is a keyframe. Seeking lands on the last one at or before inpoint, so aim just past the first.
    listing.write_text("".join(
        f"file '{work / 'camera-full.mp4'}'\ninpoint {(c.start + 0.2) / FPS:.5f}\noutpoint {(c.end - 0.3) / FPS:.5f}\n" for c in clips))
    out = work / "camera.mp4"
    ffmpeg("-f", "concat", "-safe", "0", "-i", listing, "-vf", f"setpts=N/({FPS}*TB)/{tempo},fps={FPS}",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", out)
    frames = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(out)],
                                check=True, capture_output=True, text=True).stdout.strip().strip(","))
    expected = sum(c.end - c.start for c in clips) / tempo
    if abs(frames - expected) > 2:
        raise SystemExit(f"camera cut has {frames} frames, expected {expected:.0f}: lips would drift, stopping")
    return out


def master(audio: np.ndarray, work: Path, tempo: float) -> tuple[Path, float]:
    """Bring the voice to -16 LUFS with a peak limiter. Returns the file and its measured loudness."""
    write_wav(work / "cut.wav", audio)

    def loudness(path: Path, chain: str) -> float:
        log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", f"{chain}ebur128", "-f", "null", "-"], check=True, capture_output=True, text=True).stderr
        return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])

    speed = f"atempo={tempo:.5f}," if tempo != 1.0 else ""
    gain = 0.0
    for _ in range(3):  # the limiter takes back a little loudness, so converge
        chain = f"{speed}volume={gain:.2f}dB,alimiter=limit=0.8:level=0:latency=1,"
        level = loudness(work / "cut.wav", chain)
        if abs(level + 16) < 0.2:
            break
        gain += -16 - level
    out = work / "voice.wav"
    ffmpeg("-i", work / "cut.wav", "-af", f"{chain}aresample={SR}", "-ac", "2", out)
    return out, loudness(out, "")


# ---------------------------------------------------------------- captions and edit


@dataclass(frozen=True)
class Shown:
    """A caption word and the script words it stands for (none for an ad-lib)."""

    text: str
    script: tuple[int, int] | None
    start: float = 0.0
    end: float = 0.0


def script_words(take: tk.Take, sent: tk.Sentence, spoken: list[tk.Token], where: list[int], script: tk.Script,
                 times: dict[int, tuple[float, float]]) -> list[Shown]:
    """The script's own wording on the spoken clock: matched words keep their time, the rest share the gap around them."""
    anchors: dict[int, tuple[float, float]] = {}
    ks = [k for a, b in take.parts for k in range(a, b + 1)]
    for k in ks:
        if sent.first <= where[k] <= sent.last:
            target = script.tokens[where[k]]
            anchors.setdefault(target.first, (times[spoken[k].first][0], times[spoken[k].last][1]))
    first, last = script.tokens[sent.first].first, script.tokens[sent.last].last
    starts = {first: times[spoken[ks[0]].first][0], last + 1: times[spoken[ks[-1]].last][1]}
    previous = first
    for w in sorted(anchors):  # whisper sometimes stacks words on one instant: such a word gets no time of its own
        if w > first and starts[previous] + 0.08 * (w - previous) <= anchors[w][0] <= starts[last + 1] - 0.08 * (last + 1 - w):
            starts[w], previous = anchors[w][0], w
    anchors = {w: t for w, t in anchors.items() if w in starts}
    known = sorted(starts)
    for lo, hi in zip(known, known[1:]):
        for w in range(lo + 1, hi):
            starts[w] = starts[lo] + (starts[hi] - starts[lo]) * (w - lo) / (hi - lo)
    out = []
    for w in range(first, last + 1):
        end = min(starts[w + 1], anchors[w][1]) if w in anchors and w + 1 in anchors else starts[w + 1]
        out.append(Shown(script.words[w], (w, w), starts[w], max(starts[w], end)))
    return out


def merge_display(items: list[Shown]) -> list[Shown]:
    """Apply align.py's display forms ('56.7 percent' -> '56.7%') to timed words."""
    out: list[Shown] = []
    i = 0
    while i < len(items):
        for spoken, display in captions_lib.DISPLAY:
            n = len(spoken.split())
            group = items[i : i + n]
            text = " ".join(g.text for g in group)
            if text == spoken or text.rstrip(".,") == spoken:
                tail = text[len(spoken):]
                spans = [g.script for g in group if g.script]
                out.append(Shown(display + tail, (spans[0][0], spans[-1][1]) if spans else None, group[0].start, group[-1].end))
                i += n
                break
        else:
            out.append(items[i])
            i += 1
    return out


def sounds_like(heard: str, scripted: str) -> bool:
    """A near miss in spelling is far likelier whisper's error than the speaker's. Never true for numbers or negations."""
    if heard[0].isdigit() or scripted[0].isdigit() or heard.endswith("nt") != scripted.endswith("nt"):
        return False
    return tk.difflib.SequenceMatcher(a=heard, b=scripted, autojunk=False).ratio() >= 0.6


def spoken_words(take: tk.Take, sent: tk.Sentence, spoken: list[tk.Token], where: list[int], script: tk.Script,
                 words: list[tk.Word], times: dict[int, tuple[float, float]], confirmed: set[int], notes: list[str]) -> list[Shown]:
    """What was actually said, in the script's spelling where either listen heard the script's word."""
    out: list[Shown] = []
    used: set[int] = set()
    shown: set[int] = set()
    for a, b in take.parts:
        for k in range(a, b + 1):
            tok, p = spoken[k], where[k]
            start, end = times[tok.first][0], times[tok.last][1]
            target = script.tokens[p] if sent.first <= p <= sent.last else None
            same = target is not None and (tok.text == target.text or p in confirmed)
            if target is not None and not same and take.coverage >= 0.75 and sounds_like(tok.text, target.text):
                same = True
                notes.append(f'CHECK BY EAR: whisper wrote "{tok.text}" where the script has "{target.text}" ("{sent.text}")')
            named = target is not None and target.text in tk.NAMES and not tok.is_number
            if target is not None and (same or named):
                if tok.text != target.text:
                    notes.append(f'heard "{words[tok.first].text}" for "{script.words[target.first]}" (captioned as the script spells it)')
                for w in range(target.first, target.last + 1):
                    if w not in shown:
                        shown.add(w)
                        out.append(Shown(script.words[w], (w, w), start, end))
                    elif out:
                        out[-1] = Shown(out[-1].text, out[-1].script, out[-1].start, end)
                used.update(range(tok.first, tok.last + 1))
                continue
            for w in range(tok.first, tok.last + 1):
                if w in used or tok.text in tk.FILLERS:
                    continue
                used.add(w)
                span = None
                if target is not None:
                    span = (target.first, target.last)
                    shown.update(range(target.first, target.last + 1))
                out.append(Shown(words[w].text, span, *times[w]))
    if out and not out[-1].text.endswith((".", "?", "!")):
        out[-1] = Shown(out[-1].text.rstrip(",;:") + sent.text[-1], out[-1].script, out[-1].start, out[-1].end)
    return out


def old_anchor(until: float, old_captions: list[dict], script: tk.Script) -> int:
    """The script word that started at this time on the old narration clock."""
    shown = merge_display([Shown(w, (i, i)) for i, w in enumerate(script.words)])
    at, best, gap = 0, 0, 1e9
    for cap in old_captions:
        n = len(cap["text"].split())
        # Longer words take longer to say.
        weight = [len(w) + 1 for w in cap["text"].split()]
        for j in range(n):
            span = shown[at + j].script
            begins = cap["start"] + (cap["end"] - cap["start"]) * sum(weight[:j]) / sum(weight)
            if span and abs(begins - until) < gap:
                best, gap = span[0], abs(begins - until)
        at += n
    if at != len(shown):
        raise SystemExit("edit/captions.json no longer matches voice/narration.txt word for word")
    return best


def retime(edit: dict, old_captions: list[dict], script: tk.Script, heard: dict[int, float], voice_end: float, warnings: list[str]) -> dict:
    """The old cut list on the new clock. `heard` maps script words to their start in the new voice."""
    face = json.loads(json.dumps(edit))
    face["lead"] = 0
    for card in face["cards"]:
        if card["id"] == "close":
            card["note"] = END_NOTE
    known = sorted(heard)
    segments, previous = [], 0.0
    for i, seg in enumerate(face["segments"]):
        if i == len(face["segments"]) - 1:
            until = voice_end + END_HOLD
        else:
            anchor = old_anchor(seg["until"], old_captions, script)
            following = next((w for w in known if w >= anchor), None)
            until = heard[following] - 0.1 if following is not None else voice_end
        until = round(until * FPS) / FPS
        name = seg.get("card") or seg.get("take")
        if until - previous < 0.5:
            warnings.append(f"shot {i} ({name}) dropped: its line is missing from the recording or too short to show")
            continue
        slot, length = until - previous, sum(b - a for a, b in seg.get("ranges", []))
        speed = length / slot
        if seg.get("label") == "verify":
            for label in face["labels"]:
                if label["id"] == "verify":
                    label["text"] = re.sub(r"^×[\d.]+", f"×{speed:.0f}", label["text"])
        elif speed > 1.115:
            seg["label"] = f"x{round(speed * 100)}"
            if all(la["id"] != seg["label"] for la in face["labels"]):
                face["labels"].append({"id": seg["label"], "text": f"×{speed:.2g} speed"})
        seg["until"] = round(until, 4)
        segments.append(seg)
        previous = until
    face["segments"] = segments
    return face


# ---------------------------------------------------------------- picture


def bubble_art(side: int, path: Path) -> tuple[Path, Path]:
    """Alpha mask and frame (soft shadow plus a thin light ring) for a rounded square, drawn at 4x."""
    s, pad = 4, 60
    radius = side * 0.24
    mask = Image.new("L", (side * s, side * s), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, side * s - 1, side * s - 1), radius * s, fill=255)
    mask = mask.resize((side, side), Image.Resampling.LANCZOS)
    mask.save(path / f"mask-{side}.png")
    full = side + 2 * pad
    shadow = Image.new("L", (full, full), 0)
    ImageDraw.Draw(shadow).rounded_rectangle((pad, pad + 10, pad + side, pad + side + 10), radius, fill=120)
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    frame = Image.merge("RGBA", [Image.new("L", (full, full), v) for v in (14, 20, 64)] + [shadow])
    ring = Image.new("L", (full * s, full * s), 0)
    edge = (pad - 4) * s
    ImageDraw.Draw(ring).rounded_rectangle((edge, edge, full * s - edge, full * s - edge), (radius + 4) * s, fill=255)
    frame.paste((242, 232, 213, 255), (0, 0), ring.resize((full, full), Image.Resampling.LANCZOS))
    frame.save(path / f"frame-{side}.png")
    return path / f"mask-{side}.png", path / f"frame-{side}.png"


def composite(joined: Path, track: Path, camera: Path, voice: Path, large_spans: list[tuple[float, float]], total: float, out: Path, work: Path) -> None:
    cam_end = min(duration(camera), total)
    fade = f"fade=out:st={cam_end - 0.4:.3f}:d=0.4:alpha=1"
    inputs: list[object] = ["-i", joined, "-i", track, "-i", camera]
    large = "+".join(f"between(t,{a:.4f},{b - 0.5 / FPS:.4f})" for a, b in large_spans) or "0"
    # Snap to exact frame times: a joined file a hair early would show the previous camera frame. (Not the frame
    # counter N, which restarts whenever the shots' colour tags change and rebuild the graph.)
    graph = [f"[0:v]setpts=round(PTS*TB*{FPS})/{FPS}/TB[base]", f"[2:v]setpts=round(PTS*TB*{FPS})/{FPS}/TB,split=2[c0][c1]"]
    current = "base"
    for n, ((x, y, side), when) in enumerate([(SMALL, f"not({large})"), (LARGE, large)]):
        mask, frame = bubble_art(side, work)
        i = 3 + 2 * n
        for art in (mask, frame):
            inputs += ["-loop", "1", "-framerate", FPS, "-t", f"{cam_end:.3f}", "-i", art]
        graph += [
            f"[{i}:v]format=gray[m{n}]",
            f"[c{n}]scale={side}:{side}:flags=lanczos,format=yuva420p[s{n}]",
            f"[s{n}][m{n}]alphamerge,{fade}[b{n}]",
            f"[{i + 1}:v]format=rgba,{fade}[f{n}]",
            f"[{current}][f{n}]overlay={x - 60}:{y - 60}:eof_action=pass:enable='{when}'[p{n}]",
            f"[p{n}][b{n}]overlay={x}:{y}:eof_action=pass:enable='{when}'[v{n}]",
        ]
        current = f"v{n}"
    inputs += ["-i", voice]
    graph += [f"[{current}][1:v]overlay=0:0:eof_action=pass,format=yuv420p[v]", f"[7:a]apad,atrim=duration={total:.3f}[a]"]
    ffmpeg(*inputs, "-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]", *compose.ENCODE, "-c:a", "aac", "-b:a", "192k",
           "-ar", SR, "-t", f"{total:.3f}", "-movflags", "+faststart", out)


def render_segments(face: dict, work: Path) -> Path:
    seg_dir = work / "segments"
    shutil.rmtree(seg_dir, ignore_errors=True)
    seg_dir.mkdir(parents=True)
    jobs, start = [], 0.0
    for i, seg in enumerate(face["segments"]):
        jobs.append((i, seg, round(seg["until"] - start, 4), seg_dir / f"{i:02d}.mp4"))
        start = seg["until"]

    def render(job: tuple[int, dict, float, Path]) -> Path:
        i, seg, dur, path = job
        if "card" in seg:
            compose.render_card(seg, dur, path, first=i == 0, last=i == len(jobs) - 1)
        else:
            compose.render_clip(seg, dur, path)
        return path

    final, compose.ENCODE = compose.ENCODE, ["-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", "-r", str(FPS)]
    with ThreadPoolExecutor(4) as pool:
        files = list(pool.map(render, jobs))
    compose.ENCODE = final
    listing = seg_dir / "concat.txt"
    listing.write_text("".join(f"file '{f}'\n" for f in files))
    joined = work / "joined.mp4"
    ffmpeg("-f", "concat", "-safe", "0", "-i", listing, "-c", "copy", joined)
    return joined


def caption_clearance(count: int, warnings: list[str]) -> None:
    for i in range(count):
        box = Image.open(compose.STILLS / f"cap-{i:03d}.png").getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
        if box and box[2] > SMALL[0] - 8:
            warnings.append(f"caption {i} is wide enough to touch the camera bubble")


def contact_sheet(video: Path, out: Path, work: Path, every: float = 5.0) -> None:
    frames = work / "sheet"
    shutil.rmtree(frames, ignore_errors=True)
    frames.mkdir()
    ffmpeg("-i", video, "-vf", f"fps=1/{every}:start_time=0:round=down,scale=480:-2", frames / "%03d.png")
    images = sorted(frames.glob("*.png"))
    cols, w, h = 6, 480, 270
    sheet = Image.new("RGB", (cols * w, -(-len(images) // cols) * h))
    font = ImageFont.truetype(str(ROOT / "assets/fonts/GeistMono-500.ttf"), 18)
    for i, f in enumerate(images):
        tile = Image.open(f).convert("RGB")
        t = int(i * every)
        ImageDraw.Draw(tile).text((8, 6), f"{t // 60}:{t % 60:02d}", font=font, fill="white", stroke_width=3, stroke_fill="black")
        sheet.paste(tile, (i % cols * w, i // cols * h))
    sheet.save(out)


# ---------------------------------------------------------------- checks


def check_output(video: Path, expected: list[Shown], work: Path, warnings: list[str]) -> str:
    """Transcribe the finished film and compare words and times with what the captions claim."""
    words = tk.transcribe(tk.load_wav(video), work / "check")
    want = tk.tokenize([s.text for s in expected])
    heard = tk.tokenize([w.text for w in words], frozenset(t.text for t in want if len(t.text) > 4))
    matcher = tk.difflib.SequenceMatcher(a=[t.text for t in want], b=[t.text for t in heard], autojunk=False)
    offsets, hits = [], 0
    for a, b, n in matcher.get_matching_blocks():
        hits += n
        offsets += [words[heard[b + k].first].start - expected[want[a + k].first].start for k in range(n)]
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        wanted, got = [t.text for t in want[i1:i2]], [t.text for t in heard[j1:j2]]
        if tag != "equal" and (tk._numbers(want[i1:i2]) or tk._numbers(heard[j1:j2])):
            at = expected[want[min(i1, len(want) - 1)].first].start
            warnings.append(f"CHECK NUMBER at {at:.1f}s of the output: captions say {' '.join(wanted) or '(nothing)'}, second listen hears {' '.join(got) or '(nothing)'}")
    off = np.array(offsets or [99.0])
    if hits < 0.93 * len(want) or abs(np.median(off)) > 0.25:
        warnings.append("captions and voice do not agree well in the finished file: watch it before publishing")
    return f"{hits}/{len(want)} caption words heard in the output; caption timing offset median {np.median(off):+.2f}s, 95% within {np.percentile(abs(off), 95):.2f}s"


def clock(t: float) -> str:
    return f"{int(t // 60)}:{t % 60:05.2f}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("recording", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--focus", type=float, nargs=2, default=(0.5, 0.4), metavar=("X", "Y"), help="where the face is, 0..1 of the spare width and height (default 0.5 0.4)")
    parser.add_argument("--zoom", type=float, default=1.0, help="crop tighter, e.g. 1.4 if the face is small")
    parser.add_argument("--edit-dir", type=Path, default=ROOT / "edit", help="where face.json and face-captions.json go")
    parser.add_argument("--work-dir", type=Path, default=ROOT / "build/face")
    parser.add_argument("--script-captions", action="store_true", help="caption the script's wording instead of whisper's hearing of an accent; the end card says so")
    args = parser.parse_args()
    began = time.time()
    if not args.recording.is_file():
        raise SystemExit(f"{args.recording}: no such file")
    if args.zoom < 1:
        raise SystemExit("--zoom must be 1 or more")
    work, edit_dir, out = args.work_dir.resolve(), args.edit_dir.resolve(), args.output.resolve()
    for d in (work, edit_dir, out.parent):
        d.mkdir(parents=True, exist_ok=True)
    warnings: list[str] = []
    notes: list[str] = []

    def stage(text: str) -> None:
        print(f"[{time.time() - began:5.1f}s] {text}", flush=True)

    stage("reading the recording")
    ingest(args.recording, work, tuple(args.focus), args.zoom)
    clean = remove_lag(read_audio(work / "clean.wav"), read_audio(work / "raw.wav"))
    length = min(len(clean) / SR, duration(work / "camera-full.mp4"))
    stage(f"transcribing {clock(length)}")
    low = tk.load_wav(work / "raw.wav", "highpass=f=80")  # whisper hears the untouched voice better than the denoised one
    script = tk.load_script((ROOT / "voice/narration.txt").read_text())
    reading = transcript(args.recording, low, script, work)
    words, spoken, where = reading.words, reading.spoken, reading.where

    # Sort every attempt into kept and dropped.
    chosen: list[tuple[int, tk.Take]] = []
    missing, dropped, kept_lines = [], [], []
    for i, sent in enumerate(script.sentences):
        options, take = reading.options[i], reading.chosen[i]
        for t in options:
            if t is not take and not (take and set(t.parts) <= set(take.parts)):
                said = " ".join(words[w].text for a, b in t.parts for w in range(spoken[a].first, spoken[b].last + 1))
                dropped.append(f"{clock(words[spoken[t.parts[0][0]].first].start)}  {'complete' if t.complete else 'partial '}  {said}")
        if take is None:
            missing.append(sent.text)
            continue
        chosen.append((i, take))
        begin = words[spoken[take.parts[0][0]].first].start
        number = len(options)
        kept_lines.append(f"{clock(begin)}  take {options.index(take) + 1}/{number}  {sent.text}")
        if not take.complete:
            warnings.append(f'INCOMPLETE ({take.coverage:.0%} of the words found): "{sent.text}"')
    if len(chosen) < len(script.sentences) / 2:
        raise SystemExit(f"only {len(chosen)} of {len(script.sentences)} script lines found: is this the right recording?")

    pieces: list[tuple[int, int, float]] = []
    paragraph = None
    for i, take in chosen:
        sent = script.sentences[i]
        gap = GAP_PARAGRAPH if paragraph is not None and sent.paragraph != paragraph else GAP_SENTENCE
        paragraph = sent.paragraph
        for a, b in take.parts:
            pieces.append((spoken[a].first, spoken[b].last, gap))
            gap = GAP_RESTART

    quiet = tk.quiet_intervals(low)
    tempo = 1.0
    for squeeze in (1.0, 0.75, 0.5):
        cut = plan_cut(pieces, words, quiet, length, squeeze)
        voice_end = max(t[1] for t in cut.word_times.values())
        if voice_end + END_HOLD <= LIMIT:
            break
    if squeeze < 1:
        warnings.append(f"pauses shortened to {squeeze:.0%} to fit under 5:00")
    if voice_end + END_HOLD > LIMIT:
        tempo = voice_end / (LIMIT - END_HOLD)
        if tempo > MAX_TEMPO:
            raise SystemExit(f"the kept takes run {clock(voice_end)}: too long for 5:00 even after trimming. Cut a paragraph or read faster.")
        warnings.append(f"voice and camera sped up x{tempo:.3f} (same pitch) to fit under 5:00")
        cut.word_times = {k: (a / tempo, b / tempo) for k, (a, b) in cut.word_times.items()}
        voice_end /= tempo

    stage("cutting voice and camera")
    voice, loud = master(cut_audio(clean, cut.clips), work, tempo)
    camera = cut_camera(cut.clips, work, tempo)

    # A second listen with more context per window settles words the first one misheard.
    stage("listening again to the cut")
    again = tk.tokenize([w.text for w in tk.transcribe(tk.load_wav(voice), work / "again", target=12.0)], script.vocabulary)
    confirmed = {p for t, p in zip(again, tk.align(again, script)) if p >= 0 and t.text == script.tokens[p].text}
    for i, take in chosen:
        sent = script.sentences[i]
        digits = {p for p in range(sent.first, sent.last + 1) if script.tokens[p].is_number or script.tokens[p].text in tk.NUMERIC_WORDS}
        for wrong in take.wrong_numbers:
            second = "a second listen agrees with the script, so check by ear" if digits <= confirmed else "a second listen does not hear the script's numbers either"
            warnings.append(f'NUMBER DIFFERS FROM SCRIPT: {wrong}; {second}: "{sent.text}"')

    shown: list[Shown] = []
    for i, take in chosen:
        before = len(shown)
        as_heard = spoken_words(take, script.sentences[i], spoken, where, script, words, cut.word_times, confirmed, notes)
        shown += as_heard
        said, wanted = " ".join(s.text for s in shown[before:]), script.sentences[i].text
        if [t.text for t in tk.tokenize(said.split())] != [t.text for t in tk.tokenize(wanted.split())]:
            notes.append(f'wording differs: said "{said}" / script "{wanted}"')
        if args.script_captions:
            shown[before:] = script_words(take, script.sentences[i], spoken, where, script, cut.word_times)
    shown = merge_display(shown)
    captions = captions_lib.phrases([s.text for s in shown], [(s.start, s.end) for s in shown])
    heard: dict[int, float] = {}
    for s in shown:
        if s.script:
            heard.setdefault(s.script[0], s.start)
    old_edit = json.loads((ROOT / "edit/narrated.json").read_text())
    old_captions = json.loads((ROOT / old_edit["captions"]).read_text())
    face = retime(old_edit, old_captions, script, heard, voice_end, warnings)
    if args.script_captions:
        for card in face["cards"]:
            if card.get("note") == END_NOTE:
                card["note"] += SCRIPT_CAPTIONS_NOTE
    for text in [*json.dumps(face["cards"], ensure_ascii=False).split('"'), *(la["text"] for la in face["labels"])]:
        if AI_VOICE.search(text):
            raise SystemExit(f"a card still claims an AI voice: {text}")
    for c in captions:
        if AI_VOICE.search(c["text"]):
            warnings.append(f'caption mentions AI: "{c["text"]}"')
    face["captions"] = os.path.relpath(edit_dir / "face-captions.json", ROOT)
    face["voice"] = os.path.relpath(voice, ROOT)
    (edit_dir / "face-captions.json").write_text(json.dumps(captions, indent=1, ensure_ascii=False) + "\n")
    (edit_dir / "face.json").write_text(json.dumps(face, indent=1, ensure_ascii=False) + "\n")

    stage("rendering cards and captions")
    compose.STILLS, compose.WORK = work / "stills", work
    shutil.rmtree(compose.STILLS, ignore_errors=True)
    subprocess.run(["node", "capture/stills.mjs", str(edit_dir / "face.json"), str(compose.STILLS)], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    caption_clearance(len(captions), warnings)
    total = face["segments"][-1]["until"]
    with ThreadPoolExecutor(2) as pool:
        stage("rendering shots")
        joined_job = pool.submit(render_segments, face, work)
        track_job = pool.submit(compose.caption_track, captions, 0.0, total)
        joined, track = joined_job.result(), track_job.result()
    large, start = [], 0.0
    for seg in face["segments"]:
        if seg.get("card") in LARGE_CARDS:
            large.append((start, seg["until"]))
        start = seg["until"]
    stage("compositing")
    composite(joined, track, camera, voice, large, total, out, work)
    final = duration(out)
    if final >= 300:
        raise SystemExit(f"{out} is {clock(final)}: over the 5:00 limit")
    stage("checking the result")
    verdict = check_output(out, shown, work, warnings)
    sheet = out.with_name(out.stem + "-contact-sheet.png")
    contact_sheet(out, sheet, work)

    lines = [
        "", "REVIEW", f"  output         {out}", f"  duration       {clock(final)} (limit 5:00)", f"  loudness       {loud:.1f} LUFS",
        f"  contact sheet  {sheet}", f"  check          {verdict}", f"  lines          {len(chosen)} of {len(script.sentences)} kept, {len(dropped)} takes dropped",
        "", f"KEPT (time in the recording) [{len(kept_lines)}]", *(f"  {x}" for x in kept_lines),
        "", f"DROPPED [{len(dropped)}]", *(f"  {x}" for x in dropped),
        "", f"SCRIPT LINES NOT FOUND [{len(missing)}]", *(f"  {x}" for x in missing),
        "", f"NOTES [{len(notes)}]", *(f"  {x}" for x in dict.fromkeys(notes)),
        "", "!" * 72 if warnings else "", f"WARNINGS [{len(warnings)}]", *(f"  !! {x}" for x in warnings), "!" * 72 if warnings else "",
        f"finished in {time.time() - began:.0f}s",
    ]
    report = "\n".join(lines)
    out.with_name(out.stem + "-report.txt").write_text(report + "\n")
    print(report)


if __name__ == "__main__":
    main()
