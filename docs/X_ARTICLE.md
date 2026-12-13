# X article draft

Author: Adwait Keshari. Status: draft, not posted. Fill every placeholder from `results/` before posting; do not round in our favour.

## Placeholders

| Placeholder | Meaning |
|---|---|
| `{{ACC_OURS}}` | Corroborate (arm 7) accuracy, all 284 questions, mean ± sd of 3 runs |
| `{{ACC_BASELINE}}` | Hybrid BM25 + dense + reranker (arm 5) accuracy |
| `{{DELTA}}` | Accuracy difference, ours minus baseline, in points |
| `{{DELTA_CI}}` | Paired bootstrap 95% CI of `{{DELTA}}`, clustered by Cochrane review |
| `{{MCNEMAR_P}}` | Exact McNemar p-value, primary comparison |
| `{{ACC_MULTI_OURS}}`, `{{ACC_MULTI_BASELINE}}` | Accuracy on the 155 questions that need 2 to 11 studies |
| `{{ACC_SINGLE_OURS}}`, `{{ACC_SINGLE_BASELINE}}` | Accuracy on the 129 single-study questions |
| `{{RECALL_OURS}}`, `{{RECALL_BASELINE}}` | Recall of the relevant studies at equal context budget |
| `{{ACC_HIPPORAG}}`, `{{ACC_BM25}}`, `{{ACC_CLOSED}}`, `{{ACC_ORACLE}}` | Other arms |
| `{{ACC_GRAPH_OFF}}` | Ablation: graph traversal off |
| `{{ACC_INMEM}}` | Same algorithm on an in-memory store instead of HydraDB |
| `{{COST_PER_Q}}`, `{{P50}}`, `{{P95}}` | Online cost per question; live latency |
| `{{DEMO_URL}}`, `{{VIDEO_URL}}` | Deployed app; walkthrough video |

Posting note: if H1 is not supported, rewrite the headline and the results section to say so. The draft below has a second headline ready for that case.

---

**Title:** Counting every trial: why evidence questions break vector RAG

**Alternate title (if the primary hypothesis fails):** We tried to beat a tuned RAG baseline on clinical evidence with a graph. Here is what happened.

---

Ask a retrieval system "Does drug A lower mortality compared with drug B?" and it will find you a paragraph that looks like an answer. It will usually be from a real trial. It will often be correct about that trial.

It is still the wrong unit of work.

The question is not "what does one passage say". It is "what do all the trials that compared A with B on mortality say, taken together". That is a counting problem. Retrieval that returns the top-k most similar chunks has no idea whether it returned all of the comparable trials, three of them, or one plus two near-misses about a different outcome. It cannot count what it never saw, and it cannot tell you what it missed.

This matters most where people are paid to get it right. In pharma promotional review, every claim in a piece must be backed by evidence, and FDA's promotion office judges the net impression, not one sentence. Since September 2025 FDA has sent more than 100 warning and untitled letters on promotional claims ([Covington](https://www.cov.com/news-and-insights/insights/2026/11/fda-advertising-and-promotion-enforcement-activities-update)). Medical reviewers approve only 66.7% of pieces on first circulation ([Vodori](https://www.vodori.com/blog/how-your-medical-legal-regulatory-review-compares-in-2025)). And general AI research tools are not built for this check: one study found 50 to 90% of LLM answers were not fully supported by the sources they cited, even with retrieval ([Stanford HAI](https://hai.stanford.edu/news/generating-medical-errors-genai-and-erroneous-medical-references)).

So I built Corroborate for the HydraDB hackathon. It is a claim checker that treats clinical evidence as a graph.

## What it does

Every study becomes a node. Every result the study reports becomes a Finding with an intervention, a comparator, an outcome, a direction, a significance and a sample size. When you ask about A vs B on outcome X, Corroborate does not search for similar text first. It walks the graph to every Finding on that comparison, counts them, and hands the reader model the full set with verbatim quotes and dates.

You get back:

- a verdict: higher, lower, no difference, uncertain effect, or insufficient data
- every study on that comparison, with the quote it rests on and the publication date
- the graph path that produced the verdict
- an `as_of` control that shows what the evidence said on any past date
- an explicit abstention when the evidence does not support a call

## How I tested it, and why the test is fair

I used MedEvidence ([Polzak et al., ICLR 2026](https://arxiv.org/abs/2505.22787)): 284 questions built from the conclusions of 100 Cochrane systematic reviews, with the gold answer taken from the review authors. The paper gives each model the relevant studies directly. I ran the harder open-corpus version: all 329 studies are pooled, and every system has to find the right ones itself. The paper's setting is reported as the ceiling.

Before running any system on the data, I committed a preregistration: the dataset checksum, the folds (grouped by Cochrane review, so no review leaks between tuning and test), the arms, the one primary comparison and the statistics. It is in the repo with its commit date. Retrieval settings were tuned only on retrieval recall in held-out folds, never on answer accuracy. Every arm uses the same reader model, the same prompt and the same 6,000-word evidence budget.

The baseline I had to beat is the strongest one I could build: BM25 plus dense embeddings fused and then reranked with a cross-encoder, tuned the same way. I also ran HippoRAG 2 on the same extracted facts, plain BM25, dense alone, closed-book, and the oracle ceiling.

## Results

On all 284 questions, Corroborate scored **{{ACC_OURS}}** against **{{ACC_BASELINE}}** for the tuned hybrid with reranker. The difference is **{{DELTA}} points**, paired bootstrap 95% CI **{{DELTA_CI}}**, exact McNemar p = **{{MCNEMAR_P}}**.

The preregistered prediction was that the graph should tie on single-study questions and gain on multi-study ones. Single-study: {{ACC_SINGLE_OURS}} vs {{ACC_SINGLE_BASELINE}}. Multi-study (155 questions, 2 to 11 trials each): {{ACC_MULTI_OURS}} vs {{ACC_MULTI_BASELINE}}. Recall of the relevant studies at equal context budget: {{RECALL_OURS}} vs {{RECALL_BASELINE}}.

For reference: closed-book {{ACC_CLOSED}}, BM25 {{ACC_BM25}}, HippoRAG 2 {{ACC_HIPPORAG}}, oracle evidence {{ACC_ORACLE}}.

Two ablations matter most. Turning graph traversal off drops accuracy to {{ACC_GRAPH_OFF}}, which isolates what the structure contributes. Running the identical algorithm on an in-memory store instead of HydraDB gives {{ACC_INMEM}}. I expected that number to be close to ours, and I report it either way. If it matches, the accuracy comes from the data model, and the database's contribution is the storage features below, not points on the benchmark.

Online cost is {{COST_PER_Q}} per question. Live latency is p50 {{P50}}, p95 {{P95}}. The deployed app has a `/api/parity` endpoint that reruns all 284 questions against the live database, so the numbers above are checkable against what is actually serving.

## What HydraDB and SelfGraph made possible

Honest version: a graph data model is what wins here, and you could store it elsewhere. What HydraDB and SelfGraph gave me was the parts that turn a benchmark trick into a product a regulated buyer could trust.

- **Time-aware reads.** SelfGraph's `as_of` reads let me ask "what did the evidence say before this review was published", which is the supersession question reviewers actually have. I did not have to build bitemporal storage.
- **Provenance on every fact.** Each Finding carries its source study, so the verdict can always show the quote and date it rests on.
- **Answerability checks.** `check_answerable` gives a principled place to abstain, instead of letting the reader guess.
- **A durable, queryable store.** The graph persists, serves the live app and the parity run from the same data, and can be inspected with Cypher during development.

## Limitations

- 284 questions is small. The 95% interval is about plus or minus 5.5 points for a single arm, which is why everything is paired and the CI is on the difference.
- 329 studies is a small corpus. Real reference checking runs over the open literature, where coverage gaps are the main failure mode.
- Gold labels come from Cochrane conclusions, which are themselves judgement calls on uncertain evidence.
- Finding extraction uses an LLM. Extraction errors flow into the graph. The error taxonomy in the repo counts them.
- The reader model may have seen these Cochrane reviews in training. The closed-book arm ({{ACC_CLOSED}}) measures how much.
- Retraction checks are not built yet. Corroborate does not flag retracted studies today.

## Try it

- Demo: {{DEMO_URL}}
- Code, preregistration and every result file: https://github.com/Adwaitbytes/corroborate
- Walkthrough video: {{VIDEO_URL}}

`make eval` replays every cached model call offline and regenerates every table in this post. If a number here does not match what it prints, that is a bug and I want to hear about it.

Built by Adwait Keshari for the HydraDB hackathon, on HydraDB and SelfGraph.
