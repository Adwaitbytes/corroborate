# Corroborate: technical walkthrough video

The hackathon walkthrough for Corroborate, built by Adwait Keshari.

**The submitted version is the presenter cut (`face.py`, below): Adwait Keshari on camera, own voice.** The rest of this section describes the earlier cut.

**Narration of the earlier cut: an AI clone of the author's own voice**, made by Adwait Keshari with Tabi (Mistral Voxtral) from a script drafted with Claude Code (`voice/narration.txt`, the teleprompter's spoken lines). No presenter appears on screen, real or generated. The end card discloses the cloned voice. Captions are burned in from whisper.cpp word timings (`voice/align.py`), spelled as the script spells them. No music. The opening sentence pair is a re-take: the first recording said "Corvette" for Corroborate, so `voice/splice_opening.py` replaces 0 to 3.96 s with take 2 of `voice/raw/opening-takes.caf` (loudness-matched, 30 ms crossfade), which moves everything after it 0.59 s later; `edit/captions.json` and `edit/narrated.json` carry that shift. Raw takes and the original narration stay in git-ignored `voice/raw/`.

**All footage is real.** Every product and repository shot is a screen recording of the live pages (corroborate.vercel.app, GitHub, Hugging Face), captured from Chrome's own screencast while a script drove the real page: real clicks, real typing, real API calls to corroborate-backend.vercel.app. The pointer is drawn from the real mouse position; zooms scale the live page. The `make verify` shot replays a real run of `make verify` on this machine (`assets/make-verify.cast`, an asciinema v2 recording made by `capture/record_cast.py`) sped up ×10 from its recorded timing, with a visible label (the real run took 75 s). Where a spoken line outlasts its footage, the last real frame holds. Numbers in captions and cards come from `results/*.json`.

## Rebuild

```sh
npm install
python3 capture/record_cast.py assets/make-verify.cast .. make verify   # optional: re-record the terminal run
node capture/take-check.mjs                                             # /check: verdict, quotes, as-of, abstention
node capture/take-pages.mjs benchmark readme prereg analysis parity hf prs gtm
node capture/take-terminal.mjs
for t in check benchmark readme prereg analysis parity hf prs gtm terminal; do capture/encode.sh $t; done
whisper-cli -m ~/.cache/whisper/ggml-large-v3-turbo.bin -l en -ml 1 -sow -oj -of voice/words/narration -f <narration 16 kHz mono wav>
python3 voice/align.py voice/words/narration.json voice/words/patch-86-112.json 86.6 111.6 > edit/captions.json
node capture/stills.mjs edit/narrated.json                              # cards, caption pills, speed label
python3 compose.py edit/narrated.json out/corroborate-walkthrough.mp4
```

Recordings use the Chrome for Testing build Playwright caches (`capture/browser.mjs`). `raw/`, `build/` and `out/` are git-ignored: recordings and renders are not committed.

## Presenter version

`face.py` builds a second cut from one raw camera recording of `voice/narration.txt`, read by Adwait Keshari. Retakes, long pauses and mid-line restarts are fine: it keeps the last complete take of each line.

```sh
python3 face.py ~/Downloads/walkthrough-face.mov out/corroborate-walkthrough-face.mp4 --script-captions
```

It needs the takes in `build/*.mp4` from the steps above. It cuts camera and sound on the same frames, re-times `edit/narrated.json` to the new voice (written to `edit/face.json` and `edit/face-captions.json`), and puts the camera in a rounded bubble. The end card reads "Presented by Adwait Keshari. All footage is real screen recording." in place of the cloned-voice note. `--script-captions` captions the script's wording rather than what whisper heard, and the end card then says so. Footage that must play more than 12% fast to fit a line gets a visible speed label. It prints a review report (also saved next to the output, with a contact sheet); read its warnings before publishing, above all any about numbers. `--focus X Y` and `--zoom Z` move and tighten the camera crop; a re-run reuses the transcript.

`python3 face_selftest.py` tests it end to end on a labelled test pattern with no person in it, then deletes the result. `python3 -m unittest voice/test_takes.py` tests the take matching alone.

## Layout

- `capture/rec.mjs`: screencast recorder, pointer, eased scroll, zoom-follow camera, timestamped marks.
- `capture/take-*.mjs`: one script per take.
- `capture/stills.mjs`: renders cards and caption pills (Instrument Serif, Geist, Geist Mono; ink, parchment, ultramarine).
- `edit/narrated.json`: the cut list. The narration is the master clock: each segment ends on its spoken line; a take shorter than its line holds its last real frame, a longer one plays faster (labelled when visible).
- `voice/words/patch-86-112.json`: whisper loops on 86 to 112 s of the full file, so that stretch is transcribed on its own and spliced in.
- `compose.py`: trims and fits takes, burns in the caption track, normalises the voice to about −16 LUFS, encodes H.264 1080p30 with AAC audio.
