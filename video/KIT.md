# Build kit: how every scene in this film is written

Read `SPEC.md` first (look, motion, shots, facts, banned list). This file is the mechanics. The
reference scene is `compositions/open.html`: copy its structure, type and motion.

## Files you own
Only `compositions/<your-scene>.html` (and, if you truly need a new still, `assets/<your-scene>/...`).
Never edit `index.html`, `SPEC.md`, `KIT.md`, `cues.json`, `compositions/captions.html`, other
scenes, `assets/screens/*`, or `assets/lib/*`. The host for your scene already exists in `index.html`
with the right `data-start` / `data-duration`. Do NOT render the full film.

## Skeleton
```html
<template>
  <style>
    @font-face { font-family: "Geist"; src: url("assets/fonts/Geist-Variable.woff2") format("woff2"); font-weight: 100 900; font-style: normal; }
    @font-face { font-family: "Geist Mono"; src: url("assets/fonts/GeistMono-Variable.woff2") format("woff2"); font-weight: 100 900; font-style: normal; }
    @font-face { font-family: "Instrument Serif"; src: url("assets/fonts/InstrumentSerif-Regular.woff2") format("woff2"); font-weight: 400; font-style: normal; }
    @font-face { font-family: "Instrument Serif"; src: url("assets/fonts/InstrumentSerif-Italic.woff2") format("woff2"); font-weight: 400; font-style: italic; }
    #root { position: absolute; inset: 0; overflow: hidden; background: #F2E8D5; }
    /* every id is prefixed with the scene id: #ask-cam, #ask-cursor ... */
  </style>
  <div id="root" data-composition-id="SCENE" data-width="1920" data-height="1080" data-duration="DUR">
    <!-- timed children: class="clip" data-start data-duration data-track-index, a stable id -->
  </div>
  <script>
    const tl = gsap.timeline({ paused: true });
    // tl.fromTo(...) (never .from); positions are LOCAL seconds from 0
    window.__timelines["SCENE"] = tl;
  </script>
</template>
```
- Scene ids, starts and durations: `cues.json` (`scenes[].scene`, `.start`, `.duration`). Times inside a
  scene are local (0 = the scene's start). `cues.json` gives each spoken word's LOCAL time `t` (and
  `end`). Land a reveal 0-0.15 s before the word that names it. Hard-code those numbers; never read
  files at runtime. Whisper wrote numerals (2005, 284, 0.61): same words as SCRIPT.txt.
- No `Math.random`, `Date`, timers, fetch. No `repeat: -1`. Never tween `display`/`visibility` on a
  `.clip`; animate a child or its opacity. No CSS `transform` on an element GSAP transforms.
- Text ≥ 28 px (captured UI pushed so its text reads ≥ 26 px). Keep content inside x 96-1824, y 54-900
  (the caption pill lives at x 220-1700, y 940-1030).
- A layout value you can only know after fonts load (a word's position) may be a GSAP function value
  (`x: () => ...`) using offsetLeft/offsetTop, as `open.html` does; never measure at build time.

## Real screens and the camera
`assets/screens/*.png` are 3840x2160 captures of a 1920x1080 page at DPR 2 (live site, light theme,
captured by `capture/capture.js`). `assets/screens/boxes.json` holds, per shot, the CSS-pixel box
`[x, y, w, h]` (viewport coordinates) of every visible text leaf: look up the text you frame there
(`jq -r '."check-result".text[] | "\(.box) \(.t)"' assets/screens/boxes.json`) and confirm by viewing
the PNG. Full-page captures for long pans: `check-result-full.png`, `abstain-full.png`,
`benchmark-full.png`, `method-full.png`, `parity-full.png`, `landing-full.png` (3840 wide).

Available: `landing, landing-footer, check-idle, check-typing, check-typed, check-loading,
check-loading2, check-result-top, check-result, check-timeline, check-graph, check-evidence,
asof-2026, asof-2016-moving, asof-2010-moving, asof-2005, asof-2005-verdict, asof-2005-evidence,
asof-2005-top, abstain-typed, abstain-loading, abstain-result-top, abstain-result, benchmark,
benchmark-1, benchmark-2, benchmark-3, method, method-1, method-2, parity, parity-1, parity-2,
gh-pr-1623, gh-pr-1624, gh-issue-1597, gh-issue-1598, gh-issue-1597-approved,
gh-issue-1598-approved, gh-repo` (the gh-* shots are not in boxes.json: read them off the PNG).

```html
<div id="SCENE-cam" class="clip" data-start="0" data-duration="DUR" data-track-index="1" style="position:absolute;left:0;top:0;width:1920px;height:1080px;transform-origin:0 0">
  <img id="SCENE-shot" src="assets/screens/check-result.png" style="position:absolute;left:0;top:0;width:1920px;height:1080px" alt="" />
</div>
```
Camera to a region (CSS px of the page), keeping it centred; scale ≤ 2.0 (captures stay sharp to 2x).
Aim the region's centre at y ≈ 470 so it clears the caption pill:
```js
const frame = (x, y, w, h, max = 2) => {
  const s = Math.min(max, 1920 / w, 900 / h);
  return { scale: s, x: (1920 - w * s) / 2 - x * s, y: (940 - h * s) / 2 - y * s };
};
tl.set("#SCENE-cam", { x: 0, y: 0, scale: 1 }, 0);
tl.to("#SCENE-cam", { ...frame(400, 180, 1000, 560), duration: 1.0, ease: "power2.inOut" }, 3.7);
```
Hold still while the viewer reads; move again on the next cue. Swapping between two captures of the
same page (e.g. typed → loading): stack both `<img>` in the camera and cut or crossfade opacity on
the click frame, so the camera framing carries across.

A page that "builds": put rectangles of the page's own ground colour (`#F2E8D5` parchment, `#0E1440`
ink panel, `#FBF7EE` card) over regions of the capture and lift them in reading order (opacity or
`clip-path: inset()`). Never invent UI that is not in the capture. When you rebuild a component at
large size (allowed: it reads better than an upscale), copy its exact text and values from the capture
and match the site: ink panel `#0E1440` with parchment text, cards `#FBF7EE` with a 1 px
`rgba(14,20,64,.10)` border and radius 12 px, ultramarine `#1E3BD6` chips ("CITED") with white mono
text, Geist Mono eyebrows, Instrument Serif headings.

Highlighting a real line of the capture: an ultramarine underline (`#1E3BD6`, 4 px, scaleX 0→1 from
the left, 0.4 s `power2.out`) or a parchment-ground mask that dims everything but the line to 35 %.
No boxes, no glows, no arrows.

## Cursor (64 px, enters from off-frame, clicks cause the next thing on the same frame)
```html
<svg id="SCENE-cursor" class="clip" data-start="A" data-duration="B" data-track-index="5" width="64" height="64" viewBox="0 0 32 32" style="position:absolute;left:0;top:0;filter:drop-shadow(0 6px 10px rgba(14,20,64,.35))">
  <path d="M6 3 L6 26 L12 20.5 L16 29 L20 27.2 L16.2 19 L24 19 Z" fill="#fff" stroke="#0E1440" stroke-width="1.6" stroke-linejoin="round"/>
</svg>
```
The tip is at (6,3) in the 32-unit box = (12, 6) px. Move with `x`/`y` (`power3.inOut`, 0.6-0.9 s).
The cursor lives OUTSIDE the camera (in frame pixels): convert a page point with the camera's current
scale/x/y. Click: `tl.to(cursor, {scale: 0.86, duration: 0.08, transformOrigin: "12px 6px"}, t).to(cursor, {scale: 1, duration: 0.08}, t + 0.08)`
and fire the UI change at `t`. Report every click's LOCAL time (the lead places the click sound).

## Titles
Each word its own span (`<span class="w">word</span>`), then:
```js
tl.fromTo("#SCENE-title .w", { opacity: 0, filter: "blur(8px)" }, { opacity: 1, filter: "blur(0px)", duration: 0.18, stagger: 0.08, ease: "power2.out" }, t);
```
Display: `font-family: "Instrument Serif"; font-weight: 400; letter-spacing: -0.025em; line-height: 1.02`.
Accent word: `font-style: italic` in `#1E3BD6` on parchment, `#9DB0FF` on ink. Eyebrow/data:
`"Geist Mono"` 500, uppercase, 28 px, tracking 0.06em. Landed titles never move.

## Check your work (required before you report)
From `video/`:
- `npx --yes hyperframes@0.8.217 lint` and `npx --yes hyperframes@0.8.217 check --json` (0 errors in your file).
- `npx --yes hyperframes@0.8.217 snapshot --no-end --at <GLOBAL times>` (global = scene start + local
  time; e.g. ask at local 2.0 → `--at 8.9`). Snapshot every cue moment and both seams (start + 0.05,
  end − 0.05), then LOOK at the contact sheet it prints (Read the .jpg). Fix what reads wrong, snapshot
  again. Only one heavy job at a time on this Mac: no renders, no parallel snapshot loops.
- Report: what each beat shows (with local times), every click time, the snapshot path, any deviation
  from SPEC and why.
