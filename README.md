<a href="https://corroborate.vercel.app">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="docs/assets/banner-light.png">
    <img alt="Corroborate. Every clinical claim, traced to the trial behind it." src="docs/assets/banner-light.png" width="100%">
  </picture>
</a>

<p align="center">
  <a href="https://corroborate.vercel.app"><img alt="Live demo" src="https://img.shields.io/badge/live_demo-corroborate.vercel.app-1E3BD6?style=flat-square&labelColor=0A1868"></a>
  <a href="results/parity.json"><img alt="Production parity 284 of 284" src="https://img.shields.io/badge/production_parity-284%2F284-1E3BD6?style=flat-square&labelColor=0A1868"></a>
  <a href="https://github.com/Adwaitbytes/corroborate/actions/workflows/verify.yml"><img alt="verify workflow status" src="https://github.com/Adwaitbytes/corroborate/actions/workflows/verify.yml/badge.svg"></a>
  <a href="infra/docker-compose.yml"><img alt="HydraDB 0.5.0" src="https://img.shields.io/badge/HydraDB-0.5.0-1E3BD6?style=flat-square&labelColor=0A1868"></a>
  <a href="PREREGISTRATION.md"><img alt="Preregistered" src="https://img.shields.io/badge/protocol-preregistered-1E3BD6?style=flat-square&labelColor=0A1868"></a>
  <a href="LICENSE"><img alt="License MIT" src="https://img.shields.io/badge/license-MIT-1E3BD6?style=flat-square&labelColor=0A1868"></a>
</p>

<p align="center">
  <a href="https://corroborate.vercel.app"><b>Live app</b></a>
  &nbsp;·&nbsp;
  <a href="#judge-it-in-90-seconds"><b>Judge in 90 s</b></a>
  &nbsp;·&nbsp;
  <a href="#results"><b>Results</b></a>
  &nbsp;·&nbsp;
  <a href="#reproduce"><b>Reproduce</b></a>
  &nbsp;·&nbsp;
  <a href="docs/X_ARTICLE.md"><b>Article</b></a>
  &nbsp;·&nbsp;
  <a href="docs/GTM.md"><b>GTM</b></a>
</p>

<br>

Corroborate checks a clinical claim such as "drug A lowers pain compared with placebo" against the trials behind it. It parses the claim into intervention, comparator and outcome, walks a SelfGraph evidence graph stored in HydraDB to every trial finding on that comparison, and answers with a verdict, the graph path to each study, a verbatim sentence from each study, the study dates, and an explicit "insufficient data" when nothing in the graph answers the claim. We tested it against the strongest fair baselines we could build on MedEvidence, under a preregistered protocol. It did not beat them. This README reports that result and what we learned from it.

<table>
  <tr>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/assets/screen-verdict-dark.png">
        <source media="(prefers-color-scheme: light)" srcset="docs/assets/screen-verdict-light.png">
        <img alt="A checked claim on /check: the verdict, how the studies point, retriever, latency and cost" src="docs/assets/screen-verdict-light.png" width="100%">
      </picture>
      <p align="center"><sub><b>Verdict.</b> The claim, the verdict, how the studies point, and what the check cost.</sub></p>
    </td>
    <td width="50%" valign="top">
      <picture>
        <source media="(prefers-color-scheme: dark)" srcset="docs/assets/screen-graph-path-dark.png">
        <source media="(prefers-color-scheme: light)" srcset="docs/assets/screen-graph-path-light.png">
        <img alt="The graph path from the claim's intervention, comparator and outcome to each study, then each study's verbatim quote" src="docs/assets/screen-graph-path-light.png" width="100%">
      </picture>
      <p align="center"><sub><b>Graph path and sources.</b> Every study reached through the graph, each with its date and a verbatim quote.</sub></p>
    </td>
  </tr>
</table>

> [!IMPORTANT]
> **What works.** Every finding quote the graph stores is a verbatim span of its source study, up to case and whitespace (4,606 of 4,606; non-verbatim quotes are dropped at extraction). The API answers "as of" a date by keeping only studies published by then, and returns *insufficient data* without calling the model when no study is dated on or before that date. For an off-topic claim the retriever still returns studies, and it is the reader that abstains. The whole benchmark replays offline from a published cache with every preregistered comparison unchanged; the only differing records come from one duplicated benchmark question. A check costs about $0.002 in model calls, and HydraDB graph retrieval took 64 ms at p50 in the benchmark (local HydraDB on a laptop). **What does not:** on the preregistered benchmark it is not more accurate than a hybrid retriever with a reranker (accuracy 0.567 versus 0.609, means of three runs), as the next sections show.

Production parity and load-test results from the deployed backend are in [results/parity.json](results/parity.json) and [results/loadtest.json](results/loadtest.json); the numbers in this README come from the offline benchmark only.

Author: Adwait Keshari. Links: [preregistration](PREREGISTRATION.md) · [full results](results/RESULTS.md) · [post-hoc analysis](results/ANALYSIS.md) · [reproduce](docs/REPRODUCE.md) · [replay cache on Hugging Face](https://huggingface.co/datasets/Adwaitkeshari/corroborate-eval-cache) · [upstream issues](oss/FILED.md) · [go-to-market](docs/GTM.md) · [X article](docs/X_ARTICLE.md) · [walkthrough script](docs/WALKTHROUGH_SCRIPT.md) · [launch storyboard](docs/LAUNCH_VIDEO.md)

<details>
<summary><b>Contents</b></summary>

- [Judge it in 90 seconds](#judge-it-in-90-seconds)
- [Headline result, honestly](#headline-result-honestly)
- [How it works](#how-it-works)
- [Results](#results): [preregistered tests](#preregistered-tests), [ablations](#ablations-including-the-in-memory-control), [ceiling and floor](#ceiling-and-floor), [trust, latency and cost](#trust-latency-and-cost), [exploratory: HydraDB native retrieval](#exploratory-hydradb-native-retrieval)
- [Why the graph system lost](#why-the-graph-system-lost)
- [What HydraDB and SelfGraph do in the product](#what-hydradb-and-selfgraph-do-in-the-product)
- [Reproduce](#reproduce)
- [Open-source contributions](#open-source-contributions)
- [Limitations](#limitations)
- [Preregistration and deviations](#preregistration-and-deviations)
- [License and credits](#license-and-credits)

</details>

## Judge it in 90 seconds

| what you want to check | where |
|---|---|
| Benchmark and split | [PREREGISTRATION.md](PREREGISTRATION.md): frozen protocol, all MedEvidence questions, pinned dataset revision and checksum, folds by Cochrane review |
| Baselines | [results/RESULTS.md](results/RESULTS.md): `bm25`, `dense`, `hybrid`, `hybrid_rerank`, `hipporag2` (a reimplementation), `closed_book` floor, `oracle` ceiling |
| Statistics | [Preregistered tests](#preregistered-tests): cluster-bootstrap CIs, exact McNemar, Holm correction, mean ± sd over three runs |
| Ablations | [Ablations](#ablations-including-the-in-memory-control), including the HydraDB versus in-memory store control |
| Error taxonomy | [results/ANALYSIS.md](results/ANALYSIS.md) and [Why the graph system lost](#why-the-graph-system-lost) |
| as_of and provenance audit | [results/AUDIT.md](results/AUDIT.md) and [the audit table](#as_of-and-provenance-audit-post-hoc-descriptive): `make audit`, also run by `make verify`; no key, no model call, no HydraDB |
| Live app | https://corroborate.vercel.app |
| Parity | https://corroborate-backend.vercel.app/api/parity and [results/parity.json](results/parity.json) |
| Load test | [results/loadtest.json](results/loadtest.json) |
| Reproduce | [docs/REPRODUCE.md](docs/REPRODUCE.md): `make data cache eval`, offline; `make verify` |
| Open source | [selfgraph issue A](https://github.com/hydra-db/selfgraph/issues/1597) and [selfgraph issue B](https://github.com/hydra-db/selfgraph/issues/1598), both approved by a maintainer, who reproduced them on commit `c727aca6`. Fix PRs [A](https://github.com/hydra-db/selfgraph/pull/1623) and [B](https://github.com/hydra-db/selfgraph/pull/1624) are open and awaiting review, not merged |
| Go-to-market | [docs/GTM.md](docs/GTM.md) |
| Article | [docs/X_ARTICLE.md](docs/X_ARTICLE.md) |
| Videos | [Technical walkthrough](https://github.com/Adwaitbytes/corroborate/releases/download/videos-v1/corroborate-walkthrough-face.mp4): presented on camera by the author in their own voice, over real screen recordings. An [earlier cut](https://github.com/Adwaitbytes/corroborate/releases/download/videos-v1/corroborate-walkthrough.mp4) is narrated by an AI clone of the author's voice (Tabi / Mistral Voxtral). [Launch film](https://github.com/Adwaitbytes/corroborate/releases/download/videos-v1/corroborate-launch.mp4) and its [square cut](https://github.com/Adwaitbytes/corroborate/releases/download/videos-v1/corroborate-launch-square.mp4): AI voiceover (Gemini TTS, voice Despina). All on the [release page](https://github.com/Adwaitbytes/corroborate/releases/tag/videos-v1) |

## Headline result, honestly

> [!CAUTION]
> **The preregistered primary hypothesis (H1: our HydraDB + SelfGraph system is more accurate than hybrid retrieval with a cross-encoder reranker) is not supported.**

- Accuracy over all 284 MedEvidence questions, mean ± sd of three reader runs: `hydragraph` 0.567 ± 0.007, `hybrid_rerank` 0.609 ± 0.009.
- Preregistered test (run 1): accuracy 0.567 versus 0.599, difference -0.032, 95% cluster-bootstrap CI [-0.076, +0.012], exact McNemar p = 0.16 (12 questions only ours got right, 21 only the baseline got right). Not significant.
- Exploratory, all three runs: the graph system is slightly worse, difference -0.042 (95% CI -0.077 to -0.009).
- H2 (a larger gain on multi-study questions) and H3 (higher study recall) are not supported either. The deficit sits mostly in single-study questions (-0.062, Holm-adjusted p 0.424).

**What it means.** With this reader (Claude Haiku), retrieval is not the bottleneck. A conventional hybrid retriever with a reranker already scores within noise of the oracle that hands the reader the gold studies (0.615; oracle minus baseline +0.006, 95% CI [-0.040, +0.050]). There was little room for any retriever to win. In the tuned configuration the graph supplies the passages of a single best-matched study and dense retrieval fills the rest of the budget, so the graph acts on the answer mainly through its notes. Those notes to the reader (a tally of finding directions, and an abstention hint) moved more answers away from the gold label than towards it: on the 133 questions where the tally appeared, accuracy was 0.629 with it and 0.659 without it (difference -0.030, 95% CI [-0.062, -0.006], exploratory), and the full system made 17 false "insufficient data" calls on run 1 against the baseline's 8. The graph retriever is fast and its provenance is real, but on this benchmark it does not make answers more accurate.

## How it works

```mermaid
flowchart TB
  subgraph ingest["Ingest, once"]
    S["MedEvidence studies,<br/>400-word chunks"] --> X["Haiku extraction per chunk:<br/>findings with verbatim quotes"]
  end
  subgraph query["Per claim, no LLM in retrieval"]
    Q[Claim or question] --> P["Rule-based parse:<br/>intervention, comparator, outcome"]
    P --> M["Entity match:<br/>lexical + Qwen3 embedding"]
  end
  X --> G[("HydraDB via SelfGraph<br/>Study, Finding, Treatment, Outcome<br/>SAME_AS synonym edges<br/>event time = study date")]
  G --> W["Graph walk: synonym hop, findings on<br/>all three roles ranked first"]
  M --> W
  M -- "no study dated on<br/>or before as_of" --> A["Insufficient data,<br/>no model call"]
  W --> E["Source chunks of the best-matched<br/>studies, each with its graph path"]
  W --> N["Notes: finding tally,<br/>or abstention hint"]
  Q --> D[Dense fill of the remaining budget]
  E --> R["Frozen reader, claude-haiku-5-5:<br/>label, cited studies, rationale"]
  D --> R
  N --> R
  K[("LLM cache keyed by request hash,<br/>published on Hugging Face")] -. offline replay .-> R
  R --> V["Verdict, graph path and verbatim<br/>quote per study, study dates"]
  V -. "/api/parity: deployed retriever<br/>vs committed run 1" .-> PR[Parity report]
  classDef store fill:#1E3BD6,stroke:#0A1868,color:#F2E8D5
  classDef out fill:#F2E8D5,stroke:#1E3BD6,color:#0A1868
  class G,K store
  class V,A out
  style ingest fill:transparent,stroke:#1E3BD6
  style query fill:transparent,stroke:#1E3BD6
```

The baselines use the same chunks and reader: BM25, dense (Qwen3-Embedding-0.6B), their reciprocal-rank fusion, the fusion plus a `BAAI/bge-reranker-v2-m3` cross-encoder, and a HippoRAG 2 reimplementation over the same extracted facts.

## Results

All arms share the same chunks, the same 6,000-word evidence budget, the same frozen reader prompt and the same reader model (`claude-haiku-5-5`). Retrieval settings were cross-fit on retrieval recall only, never on answer accuracy. Latency is per question, retrieval plus reader, pooled over runs.

| arm | role | accuracy (mean ± sd, 3 runs) | macro-F1 | study recall | $ / question | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|
| `oracle` | ceiling: gold studies given to the reader | 0.615 ± 0.009 | 0.628 | 1.000 | 0.0011 | 2,608 | 4,855 |
| `hybrid_rerank` | primary baseline | 0.609 ± 0.009 | 0.619 | 0.945 | 0.0020 | 4,649 | 7,467 |
| `bm25` | baseline | 0.592 ± 0.013 | 0.597 | 0.891 | 0.0020 | 3,064 | 5,741 |
| `hybrid` | baseline | 0.581 ± 0.004 | 0.586 | 0.924 | 0.0020 | 3,075 | 5,703 |
| `dense` | baseline | 0.577 ± 0.004 | 0.583 | 0.925 | 0.0021 | 3,113 | 5,621 |
| `hipporag2` | graph baseline (reimplemented) | 0.580 ± 0.012 | 0.586 | 0.937 | 0.0021 | 3,112 | 5,715 |
| `hydragraph` | **ours**: HydraDB + SelfGraph | 0.567 ± 0.007 | 0.572 | 0.932 | 0.0021 | 3,511 | 5,989 |
| `closed_book` | floor: no retrieval | 0.378 ± 0.013 | 0.364 | 0.000 | 0.0004 | 3,399 | 5,264 |

### Preregistered tests

Against the primary baseline `hybrid_rerank`. Exact McNemar on run 1 (b / c = questions only ours / only the baseline got right), paired bootstrap 95% CI resampling Cochrane reviews (10,000 resamples), Holm correction across the secondary family. The last row is exploratory and was not preregistered.

| test | measure, subset | n | hydragraph | hybrid_rerank | Δ | 95% CI | b / c | McNemar p | Holm p |
|---|---|---|---|---|---|---|---|---|---|
| H1 (primary) | accuracy, all, run 1 | 284 | 0.567 | 0.599 | -0.032 | [-0.076, +0.012] | 12 / 21 | 0.163 | n/a |
| H2 | accuracy, multi-study, run 1 | 155 | 0.587 | 0.594 | -0.006 | [-0.071, +0.060] | 10 / 11 | 1.000 | 1.000 |
| H2 | accuracy, single-study, run 1 | 129 | 0.543 | 0.605 | -0.062 | [-0.120, -0.013] | 2 / 10 | 0.039 | 0.424 |
| H3 | study recall, all | 284 | 0.932 | 0.945 | -0.013 | [-0.040, +0.013] | n/a | n/a | n/a |
| exploratory | accuracy, all, mean of 3 runs | 284 | 0.567 | 0.609 | -0.042 | [-0.077, -0.009] | n/a | n/a | n/a |

### Ablations, including the in-memory control

Each ablation against the full system, run 1, Holm-corrected within this family. These comparisons against the full system are exploratory; [RESULTS.md](results/RESULTS.md) tests each ablation against the primary baseline inside the preregistered secondary family.

<details>
<summary><b>Ablation table and notes</b>: five variants of the graph arm, including the HydraDB versus in-memory store control</summary>

| ablation | what changes | accuracy (mean ± sd) | study recall | Δ vs hydragraph, run 1 | 95% CI | McNemar p | Holm p |
|---|---|---|---|---|---|---|---|
| `hydragraph_traversal_off` | no synonym hop or three-way finding intersection, so no tally | 0.589 ± 0.018 | 0.938 | +0.042 | [+0.013, +0.074] | 0.008 | 0.038 |
| `hydragraph_aggregation_off` | no graph tally note | 0.581 ± 0.016 | 0.932 | +0.018 | [+0.000, +0.041] | 0.125 | 0.375 |
| `hydragraph_vector_seed_off` | lexical-only entity matching, no dense fill | 0.531 ± 0.011 | 0.722 | -0.046 | [-0.093, -0.003] | 0.066 | 0.264 |
| `hydragraph_abstention_off` | no abstention note | 0.582 ± 0.007 | 0.932 | +0.007 | [-0.027, +0.045] | 0.815 | 1.000 |
| `hydragraph_memory` | same algorithm on an in-memory store instead of HydraDB | 0.567 ± 0.007 | 0.932 | +0.000 | [+0.000, +0.000] | 1.000 | 1.000 |

- **HydraDB versus an in-memory store.** Running the identical retriever on an in-memory SelfGraph store produced byte-identical reader requests for every question and run (every one was served from the cache entries the HydraDB arm had written), so accuracy is identical by construction. The store changes latency, not answers. The tiny citation differences in the trust table come from one duplicated benchmark question (see Reproduce).
- **Graph traversal off is the best graph variant.** Dropping synonym hops and the three-way finding intersection (which also removes the tally) scored higher than the full system on run 1 (+0.042, 95% CI [+0.013, +0.074], Holm p 0.038). This is exploratory and the three-run difference is smaller; we report it because it points the same way as the tally result.
- **Vector seeding matters.** Lexical-only matching without the dense fill loses study recall and accuracy. The graph alone does not find enough of the evidence.

</details>

### Ceiling and floor

| comparison | Δ accuracy, run 1 | 95% CI | Δ accuracy, mean of 3 runs | 95% CI |
|---|---|---|---|---|
| `oracle` minus `hybrid_rerank` | +0.007 | [-0.047, +0.059] | +0.006 | [-0.040, +0.050] |
| `oracle` minus `hydragraph` | +0.039 | [-0.018, +0.096] | +0.048 | [+0.000, +0.097] |
| `hybrid_rerank` minus `closed_book` | +0.211 | [+0.133, +0.288] | +0.231 | [+0.157, +0.302] |

The oracle ceiling (the paper's setting, gold studies handed to the reader) is barely above the best retriever, while retrieval of any kind is far above closed-book. Better retrieval cannot buy much more accuracy from this reader on this benchmark.

### Trust, latency and cost

Means over three runs. Retrieval latency is measured on a laptop (Apple silicon, models on MPS); reader latency is the Anthropic API under each run's concurrency, so it also reflects API load at the time.

#### as_of and provenance audit (post-hoc, descriptive)

`make audit` (`bench/src/bench/audit.py`, also run by `make verify`) replays the studies the `hydragraph` arm returned for every question, identical in all three runs, through the API's own `ClaimChecker.check` at a grid of cutoffs plus the day of and the day before each retrieved study's date, with a counting reader in place of the model. It then re-checks every finding in `results/graph/findings.jsonl` against its source chunk and every edge of the graph facts SelfGraph loads. No retriever, reader, threshold or score was changed; HydraDB retrieval itself is not re-run, and SAME_AS synonym edges (built from embeddings) are not audited. Every MedEvidence study is dated, so the undated case is covered by unit tests only. Detail in [results/AUDIT.md](results/AUDIT.md).

| audit check (post-hoc, descriptive) | result |
|---|---|
| as_of checks (questions × cutoffs) | 7,208 (284 questions) |
| studies returned dated after as_of (leaks) | 0 |
| studies dated on or before as_of but dropped | 0 |
| abstentions without a model call | 975 / 975 |
| reader called with no study left, or skipped with one | 0 |
| undated studies retrieved | 0 |
| finding quotes verbatim in their chunk, up to case and whitespace | 4,606 / 4,606 |
| findings whose study or chunk is not in the dataset | 0 |
| graph edges not resolving to a loaded node | 0 of 18,327 |

<details>
<summary><b>Citation, abstention, parse and latency table</b>: seven arms</summary>

| arm | citation P | citation R | insufficient-data P | insufficient-data R | parse ok | retrieval p50 / p95 ms | reader p50 / p95 ms |
|---|---|---|---|---|---|---|---|
| `oracle` | 1.000 | 0.851 | 0.775 | 0.719 | 0.998 | 0 / 0 | 2,608 / 4,855 |
| `hybrid_rerank` | 0.877 | 0.792 | 0.766 | 0.746 | 0.996 | 1,749 / 2,391 | 3,042 / 5,734 |
| `bm25` | 0.871 | 0.746 | 0.679 | 0.781 | 0.998 | 1 / 1 | 3,063 / 5,741 |
| `hipporag2` | 0.873 | 0.780 | 0.701 | 0.693 | 0.996 | 12 / 13 | 3,100 / 5,703 |
| `hydragraph` | 0.890 | 0.751 | 0.601 | 0.728 | 0.996 | 64 / 366 | 3,425 / 5,841 |
| `hydragraph_memory` | 0.889 | 0.750 | 0.601 | 0.728 | 0.996 | 156 / 803 | 3,425 / 5,841 |
| `closed_book` | n/a | 0.000 | 0.218 | 0.316 | 1.000 | 0 / 0 | 3,399 / 5,264 |

The graph retriever is much faster than reranking (no cross-encoder at query time), and HydraDB was faster than the in-memory store here. End-to-end latency is dominated by the reader call. Online cost per question is about the same for every retrieval arm ($0.0021 for ours), because the reader's input tokens dominate it.

</details>

#### Accuracy against retrieval latency (post-hoc, descriptive)

<img src="docs/assets/efficiency.svg" alt="Scatter of answer accuracy against retrieval p50 latency on a log scale for six retrieval arms, with the accuracy-latency frontier through hybrid, bm25 and hybrid_rerank; hydragraph sits below and to the right of bm25 and hybrid." width="720">

Built by `bench.efficiency` from the committed result files; no new runs, nothing tuned. The graph retriever is not on the frontier: `bm25`, `hybrid`, `dense` and `hipporag2` are each both more accurate and faster at retrieval, and `hybrid_rerank` is the most accurate at about 27 times its retrieval latency. Many of these gaps are about one run-to-run sd, so the frontier ranks means, not settled differences. Online cost per question is the reader call and is within two hundredths of a cent across retrieval arms; the graph adds a one-time extraction of $1.92. Question embeddings are precomputed, so the dense and hybrid latencies exclude query encoding.

| arm | accuracy, mean ± sd of 3 runs | retrieval p50 ms | online $/question | on accuracy-latency frontier |
|---|---|---|---|---|
| `hybrid_rerank` | 0.609 ± 0.009 | 1,749.0 | 0.0020 | yes |
| `bm25` | 0.592 ± 0.013 | 0.5 | 0.0020 | yes |
| `hybrid` | 0.581 ± 0.004 | 0.4 | 0.0020 | yes |
| `hipporag2` | 0.580 ± 0.012 | 12.2 | 0.0021 | no |
| `dense` | 0.577 ± 0.004 | 0.5 | 0.0021 | no |
| `hydragraph` | 0.567 ± 0.007 | 64.5 | 0.0021 | no |
| `oracle` | 0.615 ± 0.009 | 0.0 | 0.0011 | not ranked (ceiling) |
| `closed_book` | 0.378 ± 0.013 | 0.0 | 0.0004 | not ranked (floor) |

### Exploratory: HydraDB native retrieval

**Post-hoc, exploratory arm added after the preregistered analysis; not part of H1-H3** ([deviation 7](PREREGISTRATION.md#deviations)). It asks how HydraDB does with its own built-in retrieval, called as a product user would call it, instead of our graph walk. HydraDB itself has no vector or full-text index, so its retrieval API is SelfGraph's: `hydradb_native` calls SelfGraph `search` on a default-configured graph over the same local HydraDB 0.5.0 node, with BM25 seeds and no reranking (the `balanced` defaults). Each of the 1,673 shared chunks is one SelfGraph source, and passage hits are packed into the same 6,000-word budget for the same reader, prompt and scoring, three runs. The settings were written down before any run, and nothing was tuned. The arm is kept out of `results/summary.json`, `RESULTS.md` and the analysis, so no preregistered number or Holm adjustment changes; its own files are [results/hydradb_native/SUMMARY.md](results/hydradb_native/SUMMARY.md) and `summary.json`.

| exploratory, post-hoc (not preregistered) | accuracy (mean ± sd, 3 runs) / Δ and 95% CI | study recall | $ / question | retrieval p50 ms |
|---|---|---|---|---|
| `hydradb_native` | 0.602 ± 0.016 | 0.895 | 0.0020 | 968.2 |
| `hybrid_rerank` | 0.609 ± 0.009 | 0.945 | 0.0020 | 1,749.0 |
| `hydragraph` | 0.567 ± 0.007 | 0.932 | 0.0021 | 64.5 |
| `hydradb_native` vs `hybrid_rerank`, run 1 | +0.021 [-0.023, +0.064] | b / c 21 / 15 | McNemar p 0.405 |  |
| `hydradb_native` vs `hydragraph`, run 1 | +0.053 [+0.004, +0.105] | b / c 24 / 9 | McNemar p 0.014 |  |

HydraDB's built-in retrieval is more accurate than our graph walk and within one run-to-run sd of `hybrid_rerank`, below it on the three-run mean and above it on run 1, with a CI that spans zero. It does not beat the reranked hybrid baseline. Its study recall is the lowest of the three, and its retrieval is slower than `bm25` because each query scans every stored passage over Bolt. The run-1 comparisons are single exploratory tests, not Holm-corrected.

## Why the graph system lost

Full detail, examples and slices are in [results/ANALYSIS.md](results/ANALYSIS.md). Everything in this section is post hoc and descriptive.

<details>
<summary><b>Error taxonomy of the discordant pairs</b></summary>

**Error taxonomy of the discordant pairs.** Each question where exactly one of `hydragraph` and `hybrid_rerank` was right (run 1) is classified by the error of the arm that got it wrong, using fixed rules applied in order. Factors are not exclusive.

| error of the arm that got it wrong (run 1) | hydragraph wrong, hybrid_rerank right | hybrid_rerank wrong, hydragraph right |
|---|---|---|
| parse failure | 0 | 2 |
| false abstention | 4 | 1 |
| missed abstention | 2 | 2 |
| direction flip | 0 | 0 |
| no difference vs uncertain | 8 | 3 |
| missed effect | 5 | 3 |
| spurious effect | 2 | 1 |
| **total discordant pairs** | 21 | 12 |
| *factor:* graph tally contradicts gold | 7 | 2 |
| *factor:* abstention note shown | 11 | 7 |
| *factor:* loser missing a relevant study | 7 | 5 |

The largest group is "no difference" read as "uncertain effect". Retrieval misses explain a minority of losses on both sides: the losing arm lacked a relevant study in 7 of 21 and 5 of 12 pairs.

</details>

**The graph contributes little evidence.** Cross-fit tuning on study recall chose `max_studies = 1` in every fold (`results/tuning/hydragraph.json`): the graph adds the matched chunks of its single best study, and dense retrieval fills the rest of the 6,000 words. Pulling more graph studies used the budget on full-text chunks and lowered recall (deviation 2). So `hydragraph` sees nearly the same passages as a dense retriever, and differs mostly in the notes.

<details>
<summary><b>The graph tally, with two worked examples</b></summary>

**The graph tally.** On questions where the graph matched findings on all of intervention, comparator and outcome, the reader saw a note such as "3 studies report findings ...: 1 no difference, 1 lower (significant), 1 higher".

| graph tally (post hoc) | value |
|---|---|
| questions where the graph found an exact finding match and showed a tally | 133 of 284 |
| tally's plurality label equals gold | 61 of 133 |
| reader's run-1 label equals the tally's label | 67 of 133 |
| share of tallied studies that are relevant | 0.624 |
| share of relevant studies that appear in the tally | 0.739 |
| accuracy on these questions, hydragraph vs aggregation off (mean of 3 runs) | 0.629 vs 0.659 |
| Δ, mean of 3 runs (95% CI) | -0.030 [-0.062, -0.006] |

The tally is built from every extracted finding, including secondary time points and non-significant trends, so it often looks more conflicted than the Cochrane synthesis behind the gold label. Two examples, chosen by a fixed rule (lowest question id in the group):

- **Question 4** (chromoscopy vs conventional endoscopy, lesions detected; gold *higher*). The tally read "1 no difference, 1 lower (significant), 1 higher"; `hydragraph` answered *uncertain effect*, `hybrid_rerank` *higher*.
- **Question 81** (indoor residual spraying plus nets vs nets alone, malaria prevalence; gold *no difference*). The tally read "2 lower, 1 unclear, 1 higher"; `hydragraph` answered *uncertain effect*, `hybrid_rerank` *no difference*.

</details>

**Abstention.** The abstention note ("the graph holds no finding comparing ... The evidence may be insufficient") appeared on about half the questions, because exact matching of question terms to graph entities is strict. It lowered insufficient-data precision (0.601 versus 0.766 for the baseline): the reader abstained on answerable questions.

**Extraction quality.** One Haiku call per chunk (1,673 calls, $1.92 once, $0.0068 per question amortised) produced 4,606 findings. Every kept quote is verbatim in its source chunk up to case and whitespace (13 non-verbatim quotes were dropped at extraction) and every relevant study has at least one finding. The weak link is not extraction coverage but matching a question's wording to the right findings and summarising them faithfully.

## What HydraDB and SelfGraph do in the product

These are provenance and product features, not accuracy gains; the benchmark above shows they do not improve answers. Each is in the code today.

| capability | what the user sees | where |
|---|---|---|
| Graph paths | For each study, the walk intervention, comparator, outcome, study (year), finding direction and significance, oriented to the claim: a finding reported the other way round is flipped | `bench/src/bench/graph/retriever.py` (`_path`), `app/api/src/corroborate_api/core.py` (`parse_path`) |
| Verbatim provenance | Extraction keeps a finding only if its quote is a verbatim span of its chunk; the UI shows the sentence of each study that best matches the claim, copied verbatim (cut at a length limit) | `bench/src/bench/graph/extract.py` (`verbatim_span`), `core.py` (`pick_quote`) |
| Study dates and time travel | Studies are loaded with their publication date as SelfGraph event time; the graph retriever takes `as_of`, passes it to its SelfGraph reads and drops later studies from the dense fill; the API's `as_of` keeps only studies published on or before that date | `bench/src/bench/graph/store.py`, `retriever.py`, `core.py` (`filter_as_of`) |
| Abstention | When no retrieved study is dated on or before the `as_of` date, the API answers insufficient data without calling the model (an off-topic claim still retrieves studies, and the reader decides whether to abstain); otherwise the retriever tells the reader which question terms the graph does not contain | `core.py` (`ClaimChecker.check`), `retriever.py` (`_abstain`) |
| Per-study effect tally | Studies grouped with their finding direction, counted by effect | `core.py` (`group_by_study`, `tally`) |

A vector index returns passages ranked by similarity, and with date metadata it can filter them by date. It does not say which trial finding a passage supports, in which direction and with what significance, or that two differently worded interventions are the same node. Whether users value that is a product question this benchmark does not answer.

## Reproduce

Every LLM call is cached by a hash of its full request. The cache is published, so the whole evaluation replays offline with no API key and no paid call; any cache miss is an error.

```sh
git clone https://github.com/Adwaitbytes/corroborate && cd corroborate
make data                 # MedEvidence at the preregistered revision, sha256-checked
make cache                # replay cache from Hugging Face at a pinned revision, sha256-checked
make hydra-up graph-load  # HydraDB in Docker, graph loaded from results/graph/findings.jsonl (no LLM calls)
make eval                 # replays all 13 arms x 3 runs offline, then RESULTS.md, summary.json, ANALYSIS.md
make check                # lint, strict types, tests, and every README number against the result files
```

Needs `uv`, `zstd`, Docker for the HydraDB arms, and the open embedding and reranker models from Hugging Face. [docs/REPRODUCE.md](docs/REPRODUCE.md) records a run of this from a fresh clone and the field-by-field diff against the committed results (`scripts/compare_replay.py`).

> [!NOTE]
> **One known gap.** MedEvidence contains one duplicated question (ids 228 and 229: same text, gold label and evidence). Their reader requests are byte-identical, so they share one cache entry, but during the live runs both were sent concurrently and the cache kept only the last response. A replay therefore gives both the same answer, while the committed results hold the two live answers. Every other record replays exactly. The effect is confined to question 228: its label changes in one cell (`closed_book` run 3, one more correct answer), and its citations or token counts in a few others. The preregistered comparisons use run 1, where no label changes. We kept the committed results as scored and document the difference rather than overwrite them.

## Open-source contributions

Building the graph arm on HydraDB surfaced performance problems in SelfGraph. Two are filed upstream with failing fixtures, measurements and fix branches: `check_answerable` reading the whole namespace on HydraDB, where one call took 485 s on our graph ([hydra-db/selfgraph#1597](https://github.com/hydra-db/selfgraph/issues/1597)), and time-travel (`as_of`) reads skipping the seed index ([hydra-db/selfgraph#1598](https://github.com/hydra-db/selfgraph/issues/1598)). A third problem we hit (evidence upserts timing out during bulk load) was already covered upstream, so we did not file a duplicate. A maintainer approved both issues after reproducing them on commit `c727aca6`; the fixes are open as [hydra-db/selfgraph#1623](https://github.com/hydra-db/selfgraph/pull/1623) (closes #1597) and [hydra-db/selfgraph#1624](https://github.com/hydra-db/selfgraph/pull/1624) (closes #1598), awaiting review and not merged. Details, repros and patches are in [oss/](oss/), filed issues in [oss/FILED.md](oss/FILED.md), and all findings in [oss/FINDINGS.md](oss/FINDINGS.md).

## Limitations

<details>
<summary><b>Ten limitations</b>: sample size, reader, corpus, design leakage, baselines, abstention, parsing, cache race, latency, post-hoc analysis</summary>

- **Small N.** 284 questions from 100 Cochrane reviews. Confidence intervals are wide; a true difference of a few points either way cannot be ruled out.
- **One reader, and a small one.** Claude Haiku was chosen for a $50 project budget (deviation 1). A stronger reader might use the graph's notes better, or might widen the gap between retrieval and the oracle. We did not test that.
- **A pooled corpus is easier than real literature.** All systems search only the 329 studies cited by the benchmark's reviews, so nearly everything retrieved is on topic. A real search over all of PubMed would be harder for every arm, and might favour the graph's structure more, or less.
- **The graph design saw recall labels from every fold** (deviation 2). It was revised using retrieval recall before any graph arm was scored, never answer accuracy, but its retrieval design is not strictly held out.
- **HippoRAG 2 is our reimplementation** (deviation 4), without the LLM triple filter, so it may understate the published method.
- **Abstention is a simplified check** (deviation 3): SelfGraph's `check_answerable` was too slow on HydraDB, so the note lists unmatched question terms instead.
- **LLM-free query side.** Question parsing and the tally are rules, not models. Their errors (wrong entity match, findings counted in the wrong direction, secondary outcomes in the tally) feed straight into the notes the reader sees.
- **The response cache has a race.** Two identical requests in flight at once are both sent, and the second response overwrites the first. With the duplicated question above, this is why replay is exact for all but one question. A fix (coalescing in-flight identical requests) would not change any scored result.
- **Latency was measured on one laptop** and reader latency depends on API load at run time; treat latency comparisons as indicative.
- **The post-hoc analysis is exploratory.** It was specified after the primary result was known and is not corrected for the number of things we looked at.

</details>

## Preregistration and deviations

The protocol, hypotheses, metrics and statistics were frozen in [PREREGISTRATION.md](PREREGISTRATION.md) before any retrieval system or reader was run. Six deviations are logged there with reasons and timing: the reader model (Haiku instead of Sonnet, for budget), the graph design revision using retrieval recall, the simplified abstention check, the HippoRAG 2 reimplementation, two graph-arm outputs seen in a plumbing check, and (deviation 6, disclosed after scoring) how unparseable reader answers are scored: as insufficient data, 33 of 11,076 answers. Counting them as wrong gives H1 b / c = 12 / 22 (10 net questions of 284 against us, instead of 9), exact McNemar p = 0.12; the conclusion is the same. Per that log, answer accuracy was never used to tune, select or change a retriever, prompt or setting, and nothing was changed after the scored runs.

## License and credits

Code, results and the replay cache: MIT, see [LICENSE](LICENSE).

MedEvidence (Zhang et al., ICLR 2026) is MIT-licensed. The replay cache on Hugging Face contains MedEvidence text and `claude-haiku-5-5` outputs and is released under MIT; see its dataset card.

The site artwork is not MIT-licensed. The halftone statue art is by [@alimdesigner_](https://x.com/alimdesigner_), posted for free use in projects, credit given. The Hippocrates bust photograph is from the Wellcome Collection (M0015717), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Details: [app/web/public/CREDITS.md](app/web/public/CREDITS.md) for the site and [docs/assets/CREDITS.md](docs/assets/CREDITS.md) for the README banner and screenshots.

Built by Adwait Keshari.
