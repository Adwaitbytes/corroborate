"""Builds cues.json: scenes with start/duration, the voice lines they hold, and every spoken word
in the scene's LOCAL seconds (whisper.cpp word timings from voice/words/<id>.json)."""
import json
import subprocess

FPS = 30
# scene id, start (global s), duration (s), [(line id, global start s)]
SCENES = [
    ("open",    0.0,  6.9,  [("l01", 0.30)]),
    ("ask",     6.9,  9.0,  [("l02", 7.15)]),
    ("verdict", 15.9, 13.4, [("l03", 16.15), ("l04", 24.80)]),
    ("asof",    29.3, 5.3,  [("l05", 29.55)]),
    ("abstain", 34.6, 5.4,  [("l06", 34.85)]),
    ("prereg",  40.0, 11.4, [("l07", 40.30)]),
    ("result",  51.4, 10.2, [("l08", 51.65)]),
    ("proof",   61.6, 15.8, [("l09", 61.85)]),
    ("close",   77.4, 9.6,  [("l10", 77.75)]),
]
# whisper spellings fixed to the script's own words; numbers stay as numerals (2005, 284, 0.61),
# which is how the captions print them
SPELL = {"chromocontroscopy": "chromoscopy", "pre-registered": "preregistered", "self-graph": "SelfGraph"}


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True, check=True)
    return round(float(out.stdout.strip()), 3)


scenes = []
for scene, start, dur, lines in SCENES:
    entry = {"scene": scene, "file": f"compositions/{scene}.html", "start": start, "duration": dur, "lines": [], "words": []}
    for lid, gstart in lines:
        d = duration(f"assets/voice/{lid}.wav")
        entry["lines"].append({"id": lid, "global_start": gstart, "local_start": round(gstart - start, 2), "duration": d})
        tx = json.load(open(f"voice/words/{lid}.json"))["transcription"]
        for seg in tx:
            w = seg["text"].strip()
            if not w:
                continue
            bare = w.strip(",.?:;!")
            said = SPELL.get(bare, bare)
            entry["words"].append({
                "line": lid, "w": said, "p": w[len(bare):] if w.startswith(bare) else "",
                "t": round(gstart - start + seg["offsets"]["from"] / 1000, 2),
                "end": round(gstart - start + seg["offsets"]["to"] / 1000, 2),
            })
        assert gstart + d <= start + dur + 0.01, f"{lid} overruns {scene}"
    scenes.append(entry)

total = round(SCENES[-1][1] + SCENES[-1][2], 2)
json.dump({"duration": total, "fps": FPS, "frames": round(total * FPS), "scenes": scenes}, open("cues.json", "w"), indent=1)
for s in scenes:
    print(f'{s["scene"]:8} {s["start"]:5.1f} +{s["duration"]:4.1f}  ' + " | ".join(f'{l["id"]}@{l["local_start"]} ({l["duration"]}s)' for l in s["lines"]))
print("total", total)
