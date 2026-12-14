# Launch video storyboard

Author: Adwait Keshari. Length 56 s (inside the 45 to 60 s window). Format 16:9 master at 1920×1080, with a 1:1 crop for X and LinkedIn feeds. Captions-first: the video must make complete sense muted, because feeds autoplay silent.

The story is the honest one: a preregistered bet that lost, what it taught, and what the product still does. Every number is from `results/summary.json` or `results/analysis.json` and matches the README.

## Style rules

- Real screen recordings of the app and the repo only. No generated screenshots, no stock footage of labs or pills.
- One typeface for on-screen text (the app's UI face), two weights. White text on the app's dark surface, one accent colour, used only for the reranker-vs-graph result and the verdict card.
- On-screen text never more than 8 words at once, held at least 1.5 s per line.
- Burned-in captions for every on-screen line, bottom third, never covering the verdict card. The `.srt` below matches them word for word.
- Motion: cuts and short push-ins (300 to 400 ms, ease-out). No spinning transitions. Export a reduced-motion version with cuts only.
- Audio: optional quiet royalty-free instrumental bed; Adwait's own voice for the one spoken line in shot 9. No AI voice.
- Ends on the repo URL, not a logo animation.
- No tone of triumph. The result card shows the loss plainly.

## Shot list

| # | Time | Shot | On-screen text (= caption) | Audio |
|---|---|---|---|---|
| 1 | 0:00 to 0:05 | Black frame. A claim types in, centred: "Drug A lowers pain vs placebo." | "Can a graph check medical claims better?" | Typing only |
| 2 | 0:05 to 0:10 | Terminal: `git log` line of the preregistration commit `88cebe3`, 14 Dec 2026 03:11, push-in on the hash. | "We wrote the bet down first." | Bed |
| 3 | 0:10 to 0:17 | Results card: dot-and-whisker chart, `hybrid_rerank` 0.609 ± 0.009 in the accent colour, `hydragraph` 0.567 ± 0.007 in grey, oracle 0.615 as a dashed line. Small line under it: "MedEvidence, 284 questions, 3 runs." | "It lost to a tuned reranker." then "0.567 vs 0.609. 95% CI −0.076 to +0.012." | Bed |
| 4 | 0:17 to 0:24 | Same card; the oracle dashed line pulses once next to the reranker's dot. Then the tally bar pair (0.629 vs 0.659). | "Retrieval was already near the ceiling." then "The graph's hints to the model hurt." | Bed |
| 5 | 0:24 to 0:31 | Screen recording of https://corroborate.vercel.app: claim entered, verdict card in, two study rows expand with quote and date, graph path panel opens. | "What the graph still gives a reviewer:" then "Verbatim quotes. Dates. The path." | Bed |
| 6 | 0:31 to 0:38 | Drag `as_of` back; the newest study leaves the list. Cut to a second claim returning "Insufficient data". | "What the evidence said on any date." then "And a plain \"not enough data\"." | Bed |
| 7 | 0:38 to 0:45 | Terminal: tail of the fresh-clone replay log, "39 of 39 arm-runs ... (0 live calls)", then the `compare_replay.py` summary line. | "Every number replays offline from a fresh clone." then "About $0.002 a check." | Bed |
| 8 | 0:45 to 0:50 | GitHub issues #1597 and #1598 on hydra-db/selfgraph with their `approved-for-pr` labels, then PRs #1623 and #1624. | "Two SelfGraph speed fixes, approved upstream." | Bed |
| 9 | 0:50 to 0:54 | Adwait on camera, one line. Lower third: "Adwait Keshari". | "We publish where we lost." | Spoken: "We publish where we lost, so you can trust where we didn't." |
| 10 | 0:54 to 0:56 | End card. | "Corroborate" / "github.com/Adwaitbytes/corroborate" / "corroborate.vercel.app" | Bed out |

Shot 6 depends on the live app. Use Claims A and B from `docs/WALKTHROUGH_SCRIPT.md` (checked against the live API on 15 Dec 2026): the pancreatic fistula claim loses its two 2015 studies at `as_of` 2014-12-31, and with the slider at its left end (2004-12-31) it returns "insufficient data" without a model call. Recheck both on the day of capture; if either does not behave as described, drop that half of the shot rather than staging it.

## Caption file (`corroborate-launch.srt`)

```
1
00:00:00,500 --> 00:00:04,800
Can a graph check medical claims better?

2
00:00:05,000 --> 00:00:09,800
We wrote the bet down first.

3
00:00:10,000 --> 00:00:13,300
It lost to a tuned reranker.

4
00:00:13,400 --> 00:00:16,900
0.567 vs 0.609. 95% CI -0.076 to +0.012.

5
00:00:17,000 --> 00:00:20,400
Retrieval was already near the ceiling.

6
00:00:20,500 --> 00:00:23,900
The graph's hints to the model hurt.

7
00:00:24,000 --> 00:00:27,400
What the graph still gives a reviewer:

8
00:00:27,500 --> 00:00:30,900
Verbatim quotes. Dates. The path.

9
00:00:31,000 --> 00:00:34,400
What the evidence said on any date.

10
00:00:34,500 --> 00:00:37,900
And a plain "not enough data".

11
00:00:38,000 --> 00:00:41,400
Every number replays offline from a fresh clone.

12
00:00:41,500 --> 00:00:44,900
About $0.002 a check.

13
00:00:45,000 --> 00:00:49,900
Two SelfGraph speed fixes, sent upstream.

14
00:00:50,000 --> 00:00:53,900
We publish where we lost, so you can trust where we didn't.

15
00:00:54,000 --> 00:00:56,000
github.com/Adwaitbytes/corroborate
```

## Post copy

**X, with the video:**

We preregistered a bet: a HydraDB + SelfGraph evidence graph would check medical claims more accurately than a tuned hybrid retriever with a reranker.

It didn't. 0.567 vs 0.609 on 284 MedEvidence questions, 95% CI of the difference [-0.076, +0.012].

Why, what the graph still does (quotes, dates, as_of, abstention), and how to replay every number offline:

https://corroborate.vercel.app
https://github.com/Adwaitbytes/corroborate

**LinkedIn, with the video:**

For the HydraDB hackathon I built Corroborate, a claim checker for clinical evidence, and tested it under a preregistered protocol against the strongest baseline I could build.

The primary hypothesis failed. On 284 MedEvidence questions from 100 Cochrane reviews, the graph system scored 0.567 ± 0.007 and a tuned hybrid retriever with a cross-encoder reranker scored 0.609 ± 0.009 (preregistered test: difference -0.032, 95% CI [-0.076, +0.012], McNemar p = 0.16).

Two things explain it. Retrieval was saturated: the reranker sits within 0.006 of an oracle that is handed the gold studies. And the graph's notes to the reader model, a tally of finding directions and an abstention hint, moved more answers away from the right label than towards it.

What the graph still does is what a medical reviewer needs to defend a claim: a verbatim quote and date for each study, the path from claim to finding, the evidence as it stood on any past date, and a plain "insufficient data". Reader cost is about $0.002 per check. Every result replays offline from a fresh clone, and two SelfGraph performance fixes are filed upstream.

Demo: https://corroborate.vercel.app
Code, preregistration and results: https://github.com/Adwaitbytes/corroborate

## Checklist before export

- [ ] Every number on screen matches `results/summary.json` and the README exactly
- [ ] Shot 3 and 4 charts built from the result files, not drawn by hand
- [ ] Shot 6 claims verified on the live app the same day (see TODO above)
- [ ] Muted playthrough makes sense end to end
- [ ] Captions readable on a phone at the 1:1 crop
- [ ] Reduced-motion cut exported
- [ ] Length between 45 and 60 s
