# Corroborate launch film: review against the Preflight film

Author: Adwait Keshari. Measured on 15 Dec 2026 from the renders. Comparison film: `preflight-demo-v2.mp4` (bittensor/preflight/videos/preflight-demo, read only).

Voiceover: AI (Gemini). The voice is Despina on Gemini TTS. Nine lines came from the Gemini 3.8 TTS model. Line l02 came from gemini-2.5-flash-preview-tts, because the first take said "chromo-con-troscopy". The re-take transcribes correctly, and its pitch median of 182 Hz sits inside the other lines' 165 to 183 Hz range.

## Deliverables

| File | Format | Duration | Size |
|---|---|---|---|
| `renders/corroborate-launch.mp4` | 1920x1080, H.264 at 30 fps, AAC 48 kHz stereo | 87.0 s | 39.2 MB |
| `renders/corroborate-launch-square.mp4` | 1080x1080, H.264, the 16:9 film on a parchment field | 87.0 s | 25.5 MB |
| `renders/contact.jpg` | one frame every 3 s | | |

Renders are gitignored and not committed.

## Measurements

| | Preflight v2 | Corroborate | Note |
|---|---|---|---|
| Duration | 181.5 s | 87.0 s | Inside the 60 to 90 s social window. |
| File size | 82.5 MB | 39.2 MB | Under the 50 MB cap. |
| Bitrate | 3.64 Mb/s | 3.60 Mb/s | |
| Integrated loudness | -16.1 LUFS | -16.0 LUFS | True peak -1.5 dBFS, LRA 4.3 LU. |
| Scenes | 14 | 9 | |
| Mean scene length | 13.0 s | 9.7 s | 25% tighter. |
| First voice | 0.80 s | 0.30 s | The claim card is on screen at frame 0 and the footnote lands at 1.42 s, so the hook is inside 2 s. |
| Narration words | 368 | 172 | |
| Speaking rate | 122 wpm | 119 wpm | Same pace, half the length. |
| Camera moves (authored tweens on the camera element) | 24 (0.13/s) | 13 (0.15/s) | Every move lands on a 2x capture of the real site. |
| SFX cues | 14 | 8 | Clicks only where a cursor clicks; two whooshes on the ink floods; one pop on the logo mark. |
| Burned-in captions | none | 37 groups, 172 words | Word-highlighted on the whisper timings. |
| `hyperframes check` | | ok, 0 errors | |

The captions are Geist 600 at 44 px, parchment on an ink pill (rgba(14,20,64,0.94)), bottom centre at x 220 to 1700 and y 940 to 1030. The active word lifts from 45% to full opacity on an ultramarine highlight at its whisper start time. Scene content stays above y 900.

## Where it beats Preflight

- **Hook.** The film opens on the problem: a deck slide whose evidence is the footnote "Studies show." An AI then agrees with it, and "Who checked the trials?" floods up in ink by 4.6 s. A camera push on "trials" match-cuts into the real Check page, with "trials" held at the frame centre (960, 540) across the cut.
- **Real screens only.** Every product frame is a 3840x2160 capture of corroborate.vercel.app or GitHub, shown at up to 2x. Nothing is a mock-up. All numbers come from `results/`: 0.61, 0.57, p 0.16, a CI of -0.076 to +0.012, 284 of 284, 4,606 verbatim quotes, $0.0021 per check.
- **Reveals on the word.** Each graph-path field, study chip, date and result number is unmasked at the whisper time of the word that names it. Captions are word-synced, and Preflight has none.
- **Honesty as the turn.** "The graph did not win" is the midpoint. The result scene shows the preregistered test and its CI crossing zero before the film claims anything good.
- **Close.** A laurel bust and "A claim is only as strong as the trials behind it", resolving to the logo with a drawn mark. The end card shows corroborate.vercel.app, github.com/Adwaitbytes/corroborate, "Built on HydraDB + SelfGraph" and "Voiceover: AI (Gemini)".

## Known soft spots

- **Verdict (18.2 to 19.1 s).** The graph-path card was an empty blue box for 1.2 s. I moved the first two field lifts to 3.15 s and 3.7 s local, so OUTCOME is readable as the camera lands (checked at 18.6 s and 19.1 s). About 0.85 s of empty card remains, all of it during the camera move.
- **Verdict (23.1 to 24.2 s).** One pull-back at about 1.07x, to show the chips beside the timeline. It is mild, but it is the only zoom-out in the film.
- **Craft warnings.** The check passes, but some lines are on screen for less time than a full read takes:
  - In the open, the AI answer is up 1.5 s against a 2.2 s floor. This is deliberate: it is the thing being doubted.
  - In ask and verdict, the dense real page text passes under the camera.
  - In result, three chart captions are up 2.2 to 2.5 s against floors of 2.4 to 2.6 s.
- **Square cut.** The square is the 16:9 film letterboxed on parchment, so captions render at about 25 px. A native 1:1 layout with recomposed scenes would read better on phones. It was not built in this window.
- **Music.** The Lyria bed sits at volume 0.14 with an 0.8-strength carve under the voice. Speech stays on top, at -16.0 LUFS integrated.

## How it was checked

- `npx hyperframes@0.8.217 check --json`: ok.
- `snapshot --review`: a beat sheet plus eight seam strips (cut -0.2 to +0.2 s). I looked at every one. All seams are hard cuts on a matched frame or a colour change, with no flashes or blank frames.
- I looked at the final `renders/contact.jpg`.
- Loudness was measured with ffmpeg ebur128 on the final MP4.
