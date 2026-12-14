"""Writes index.html from cues.json: one host per scene, the captions host on top, every voice line
at its offset, and the score under the voice. Lead-owned; scene agents never edit index.html."""
import json

c = json.load(open("cues.json"))
T = c["duration"]
SFX = json.load(open("voice/sfx.json")) if __import__("os").path.exists("voice/sfx.json") else []
hosts, voices, sfx = [], [], []
for i, s in enumerate(c["scenes"]):
    hosts.append(f'      <div id="{s["scene"]}" data-composition-id="{s["scene"]}" data-composition-src="{s["file"]}" data-start="{s["start"]}" data-duration="{s["duration"]}" data-track-index="{i % 2}" data-track-kind="graphics" data-width="1920" data-height="1080" style="z-index:{i + 1}"></div>')
    for l in s["lines"]:
        voices.append(f'      <audio id="vo-{l["id"]}" class="clip" src="assets/voice/{l["id"]}.wav" data-start="{l["global_start"]}" data-duration="{l["duration"]}" data-track-index="10" data-volume="1" data-audio-group="voiceover"></audio>')
for e in SFX:
    sfx.append(f'      <audio id="sfx-{e["id"]}" class="clip" src="assets/sfx/{e["file"]}" data-start="{e["start"]}" data-duration="{e["duration"]}" data-track-index="12" data-volume="{e["volume"]}"></audio>')
doc = f'''<!doctype html>
<html lang="en" data-composition-variables='[
  {{"id":"color-parchment","type":"color","label":"Parchment ground","default":"#F2E8D5"}},
  {{"id":"color-ink","type":"color","label":"Ink","default":"#0E1440"}},
  {{"id":"color-ultramarine","type":"color","label":"Ultramarine accent","default":"#1E3BD6"}}
]'>
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1920, height=1080" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script>
    <style>
      @font-face {{ font-family: "Geist"; src: url("assets/fonts/Geist-Variable.woff2") format("woff2"); font-weight: 100 900; font-style: normal; }}
      @font-face {{ font-family: "Geist Mono"; src: url("assets/fonts/GeistMono-Variable.woff2") format("woff2"); font-weight: 100 900; font-style: normal; }}
      @font-face {{ font-family: "Instrument Serif"; src: url("assets/fonts/InstrumentSerif-Regular.woff2") format("woff2"); font-weight: 400; font-style: normal; }}
      @font-face {{ font-family: "Instrument Serif"; src: url("assets/fonts/InstrumentSerif-Italic.woff2") format("woff2"); font-weight: 400; font-style: italic; }}
      :root {{
        --parchment: var(--color-parchment, #F2E8D5);
        --ink: var(--color-ink, #0E1440);
        --ultramarine: var(--color-ultramarine, #1E3BD6);
      }}
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ margin: 0; width: 1920px; height: 1080px; overflow: hidden; background: var(--parchment); }}
      body {{ font-family: "Geist", sans-serif; -webkit-font-smoothing: antialiased; }}
      #root {{ position: relative; width: 1920px; height: 1080px; overflow: hidden; background: var(--parchment); }}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="{T}" data-width="1920" data-height="1080">
{chr(10).join(hosts)}
      <div id="captions" data-composition-id="captions" data-composition-src="compositions/captions.html" data-start="0" data-duration="{T}" data-track-index="3" data-track-kind="captions" data-width="1920" data-height="1080" style="z-index:50"></div>
{chr(10).join(voices)}
{chr(10).join(sfx)}
      <audio id="bgm" class="clip" src="assets/bgm/score.wav" data-start="0" data-duration="{T}" data-track-index="11" data-volume="0.14" data-fade-in="0.4" data-fade-out="2.5" data-fx-carve="{{&quot;enabled&quot;:true,&quot;sources&quot;:[&quot;voiceover&quot;],&quot;strength&quot;:0.8}}"></audio>
    </div>
    <script>
      window.__timelines = window.__timelines || {{}};
      window.__timelines["main"] = gsap.timeline({{ paused: true }});
    </script>
  </body>
</html>
'''
open("index.html", "w").write(doc.replace("\n\n      <audio id=\"bgm\"", "\n      <audio id=\"bgm\""))
print("index.html:", len(hosts), "scenes,", len(voices), "voice clips,", len(sfx), "sfx, duration", T)
