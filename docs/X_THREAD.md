# X launch thread

Posted 15 Dec 2026 05:48 IST: https://x.com/AdwaitKeshari/status/2132631230265102797

Author: Adwait Keshari. Each post is at or under 280 characters as X counts them (every link counts as 23). Numbers match `results/RESULTS.md`, `results/ANALYSIS.md`, `results/AUDIT.md` and `results/hydradb_native/SUMMARY.md`.

AI disclosure: the launch film voiceover is AI (Gemini); the walkthrough narration is an AI clone of the author's voice.

---

**1/9**

I bet a knowledge graph would beat plain RAG at checking medical claims, and I preregistered that bet before running anything

it lost

here's Corroborate, my HydraDB hackathon entry, and what I learned along the way

launch film: https://github.com/Adwaitbytes/corroborate/releases/download/videos-v1/corroborate-launch.mp4

**2/9**

the setup: 284 MedEvidence questions, 329 pooled trials, 13 retrieval setups, 3 runs each, same reader and same evidence budget for every one

preregistered test on run 1: graph 0.567 vs reranked hybrid 0.599, a gap of 3.2 points (CI -7.6 to +1.2, p = 0.16) so not significant

**3/9**

averaged over all 3 runs it's 0.567 vs 0.609

why? the reranker already sits right next to an oracle handed the gold studies (0.615), so there was barely room to win on retrieval

and my graph's notes to the reader hurt, a direction tally cost 3 points on 133 questions

**4/9**

it isn't on the accuracy vs latency frontier either

BM25, hybrid, dense and HippoRAG 2 are each more accurate and faster at retrieval, and I'd rather just say that out loud

all the numbers: https://corroborate.vercel.app/benchmark

**5/9**

one more thing I tried after the main analysis (exploratory, outside the preregistered tests): HydraDB's own built-in search at its defaults

it got 0.602 ± 0.016, which beats my graph walk (0.567) and gets close to the reranker (0.609) without beating it

**6/9**

what the graph does give you: a path to each study, verbatim quotes, as-of dates, and an honest abstain when the evidence doesn't settle it

I audited it: 7,208 as-of checks with 0 leaks, 4,606 of 4,606 quotes verbatim, and the live backend matches on all 284 questions

**7/9**

everything replays offline from a public cache, no API key needed

seven deviations from the protocol are written down, including one I only disclosed after scoring

and two SelfGraph perf fixes are sitting upstream as open PRs, not merged yet

**8/9**

who it's for: medical reviewers and med comms teams who have to defend every claim with a quote and a date

I'm not selling it on accuracy, the benchmark says I can't

heads up, the launch film voice is AI (Gemini) and the walkthrough narration is an AI clone of my voice

**9/9**

SelfGraph PRs: https://github.com/hydra-db/selfgraph/pull/1623 https://github.com/hydra-db/selfgraph/pull/1624
preregistration: https://github.com/Adwaitbytes/corroborate/blob/main/PREREGISTRATION.md
code: https://github.com/Adwaitbytes/corroborate
for teams: https://corroborate.vercel.app/for-teams
try it live: https://corroborate.vercel.app
