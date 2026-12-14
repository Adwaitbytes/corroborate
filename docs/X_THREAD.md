# X launch thread

Author: Adwait Keshari. Each post is under 280 characters as X counts them (every link counts as 23). Numbers match `results/RESULTS.md`, `results/ANALYSIS.md` and `results/AUDIT.md`.

AI disclosure: the launch film voiceover is AI (Gemini); the walkthrough narration is an AI clone of the author's voice.

---

**1/8**

I bet a knowledge graph would beat RAG at checking medical claims. I preregistered the bet before running anything.

It lost.

Corroborate, my HydraDB hackathon entry, and what I learned:

[VIDEO: launch film]

**2/8**

The test: 284 MedEvidence questions, 329 pooled trials, 13 arms, 3 runs each, same reader and evidence budget for all.

Preregistered test (run 1): graph 0.567, reranked hybrid 0.599. Diff -0.032, CI [-0.076, +0.012], p = 0.16. Not significant.

**3/8**

Mean of 3 runs: 0.567 vs 0.609.

Why: the reranker already sits within noise of an oracle given the gold studies (0.615). No room to win on retrieval. And the graph's notes to the reader hurt: a direction tally cost 3 points on the 133 questions where it appeared.

**4/8**

It is not on the accuracy-latency frontier either. BM25, hybrid, dense and HippoRAG 2 are each more accurate and faster at retrieval. Saying so plainly.

**5/8**

What the graph does do: a path per study, verbatim quotes, as-of dates, and abstention without a model call.

I audited it: 7,208 as-of checks, 0 leaks. 4,606 of 4,606 quotes verbatim. The live backend replays all 284 questions: 284/284 match.

**6/8**

Everything replays offline from a public cache with no API key. Six deviations from the protocol are logged, including one disclosed after scoring. Two SelfGraph perf fixes are upstream as open PRs, not merged.

**7/8**

Who it is for: medical reviewers and med-comms agencies who must defend every claim with a quote and a date. I do not sell it on accuracy. The benchmark says I cannot.

AI disclosure: launch film voiceover is AI (Gemini); walkthrough narration is an AI clone of my voice.

**8/8**

Live: https://corroborate.vercel.app
For teams: https://corroborate.vercel.app/for-teams
Code: https://github.com/Adwaitbytes/corroborate
Preregistration: https://github.com/Adwaitbytes/corroborate/blob/main/PREREGISTRATION.md
SelfGraph PRs: https://github.com/hydra-db/selfgraph/pull/1623 https://github.com/hydra-db/selfgraph/pull/1624
