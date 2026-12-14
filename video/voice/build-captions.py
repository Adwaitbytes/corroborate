"""Writes compositions/captions.html from cues.json: burned-in captions for muted autoplay.
Phrases of up to 7 words on an ink pill at the bottom centre; each word lights on its own cue."""
import html
import json

cues = json.load(open("cues.json"))
TOTAL = cues["duration"]
MAX_WORDS = 7

SCRIPT = {l["id"]: l["text"].split() for l in json.load(open("voice/lines.json"))["lines"]}


def norm(x):
    return "".join(ch for ch in x.lower() if ch.isalnum())


words = []
for s in cues["scenes"]:
    ptr = {}
    for k, w in enumerate(s["words"]):
        text, punct = w["w"], w.get("p", "")
        if any(ch.isdigit() for ch in text):
            # A numeral stands for several script words: punctuate it like the last of them.
            tokens = SCRIPT[w["line"]]
            i = ptr.get(w["line"], 0)
            nxt = s["words"][k + 1]["w"] if k + 1 < len(s["words"]) and s["words"][k + 1]["line"] == w["line"] else None
            end = next((j for j in range(i, min(i + 8, len(tokens))) if nxt and norm(tokens[j]) == norm(nxt)), None)
            if end is None and nxt is None:
                end = len(tokens)
            if end is not None and end > i:
                last = tokens[end - 1]
                punct = last[len(last.rstrip(",.?:;!")):]
                ptr[w["line"]] = end
        # Take casing and punctuation from the script line (whisper drops sentence breaks), keep
        # whisper's numerals ("284" reads better than "two hundred eighty-four" in a caption).
        tokens = SCRIPT[w["line"]]
        i = ptr.get(w["line"], 0)
        if not any(ch.isdigit() for ch in text):
            for j in range(i, min(i + 6, len(tokens))):
                if norm(tokens[j]) == norm(text):
                    tok = tokens[j]
                    core = tok.rstrip(",.?:;!")
                    text, punct = core, tok[len(core):]
                    ptr[w["line"]] = j + 1
                    break
        words.append({"w": text, "p": punct, "t": round(s["start"] + w["t"], 2), "end": round(s["start"] + w["end"], 2), "line": w["line"]})

groups, cur = [], []
for i, w in enumerate(words):
    cur.append(w)
    nxt = words[i + 1] if i + 1 < len(words) else None
    # words left in this sentence after w: never strand one or two of them on their own pill
    left = 0
    for v in words[i + 1:]:
        if v["line"] != w["line"]:
            break
        left += 1
        if v["p"] in (".", "?", ":", "!"):
            break
    breaks = w["p"] in (".", "?", ":", "!") or (w["p"] == "," and len(cur) >= 3) or (len(cur) >= MAX_WORDS and left > 2)
    if nxt is None or nxt["line"] != w["line"] or breaks:
        groups.append(cur)
        cur = []

items, tweens = [], []
for gi, g in enumerate(groups):
    start = round(max(0.0, g[0]["t"] - 0.06), 2)
    nxt_start = groups[gi + 1][0]["t"] - 0.06 if gi + 1 < len(groups) else TOTAL
    # Hold through short gaps inside a line; clear the frame in pauses between lines.
    same_line = gi + 1 < len(groups) and groups[gi + 1][0]["line"] == g[-1]["line"]
    end = nxt_start if same_line else min(nxt_start, g[-1]["end"] + 0.35)
    dur = round(min(end, TOTAL) - start, 2)
    spans = []
    for wi, w in enumerate(g):
        wid = f"cap-w{gi}-{wi}"
        spans.append(f'<span class="cap-w" id="{wid}">{html.escape(w["w"] + w["p"])}</span>')
        on = round(w["t"] - 0.03, 2)
        off = round((g[wi + 1]["t"] - 0.03) if wi + 1 < len(g) else start + dur - 0.05, 2)
        off = round(max(off, on + 0.09), 2)  # never start fading before the light-up has finished
        tweens.append(f'    lit("#{wid}", {on}, {off});')
    items.append(
        f'    <div id="cap-g{gi}" class="clip cap-row" data-start="{start}" data-duration="{dur}" data-track-index="1"><p class="cap-pill">{" ".join(spans)}</p></div>'
    )

doc = f'''<template>
  <style>
    @font-face {{ font-family: "Geist"; src: url("assets/fonts/Geist-Variable.woff2") format("woff2"); font-weight: 100 900; font-style: normal; }}
    #root {{ position: absolute; inset: 0; overflow: hidden; pointer-events: none; }}
    .cap-row {{ position: absolute; left: 0; right: 0; bottom: 58px; display: flex; justify-content: center; }}
    .cap-pill {{ margin: 0; padding: 12px 26px 14px; border-radius: 22px; background: rgba(14, 20, 64, 0.94);
      box-shadow: 0 0 0 1px rgba(242, 232, 213, 0.10), 0 18px 40px -18px rgba(14, 20, 64, 0.55);
      font-family: "Geist", sans-serif; font-weight: 600; font-size: 44px; line-height: 1.2; letter-spacing: -0.015em;
      color: #f2e8d5; white-space: nowrap; }}
    .cap-w {{ display: inline-block; padding: 0 0.12em; margin: 0 -0.06em; border-radius: 10px; opacity: 0.45; }}
  </style>
  <div id="root" data-composition-id="captions" data-width="1920" data-height="1080" data-duration="{TOTAL}">
{chr(10).join(items)}
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    // A word lights on its cue (ultramarine chip) and stays spoken-bright after it hands off.
    const lit = (sel, on, off) => {{
      tl.fromTo(sel, {{ opacity: 0.45, backgroundColor: "rgba(30, 59, 214, 0)" }}, {{ opacity: 1, backgroundColor: "rgba(30, 59, 214, 1)", duration: 0.08, ease: "none" }}, on);
      tl.fromTo(sel, {{ backgroundColor: "rgba(30, 59, 214, 1)" }}, {{ backgroundColor: "rgba(30, 59, 214, 0)", duration: 0.08, ease: "none", immediateRender: false }}, off);
    }};
{chr(10).join(tweens)}
    window.__timelines["captions"] = tl;
  </script>
</template>
'''
open("compositions/captions.html", "w").write(doc)
print(len(groups), "caption groups,", len(words), "words")
