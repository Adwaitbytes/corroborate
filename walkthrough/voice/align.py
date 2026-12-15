"""Time the narration script's own words with whisper.cpp word timings, then group them into caption phrases.

whisper gives times; narration.txt gives the spelling (whisper hears "Colovate" for Corroborate and loops on
one stretch, which is re-transcribed separately and spliced in). Usage:
  python3 voice/align.py voice/words/narration.json voice/words/patch-86-112.json 86 112 > edit/captions.json
"""

import difflib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_WORDS = 7
MIN_SHOW = 1.1
# Display forms for words spoken one way and read better another way.
DISPLAY = [("P ninety-five,", "p95"), ("56.7 percent", "56.7%"), ("95 percent", "95%")]


def whisper_words(path: Path, offset: float = 0.0) -> list[tuple[float, float, str]]:
    data = json.loads(path.read_text())
    out = []
    for seg in data["transcription"]:
        text = seg["text"].strip()
        if text:
            out.append((offset + seg["offsets"]["from"] / 1000, offset + seg["offsets"]["to"] / 1000, text))
    return out


def norm(word: str) -> str:
    return re.sub(r"[^a-z0-9]", "", word.lower())


def phrases(words: list[str], times: list[tuple[float, float]]) -> list[dict]:
    """Group timed words into caption phrases."""
    # Sentences first; long ones split into balanced chunks of at most MAX_WORDS; tiny ones join a neighbour.
    sentences: list[list[int]] = [[]]
    for i, w in enumerate(words):
        sentences[-1].append(i)
        if w.endswith((".", "?", "!", ":")):
            sentences.append([])
    sentences = [s_ for s_ in sentences if s_]
    merged: list[list[int]] = []
    for sent in sentences:
        if merged and (len(sent) <= 2 or len(merged[-1]) <= 2) and len(merged[-1]) + len(sent) <= MAX_WORDS:
            merged[-1] += sent
        else:
            merged.append(sent)
    out: list[dict] = []
    for sent in merged:
        n_chunks = -(-len(sent) // MAX_WORDS)
        size = -(-len(sent) // n_chunks)
        for c in range(0, len(sent), size):
            chunk = sent[c : c + size]
            out.append({"start": times[chunk[0]][0], "end": times[chunk[-1]][1], "text": " ".join(words[i] for i in chunk)})
    for k, p in enumerate(out):
        nxt = out[k + 1]["start"] if k + 1 < len(out) else p["end"] + 1.0
        p["end"] = round(max(p["end"] + 0.15, min(p["start"] + MIN_SHOW, nxt - 0.05)) if nxt - 0.05 > p["end"] else p["end"], 3)
        p["end"] = round(min(p["end"], nxt - 0.03), 3)
        p["start"] = round(p["start"], 3)
    return out


def main() -> None:
    full = whisper_words(Path(sys.argv[1]))
    if len(sys.argv) > 2:
        patch_from, patch_to = float(sys.argv[3]), float(sys.argv[4])
        patch = [w for w in whisper_words(Path(sys.argv[2]), patch_from) if w[0] < patch_to]
        full = [w for w in full if w[0] < patch_from] + patch + [w for w in full if w[0] >= patch_to]
    script = (ROOT / "voice" / "narration.txt").read_text()
    for spoken, shown in DISPLAY:
        script = script.replace(spoken, shown)
    words = script.split()
    a = [norm(w) for w in words]
    b = [norm(w[2]) for w in full]
    times: list[tuple[float, float] | None] = [None] * len(words)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                times[i1 + k] = full[j1 + k][:2]
        elif j2 > j1:
            # Replaced or misheard words: spread the whisper span evenly over the script words.
            start, end = full[j1][0], full[j2 - 1][1]
            n = i2 - i1
            for k in range(n):
                times[i1 + k] = (start + (end - start) * k / n, start + (end - start) * (k + 1) / n)
    for k, t in enumerate(times):
        if t is None:
            prev = next((times[j] for j in range(k - 1, -1, -1) if times[j]), (0.0, 0.0))
            times[k] = (prev[1], prev[1] + 0.2)
    json.dump(phrases(words, times), sys.stdout, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
