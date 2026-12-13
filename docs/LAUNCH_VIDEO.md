# Launch video storyboard

Author: Adwait Keshari. Length 60 s (fits the 45 to 75 s window). Format 16:9 master at 1920×1080, with a 1:1 crop for X and LinkedIn feeds. Captions-first: the video must make complete sense muted, because feeds autoplay silent.

## Placeholders

| Placeholder | Meaning |
|---|---|
| `{{ACC_MULTI_OURS}}`, `{{ACC_MULTI_BASELINE}}` | Multi-study accuracy, ours vs tuned hybrid + reranker |
| `{{ACC_OURS}}`, `{{ACC_BASELINE}}`, `{{DELTA_CI}}` | Headline result with 95% CI |
| `{{COST_PER_Q}}` | Online cost per question |
| `{{DEMO_URL}}` | Deployed app |

If the primary result is not significant, shot 7 shows the honest number and the CI anyway, with the caption "Preregistered. Reported as measured." Do not cut the shot.

## Style rules

- Real screen recordings of the app only. No generated screenshots, no stock footage of labs or pills.
- One typeface for on-screen text (the app's UI face), two weights. White text on the app's dark surface, one accent colour for verdicts.
- On-screen text never more than 7 words at once, held at least 1.5 s per line.
- Burned-in captions for any spoken line, bottom third, never covering the verdict card.
- Motion: cuts and short push-ins (300 to 400 ms, ease-out). No spinning transitions. Respect a reduced-motion export: provide a version with cuts only.
- Audio: optional quiet instrumental bed, royalty-free; Adwait's own voice for the single spoken line in shot 9. No AI voice.
- Ends on the repo URL, not a logo animation.

## Shot list

| # | Time | Shot | On-screen text | Caption / audio |
|---|---|---|---|---|
| 1 | 0:00 to 0:04 | Black frame, a single claim types in, centred: "Drug A lowers mortality vs drug B." | (the claim itself is the text) | Typing sound only |
| 2 | 0:04 to 0:10 | Split screen. Left: a generic search result panel highlights one matching paragraph. Right: the same paragraph, then 3 more trial cards fade in that the left side never showed. | Left: "Finds one passage." Right: "Misses the other trials." | None |
| 3 | 0:10 to 0:15 | Full frame text over dark background. | "Evidence questions need every trial counted." | None |
| 4 | 0:15 to 0:22 | Screen recording: claim entered in Corroborate, verdict card animates in with label and study count. | "Corroborate" then "Verdict across every trial." | None |
| 5 | 0:22 to 0:30 | Push-in on the study list: each row shows quote, study date. Then the graph path panel expands. | "Every study. Verbatim quotes. Dates." then "The graph path behind it." | None |
| 6 | 0:30 to 0:37 | Drag the `as_of` slider back; a study greys out and the verdict updates. Then a second claim returns "Insufficient data". | "What did the evidence say then?" then "And when to say: not enough." | None |
| 7 | 0:37 to 0:46 | Clean results card: two bars, multi-study accuracy, ours vs tuned hybrid + reranker, with CI whiskers. Small line under it: "MedEvidence, ICLR 2026. 284 questions, 100 Cochrane reviews. Open corpus." | "{{ACC_MULTI_OURS}} vs {{ACC_MULTI_BASELINE}} on multi-study questions" then "All 284: {{ACC_OURS}} vs {{ACC_BASELINE}}, 95% CI {{DELTA_CI}}" | None |
| 8 | 0:46 to 0:52 | Terminal: `git log` line of the preregistration commit, then `make eval` output scrolling to the final table. | "Preregistered. Reproducible offline." | None |
| 9 | 0:52 to 0:57 | Adwait on camera, one line. | Name lower-third: "Adwait Keshari" | Spoken and captioned: "Built for the reviewers who have to sign off on the claim." |
| 10 | 0:57 to 1:00 | End card. | "Corroborate" / "github.com/Adwaitbytes/corroborate" / "Built on HydraDB + SelfGraph" | None |

## Caption file

Ship an `.srt` with the video even though most text is burned in, so platforms can index it:

```
1
00:00:52,000 --> 00:00:57,000
Built for the reviewers who have to sign off on the claim.
```

## Post copy (for the video tweet)

Corroborate checks a clinical claim against every trial that compared the same treatments, with quotes, dates, the graph path and an honest "insufficient data". Preregistered on MedEvidence (ICLR 2026), open corpus. Built on HydraDB + SelfGraph.

{{DEMO_URL}}
github.com/Adwaitbytes/corroborate

## Checklist before export

- [ ] Every placeholder filled from `results/`, numbers match the README exactly
- [ ] Shot 2 uses a real benchmark question where the baseline's retrieval missed relevant studies (pick from the results files); if none exists, label the shot "Illustration"
- [ ] Shot 2's left panel is labelled generically ("top-k retrieval"), not as any named product
- [ ] Muted playthrough makes sense end to end
- [ ] Captions readable on a phone at 1:1 crop
- [ ] Reduced-motion cut exported
- [ ] Length between 45 and 75 s
