# Walkthrough: teleprompter version

Presenter: Adwait Keshari, own voice, face on camera, screen recorded. No AI voiceover. Target 3:45, hard limit 4:00. About 560 spoken words.

This is the short cut of [WALKTHROUGH_SCRIPT.md](WALKTHROUGH_SCRIPT.md). Read only the lines under **SAY**. Lines under **SCREEN** and **CLICK** are for you, not the camera.

Every demo result below was checked against the live backend on 15 Dec 2026 with `curl https://corroborate-backend.vercel.app/api/check -H 'Origin: https://corroborate.vercel.app'`. Every number is from `results/summary.json`, `results/analysis.json`, `results/parity.json` or `results/loadtest.json`.

---

## Pre-flight checklist (10 minutes before recording)

**Loom**
- [ ] Mode: **Screen + Camera**. Screen source: the browser window only, or full screen if the terminal is on the same display.
- [ ] Camera bubble: small, bottom-right. Move it if it covers the verdict or a table you are reading from.
- [ ] Recording quality: 1080p. If your plan caps it lower, record with QuickTime plus camera, or OBS, and upload to YouTube instead.
- [ ] Mic: the external or AirPods mic, not the laptop mic if there is fan noise. Do a 5 s test and play it back.
- [ ] Loom's free plan caps a recording at 5 minutes. This script is under 4.

**Screen**
- [ ] Browser window sized to 1920 × 1080 (or the display set to a 1920 × 1080 scaled mode).
- [ ] Browser zoom 125% on corroborate.vercel.app and github.com. Terminal font 18 pt or larger.
- [ ] Theme: **light**, on the site (toggle in the header) and in the terminal. Do not switch mid-video.
- [ ] macOS Focus: Do Not Disturb on. Quit Slack, Mail, WhatsApp, Messages. Hide the bookmarks bar. No other tabs.
- [ ] Camera framing: eyes in the top third, light in front of you, plain background.

**Tabs, open in this order, left to right**
1. https://corroborate.vercel.app/check
2. https://corroborate.vercel.app/benchmark
3. https://github.com/Adwaitbytes/corroborate#judge-it-in-90-seconds
4. https://corroborate.vercel.app/parity
5. https://github.com/hydra-db/selfgraph/pull/1623
6. https://github.com/hydra-db/selfgraph/pull/1624
7. https://corroborate.vercel.app/for-teams

Terminal: a window in the repo (`cd ~/Desktop/hydra-db`), cleared, ready to type `make verify`.

**Warm the API.** Each new backend instance answers its first uncached reader call slowly; one of our test calls took over 120 s before a retry came back in 5 s. Run these four, right before recording, and check each returns `200` in under 10 s. If one is slow, run it again until it is fast.

```sh
API=https://corroborate-backend.vercel.app/api/check
H=(-H 'Origin: https://corroborate.vercel.app' -H 'Content-Type: application/json')
CLAIM='Is the breast cancer detection rate in women with dense breasts higher, lower, or the same when comparing screening with a combination of mammography and ultrasonography to screening with mammography alone?'
curl -s -o /dev/null -w '%{http_code} %{time_total}s\n' "${H[@]}" $API -d "{\"claim\":\"$CLAIM\"}"
curl -s -o /dev/null -w '%{http_code} %{time_total}s\n' "${H[@]}" $API -d "{\"claim\":\"$CLAIM\",\"as_of\":\"2020-12-31\"}"
curl -s -o /dev/null -w '%{http_code} %{time_total}s\n' "${H[@]}" $API -d "{\"claim\":\"$CLAIM\",\"as_of\":\"2011-12-31\"}"
curl -s -o /dev/null -w '%{http_code} %{time_total}s\n' "${H[@]}" $API -d '{"claim":"Is the rate of hair regrowth higher, lower, or the same when comparing minoxidil to placebo?"}'
```

**Last checks**
- [ ] https://corroborate.vercel.app/for-teams loads. It returned 404 when this script was written (the page is being built). If it still does not load, use https://github.com/Adwaitbytes/corroborate/blob/main/docs/GTM.md for the GTM segment.
- [ ] PRs #1623 and #1624 are still open. If either was merged, change the line in segment 2 that says "open, waiting for review".
- [ ] Open /check and confirm the example chip and the **As of** date field are where the clicks below expect. The checker UI was being changed on 15 Dec; if the date control moved, use whatever sets the as-of date, and re-check the expected results table.
- [ ] Run `make verify` once off camera. It took 21 s on this machine and ended in `VERIFY PASS`.

**Expected results, verified live**

| Call | Expected |
|---|---|
| Dense-breast claim, no date | Verdict **higher**, 5 studies (2012 to 2021), 4 cited. Matches the Cochrane answer (MedEvidence question 10). |
| Same claim, as of 31 Dec 2020 | Verdict **higher**, 4 studies. The 2021 study is gone. |
| Same claim, as of 31 Dec 2011 | **Insufficient data**, 0 studies, reason "No studies dated on or before 2011-12-31 match this claim." No model call, $0. |
| Minoxidil claim | **Insufficient data**. 9 studies retrieved, 0 cited. Retriever note: "missing terms: minoxidil". |

---

## 0:00 to 0:30 | Opening, and the result

**SCREEN:** Camera full frame, or tab 1 behind you.

**SAY:**
> I'm Adwait Keshari.
> I built Corroborate for the HydraDB hackathon.
> It checks a clinical claim against the trials behind it.
>
> Before I ran anything, I wrote down a bet:
> a HydraDB and SelfGraph evidence graph
> would beat a tuned retriever with a reranker.
>
> It didn't.
> I'll show you the product, the proof, and who would pay for it.
> Three parts: product, engineering, go-to-market.

---

## 0:30 to 1:30 | Part 1: Product

**SCREEN:** Tab 1, https://corroborate.vercel.app/check

**CLICK:** the example chip **"Ultrasound · dense breasts"**. Wait for the verdict.

**SAY:**
> Part one, the product.
> Here's a real benchmark question.
> Does adding ultrasound to mammography
> find more cancers in women with dense breasts?
>
> Verdict: higher. That matches the Cochrane review.
> Five studies. Each one has a verbatim quote and a date.
> This is the graph path from the claim to each study.

**CLICK:** the **As of** date field. Enter **31 Dec 2020**. Press **Check**.

**SAY:**
> Now I move the date back to the end of 2020.
> The 2021 study drops out. Four studies left. Still higher.

**CLICK:** change **As of** to **31 Dec 2011**. Press **Check**.

**SAY:**
> Back to 2011. Nothing was published yet.
> So it says insufficient data.
> No model call. Zero cost.

**CLICK:** the **X** next to the date to clear it. Replace the claim with:
`Is the rate of hair regrowth higher, lower, or the same when comparing minoxidil to placebo?`
Press **Check**.

**SAY:**
> And a claim the corpus can't answer.
> Minoxidil isn't in these 329 studies.
> It finds nine nearby studies, cites none,
> and says insufficient data.
> A reviewer needs that more than a guess.

---

## 1:30 to 2:50 | Part 2: Engineering

**SCREEN:** Tab 2, https://corroborate.vercel.app/benchmark. Top card, "Not supported".

**SAY:**
> Part two, engineering.
> MedEvidence: 284 questions from 100 Cochrane reviews.
> The protocol was frozen in git before any system ran.
>
> My graph: 56.7 percent on the preregistered run.
> The reranker: 59.9.
> Difference minus 3.2 points.
> 95 percent interval, minus 7.6 to plus 1.2.
> McNemar p, 0.16.
> Over all three runs it's 56.7 against 60.9.
> So, if anything, slightly worse.

**CLICK:** scroll to **"Every arm against the primary baseline"**.

**SAY:**
> Why? Retrieval was already saturated.
> The oracle, handed the right studies, gets 61.5.
> The reranker is within a point of it.
> And the graph's hints to the model hurt.
> Its tally of study results cost about 3 points
> on the questions where it appeared.

**SCREEN:** Tab 3, the README table **"Judge it in 90 seconds"**.

**SAY:**
> Everything a judge needs is on one table.
> Baselines, statistics, ablations, error taxonomy.

**SCREEN:** Tab 4, https://corroborate.vercel.app/parity

**SAY:**
> Production matches the benchmark.
> All 284 questions replayed through the deployed HydraDB graph:
> 284 of 284, same studies, same verdict.
> Load test, 300 requests at concurrency 20.
> The first run lost 40 requests before they reached the API.
> The rerun answered all 300. p95, 633 milliseconds.

**SCREEN:** Terminal. Type `make verify`, press Enter. Wait for `VERIFY PASS` (about 20 s).

**SAY (while it runs):**
> This checks lint, types, 158 tests,
> every number in the README,
> and rebuilds the results from the committed runs.
> VERIFY PASS.

**SCREEN:** Tab 5, PR #1623. Then tab 6, PR #1624.

**SAY:**
> I also hit two SelfGraph performance bugs.
> Both issues were approved by a maintainer.
> This fix takes a repeat answerability check
> from about 75 seconds to 2.5.
> This one takes time-travel reads
> from 40,004 rows to 14.
> Both PRs are open, waiting for review.

---

## 2:50 to 3:35 | Part 3: Go-to-market

**SCREEN:** Tab 7, https://corroborate.vercel.app/for-teams (fallback: `docs/GTM.md` on GitHub).

**SAY:**
> Part three, go-to-market.
> The buyer is the medical reviewer in pharma promotional review,
> and the agencies that build their reference packs.
> FDA has sent more than 100 letters on promotional claims
> since September 2025.
>
> I won't sell this on accuracy. The benchmark says I can't.
> I sell the audit trail:
> quotes, dates, the path, as-of, abstention, and replay.
> The model costs about two tenths of a cent a check.
> The price hypothesis is three dollars.
>
> Next: let the reranker pick the evidence,
> and the graph attach the proof.
> That's a hypothesis. It gets preregistered too.

---

## 3:35 to 3:50 | Close

**SCREEN:** Camera full frame.

**SAY:**
> The protocol, the code, every result and the cache are public.
> If a number I said doesn't match the repo, tell me.
> Thanks.

---

## Source for every spoken number

| Spoken | Source |
|---|---|
| 56.7 vs 59.9, minus 3.2, minus 7.6 to plus 1.2, p 0.16 | `results/summary.json`, `comparisons`, hydragraph, all, primary (run 1) |
| 56.7 vs 60.9 over three runs | `results/summary.json`, `arms.*.accuracy.mean` |
| Oracle 61.5, reranker within a point | `results/summary.json`; `results/analysis.json`, `headroom` (+0.006, three-run mean) |
| Tally cost about 3 points | `results/analysis.json`, `tally`: 0.629 vs 0.659 on 133 questions, exploratory |
| 284 of 284 | `results/parity.json`, `report.both_match` |
| 300 at concurrency 20, 40 lost, rerun 300 of 300, p95 633 ms | `results/loadtest.json`, `first_run` and `rerun` |
| 158 tests, VERIFY PASS | `make verify` run on 15 Dec 2026 (21 s) |
| 75 s to 2.5 s; 40,004 rows to 14 | `oss/pr-A.md`, `oss/pr-B.md` |
| Two tenths of a cent | `results/summary.json`, `hydragraph.cost_per_question` = 0.00211 |
| More than 100 FDA letters since September 2025 | [Covington, Nov 2026](https://www.cov.com/news-and-insights/insights/2026/11/fda-advertising-and-promotion-enforcement-activities-update) |
| Three dollar price hypothesis | `docs/GTM.md`, pricing section |
