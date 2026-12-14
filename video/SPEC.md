# SPEC: Corroborate, "Who checked the trials?"

GOAL: a stranger scrolling X with the sound off stops in the first two seconds, ends the film knowing
what Corroborate does (checks a clinical claim against the trials behind it: verdict, graph path,
verbatim dated quotes, "as of", abstention), believes it (every screen and number is real), respects
it (it reports that the graph did not win), and opens corroborate.vercel.app.

OUTPUT: HyperFrames, 1920 x 1080, 30 fps. TIME: 87.0 s x 30 = 2,610 frames. Launch video for social
(the technical walkthrough with face and no AI voice is a separate film Adwait records himself).
Narrated: the voice is the clock (`cues.json` holds every scene's start/duration and every spoken
word's LOCAL time). Voice: Gemini TTS "Despina" (AI voiceover, disclosed in REVIEW.md). Bed: an
original Lyria score, `assets/bgm/score.wav`, at 0.14 under the voice. Burned-in captions
(`compositions/captions.html`, generated from cues by `voice/build-captions.py`) sit on top of
every scene, bottom centre.

## LOOK (the site's own world, corroborate.vercel.app, light theme)

- **Parchment** ground `#F2E8D5` (the site's page), deeper desk `#E9DEC7`, cards `#FBF7EE` with
  `0 0 0 1px rgba(14,20,64,.08)` and a layered shadow `0 50px 110px -40px rgba(14,20,64,.45)`.
- **Ink** `#0E1440` (the site's bands and verdict panel; text on parchment). Muted ink `rgba(14,20,64,.6)`.
- **Ultramarine** `#1E3BD6`: the one accent (the interactive thing, the word that matters, the
  caption highlight). On ink use `#9DB0FF` for accent text. Parchment `#F2E8D5` is the text on ink.
- **Halftone statuary** (the site's own art, `assets/art/*.webp`: laurel hero, Hippocrates, caryatids,
  colonnade, aqueduct, ruins, amphora; credits in `assets/art/CREDITS.md`). Used whole, never as a
  texture under text, never recoloured.
- **Product**: the real 2x captures in `assets/screens/*.png` (3840x2160 = a 1920x1080 page at DPR 2),
  shown at `width:1920px;height:1080px`, pushed in up to 2.0x. Never tilted in 3D, never a small
  window in a void, never a title over a dimmed screenshot.
- Type: display **Instrument Serif 400 upright** (the site's headline face), tracking -0.025em,
  line-height 1.02; hero 120-168 px, titles 88-110 px. One accent word may be **Instrument Serif
  italic** in ultramarine (`#1E3BD6` on parchment, `#9DB0FF` on ink). Data, labels, eyebrows:
  **Geist Mono 500**, uppercase, tracking 0.06em, never below 28 px. Body and UI: **Geist** 400-600,
  30-44 px. Numbers: Geist 300-400 tabular, or Instrument Serif for a hero number.
- No grain, no vignette, no glows, no gradients except the halftone dot field the site itself uses
  on its ink bands.

## OBJECTS
The product screens; a 64 px macOS-style arrow cursor (white fill, `#0E1440` 1.6 px outline, soft
shadow); the Corroborate mark (two sources converging on one claim, `components/mark.tsx`:
`M3 4.5 10 14M17 4.5 10 14` stroke 1.6 round, dots at (3,4.5) and (17,4.5) r 1.9, ring at (10,15.5)
r 2.6 stroke 1.6, 20-unit box), seen ONCE, on the end card; the halftone statues; one pitch-deck
slide and one generic AI answer in the cold open only (staged props, no real brand).

## MOTION
- Arrive: `expo.out` 0.6-0.8 s. Camera (push, pan): `power2.inOut` 0.8-1.2 s, then HOLD while the UI
  acts. Exits: `power3.in` 0.3-0.4 s.
- Titles: per word, `filter: blur(8px)→0`, opacity 0→1, 0.18 s, 0.08 s apart, no translate. Landed
  titles are dead still (a slow camera drift of ≤3% over a beat is allowed; text never slides).
- Cursor: enters from off-frame, travels `power3.inOut` 0.6-0.9 s, click = scale 1→0.86→1 over
  0.16 s; the UI reacts on the click frame. No click rings.
- Typing: characters appear at 28-40 chars/s with a 2 px ultramarine caret; the final frame of the
  box swaps to the real capture (`check-typed.png`) so the end state is pixel-real.
- Page builds: ground-colour rectangles over the capture lift in reading order (opacity or
  `clip-path: inset()`), as if the result is arriving. Never invent UI.
- Every reveal lands on the word that names it: 0-0.15 s BEFORE the word's `t` in `cues.json`.
- Hard cuts between scenes on the beat; the voice starts 0.25-0.35 s after each cut (already placed).
  Every scene's frame 0 is a complete composed frame; its last 0.3 s is settled.
- Transitions (each used once): flood to ink + push into a word (open → ask: match cut on "trials"),
  page-scroll pan on one capture (verdict), drag-driven crossfade between real states (asof),
  colour flood parchment→ink (prereg → result), whip pan between captures (proof), collapse to the
  mark (close).

## CAPTIONS (safe zone, every scene)
The caption pill occupies up to x 220-1700, y 940-1030 (bottom centre; 37 phrases, 1-8 words). Keep key product text and titles
above y 900. Do not put your own subtitles or lower thirds anywhere. Do not edit captions.html by
hand: regenerate with `python3 voice/build-captions.py` (lead only).

## SHOTS (global seconds; each scene file uses LOCAL seconds from 0; words in `cues.json`)
1. `open` 0-6.9 (BUILT, reference). A pitch-deck slide on the desk at frame 0: "Chromoscopy finds
   more polyps.¹"; the footnote "¹Studies show." lands on "works". Hard cut on "an": a generic AI
   answer streams "Yes. Chromoscopy finds more polyps than conventional endoscopy." On "but" ink
   rises; "Who checked / the trials?" in Instrument Serif parchment; 6.25-6.85 the camera pushes
   into "trials" until it sits centred at (960,540) at 144 px.
2. `ask` 6.9-15.9. MATCH CUT: frame 0 is `check-idle.png` at scale 2 with the headline word
   "trials" centred: camera `{scale: 2, x: -346.8, y: -2}` ("trials" is CSS box [596.6,224,113.6,94]).
   On "Corroborate" (0.47) pull back (1.1 s) to the hero + input. "Ask it a real question" (1.59-2.49):
   the cursor enters and clicks the textarea (~2.4). "Does chromoscopy find more polyps than
   conventional endoscopy?" (3.51-8.2): push to the input (~1.6x); the benchmark question types in
   ("Is total polyp detection higher, lower, or the same when comparing chromoscopy to conventional
   endoscopy?", the real example); end on `check-typed.png`. Cursor clicks "Check claim" as
   "endoscopy" ends (~8.25): swap to `check-loading.png` on the click frame (the button turns
   "Checking"; below the box the ink "CHECKING" panel and skeleton start; `check-loading2.png` is 0.9 s
   later); settle on the loading state, framed so the button and the top of the panel both read.
3. `verdict` 15.9-29.3. The result arrives: `check-result.png` (ink verdict panel left, timeline right)
   builds in reading order; push into the ink panel "Higher" on "higher" (1.54), the line "The evidence
   shows a higher rate with the intervention." readable. "and the path to it" (2.51): pan/push to the
   graph-path card in `check-graph.png` (left rail: "GRAPH PATH / How the claim reached the evidence /
   16 of 16 studies via the graph"; ultramarine card OUTCOME "total number of adenomas detected",
   INTERVENTION "chromoscopy and structure enhancement", COMPARED WITH "second conventional colonoscopy",
   FINDINGS "1 of 16"; then 16 study chips by year). Build it on the words: OUTCOME and INTERVENTION on
   "from the claim" (3.67-4.11), COMPARED WITH and FINDINGS on "through a graph in HydraDB" (4.75-5.74),
   the study chips cascade on "to each study behind it" (6.31-8.14). `check-graph.png` also shows the
   timeline (7 cited chips dark) to the right: one pull-back to show both is allowed.
   l04 at 8.9: "Every quote is word for word" (9.09-10.64): `check-evidence.png`, push into the first
   quote card ("Small adenomas may be missed during colonoscopy, but chromoscopy has been reported to
   enhance detection."); "with the date it was published" (11.04-12.11): the date "28 Aug 2002" and
   the next card's "13 Feb 2004" light. Header "7 cited of 16 studies read" readable once.
4. `asof` 29.3-34.6. The timeline "What the evidence said, and when" (`asof-2026.png`). "Move the date
   back" (0.25-1.29): the cursor grabs the slider thumb and drags left; crossfade the real states
   `asof-2026 → asof-2016-moving → asof-2010-moving → asof-2005` as the thumb passes each year.
   "to 2005" (1.73): "AS OF 2005" and "Published by 31 Dec 2005 · 3 of 16" land. "the later studies
   drop out" (2.82-4.33): push to the hatched "after cutoff" studies, then to the 3 that remain.
5. `abstain` 34.6-40.0. `abstain-typed.png` at frame 0 ("Ivermectin lowers deaths from COVID-19
   compared with placebo." in the box); cursor clicks Check claim at ~0.3; `abstain-loading.png`;
   on "it says so" (2.54) the real result: the panel "No verdict / Insufficient data"
   (`abstain-result.png`), pushed in ~1.7x; "instead of guessing" (3.44-4.23): the reason ("The
   retrieved studies do not answer this comparison...") and "0 cited of 13 studies read".
6. `prereg` 40.0-51.4. The honest turn. "Before any system ran, we preregistered a benchmark"
   (0.32-3.82): `benchmark.png`, the band "Measured on every question, including where we lost." and
   its line "the analysis plan was frozen before any system ran" (push to it on "preregistered").
   "284 questions, from a hundred Cochrane reviews" (4.79-7.8): kinetic numbers on parchment
   ("284 questions", "100 Cochrane reviews", "329 studies", eyebrow "MEDEVIDENCE · ICLR 2026").
   "The graph did not win" (9.06-10.45): colour flood to ink into `benchmark-1.png`'s ink panel;
   "Not supported" lands on "not win".
7. `result` 51.4-61.6. `benchmark-2.png` (the arms table, "Accuracy, recall, cost and speed"; use
   the ACCURACY ± SD column beside the bars, not the macro-F1 column at x≈1106 that reads 57.2 / 61.9).
   "A tuned hybrid search scored 0.61" (0.4-2.36): push to the "Hybrid + reranker" row (60.9 %).
   "Ours, 0.57" (3.45-4.06): the "HydraDB + SelfGraph" row (56.7 %). "The gap isn't significant"
   (5.59-6.47): `benchmark-1.png`, the CI chart (Δ −0.032, 95% CI −0.076 to +0.012, McNemar p 0.16),
   the whisker crossing zero. "retrieval was never the bottleneck" (7.37-9.03): the "Oracle evidence"
   row beside "Hybrid + reranker" (the oracle is less than a point higher).
8. `proof` 61.6-77.4. Paper world, a quick confident run. "What it does well is real" (0.25-1.37):
   title "What it does *well*". "every quote verbatim" (1.81-2.69): "4,606 of 4,606 quotes verbatim".
   "a fifth of a cent per check" (3.53-5.01): "$0.002 per check" (and the real verdict meta "COST
   $0.0023" from `check-result.png`). "Production matches the benchmark, 284 of 284" (5.81-9.61):
   `parity.png` "284 of 284 questions reproduced in production." then `parity-1.png` "No mismatches"
   284/284; the load test card "Two runs, reported as they happened: 260/300 first run, 300/300 rerun"
   may show for ≤1 s, both numbers together, never 300/300 alone. "two SelfGraph fixes, approved by a
   HydraDB maintainer" (10.32-14.69): whip to `gh-issue-1597-approved.png` (the label
   "approved-for-pr" and the collaborator's "/approved reproduced on main") and `gh-pr-1623.png` /
   `gh-pr-1624.png` (#1623, #1624, "Open").
9. `close` 77.4-87.0. "A claim is only as strong as the trials behind it" (0.35-4.11): the landing
   hero (`landing.png`, the laurel statue, "Every clinical claim, traced to the trial behind it.")
   or the statue art full-bleed with the line set in Instrument Serif, "trials" as the accent.
   "Corroborate shows you the trials" (4.11-5.9): collapse to the mark; the wordmark "Corroborate"
   wipes in beside it on "Corroborate". End card holds 6.0-9.6 (≥3 s): `corroborate.vercel.app`,
   `github.com/Adwaitbytes/corroborate`, "Built on HydraDB + SelfGraph", and a real-looking
   "Check a claim →" button in the site's style.

## FACTS (the only numbers allowed on screen; source in brackets)
MedEvidence (ICLR 2026): 284 questions, 100 Cochrane reviews, 329 studies; preregistered before any
system ran [README, PREREGISTRATION.md]. Accuracy, mean of 3 runs: HydraDB + SelfGraph 0.567 (56.7 %),
hybrid + reranker 0.609 (60.9 %), oracle 0.615 (61.5 %) [README]. Preregistered H1 (run 1): Δ −0.032,
95% CI [−0.076, +0.012], exact McNemar p = 0.16; run-1 accuracies 56.7 % vs 59.9 % [benchmark page].
Oracle minus hybrid + reranker +0.006 (under one point) [README]. 4,606 findings, every quote verbatim
[README]. About $0.002 per check [README]; $0.0023 in the captured check. HydraDB retrieval p50 64 ms
[README]. Parity 284/284 [results/parity.json, /parity]. Load test 300/300 on rerun, 260/300 first run,
both disclosed [results/loadtest.json, /parity]. Offline replay 11,050/11,076 records [README].
SelfGraph issues #1597 and #1598 approved by a maintainer; fix PRs #1623 and #1624 open, not merged.
The polyp claim: verdict Higher; 16 studies read, 7 cited; 2002-2021; as of 31 Dec 2005: 3 of 16,
2 cited. Ivermectin claim: No verdict, insufficient data, 0 cited of 13 read. MIT licence.

## BANNED
Em dashes in on-screen copy; a dark void with small floating UI; decorative glow, particles, orbs,
lens flares; purple gradients, mesh gradients, glassmorphism; everything centred; every element
fading and sliding up; text moving while read; titles drifting after landing; corner labels, frame
borders, HUD decoration; three cards in a row; a title over a dimmed screenshot; the logo docked in a
corner; the mark before the end card; click rings; invented UI; invented numbers; 300/300 without
260/300; saying the graph "won" or "beat" anything; the same transition twice in a row; any content
under the caption pill.

## QA
Frame 0 of the film is the slide with the claim (the thumbnail). Every product frame is a real
capture or a rebuild with the capture's exact labels and values. Every number is in FACTS. Text
≥ 28 px at 1080 (captured UI pushed so its text reads ≥ 26 px). Nothing important under y 900.
`npx hyperframes check` 0 errors; snapshots of every cue and both seams of every scene read clean.
