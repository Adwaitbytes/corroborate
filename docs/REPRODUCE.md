# Reproducing the results

Author: Adwait Keshari. Every scored number in this repository is regenerated offline from a published cache of the model's responses. This page says what the commands do, records one run of them from a fresh clone, and lists every difference from the committed results with its cause.

## The quick check: `make verify`

```sh
git clone https://github.com/Adwaitbytes/corroborate && cd corroborate
make verify
```

Needs only `uv`, `curl` and `shasum`; no API key, no LLM cache, no Docker. It downloads the pinned, checksummed MedEvidence CSV if it is missing, runs ruff, pyright and the test suite, checks every README table and decimal against `results/summary.json` and `results/analysis.json`, then rebuilds `summary.json` and `RESULTS.md` from the committed per-run files and requires both byte-identical. It ends with `VERIFY PASS`. From a fresh clone of `e7a8e70` on 15 Dec 2026 it took 33 s with a warm uv cache (158 tests passed). CI runs the same target on every push (`.github/workflows/verify.yml`).

`make verify` proves the tables follow from the run files. It does not re-derive the run files from the model's answers; that is the full replay below.

## The full replay

```sh
git clone https://github.com/Adwaitbytes/corroborate && cd corroborate
make data                 # MedEvidence at the preregistered revision; the loader refuses other bytes
make cache                # replay cache from Hugging Face at a pinned revision, sha256-checked
make hydra-up graph-load  # HydraDB in Docker, graph loaded from results/graph/findings.jsonl
make eval                 # 13 arms x 3 runs replayed offline, then RESULTS.md, summary.json, ANALYSIS.md
```

- `make cache` runs `scripts/fetch_cache.sh`. It downloads two archives from the public dataset [Adwaitkeshari/corroborate-eval-cache](https://huggingface.co/datasets/Adwaitkeshari/corroborate-eval-cache) at revision `4f0c2c3d82540984f70a0f66f832e1ba64944369`, checks their sha256 and unpacks them into `bench/.cache/`. It never overwrites an existing cache unless `FORCE=1`.

  | file | sha256 |
  |---|---|
  | `llm-cache.tar.zst` | `9c3dac217b652182cfa6fc5bcfe279e923172008bcbd7ec2010bbe05d0c02f3b` |
  | `embedding-cache.tar.zst` | `89d97069e42ddef2898e1a19ee43fd9e02ac48d47cbc63087d01db64158edfcb` |

  `llm.sqlite` holds 10,898 responses keyed by the sha256 of the full request: 9,225 reader calls (3,075 distinct requests in each of runs 1 to 3) and the 1,673 fact-extraction calls. `reader_latency.sqlite` holds the wall-clock time of each reader call when it was first made. The embedding caches hold the Qwen3-Embedding-0.6B vectors of chunks, questions and graph entity names, so retrieval does not depend on recomputing them on a GPU.
- The post-hoc, exploratory arm `hydradb_native` (PREREGISTRATION.md, deviation 7) is not part of `make eval`, and its reader calls (made 15 Dec 2026, $1.68) are not in the published cache revision above. Rerunning it needs `ANTHROPIC_API_KEY`: `make native-load` ingests the 1,673 shared chunks into HydraDB namespace `medevidence-native-v2` (about 3 minutes), `make run-hydradb_native` makes the three runs, and `make exploratory` writes `results/hydradb_native/SUMMARY.md` and `summary.json`. `scripts/compare_replay.py` lists its run files as missing from an offline replay.
- `make eval` runs `bench.run --offline` for every arm. The offline backend raises on any cache miss, so a finished replay proves that every reader answer came from the published cache. No API key is needed or read.
- `make graph-load` builds the graph from the committed `results/graph/findings.jsonl` and the embedding cache; it makes no LLM calls. To check that file itself, `python -m bench.graph.extract` replays the 1,673 extraction calls from the same cache.

## A run from a fresh clone

Run on 14 to 15 Dec 2026 (IST) on the author's machine, from a fresh `git clone` of commit `59f4a8b` into an empty directory. Machine: Apple M5 Pro, 24 GB, macOS 27.0, uv 0.12.18, zstd 1.5.7, Docker 29.4.0 with `ghcr.io/hydra-db/hydradb:0.5.0`.

```sh
git clone https://github.com/Adwaitbytes/corroborate.git repro && cd repro
export OMP_NUM_THREADS=4 TOKENIZERS_PARALLELISM=false
make data
make cache
# From here on nothing may reach the Anthropic API or the Hugging Face Hub.
unset ANTHROPIC_API_KEY
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export HYDRADB_TOKEN=...   # token of the local HydraDB node (see below)
(cd bench && ANTHROPIC_API_KEY=offline-replay-no-key uv run python -m bench.graph.extract --workers 4)
git diff --quiet -- results/graph/findings.jsonl && echo "findings.jsonl: identical to the committed file"
make eval
mkdir -p /tmp/committed && git archive HEAD results | tar -x -C /tmp/committed
python3 scripts/compare_replay.py /tmp/committed/results results
```

**HydraDB.** Instead of a second `make hydra-up graph-load`, the clone read the HydraDB node already running on this machine, which `make graph-load` had filled from the same committed `findings.jsonl` (a second `make hydra-up` from another checkout would recreate that container with a new token). The HydraDB contents are checked independently: `hydragraph_memory` rebuilds the graph in process from the clone's own `findings.jsonl` and produced byte-identical reader requests (every one a cache hit on the HydraDB arm's entries, and zero differences below).

Log, abridged:

```text
== 23:48:32 git clone              59f4a8b
== 23:48:36 make data              data/raw/medEvidence.csv: OK
== 23:48:39 make cache             llm-cache.tar.zst: OK
                                   embedding-cache.tar.zst: OK
== 23:49:08 extraction replay      "chunks": 1673, "failed": 0, "findings": 4606
                                   findings.jsonl: identical to the committed file
== 23:49:12 make eval              39 of 39 arm-runs: "284 questions (0 live calls)"
                                   wrote results/RESULTS.md and results/summary.json (13 arms)
                                   wrote results/ANALYSIS.md and results/analysis.json
== 00:01:30 done
```

The whole replay of 13 arms x 3 runs x 284 questions took about 12 minutes. The extraction replay ran with a deliberately invalid API key, so a cache miss would have failed instead of making a paid call; none did. The reader replay runs with the offline backend, which cannot call the API at all.

## Differences from the committed results, and why

Output of `scripts/compare_replay.py`, abridged (the full list names every path):

```text
summary.json: 39 latency values differ (re-measured by design)
summary.json: 74 other values differ
run files: 26 (arm, run, question) rows differ outside timing fields
  closed_book/run3.jsonl question 228: cost_usd, label, output_tokens, rationale
  hipporag2/run1.jsonl question 228: cited_study_ids, cost_usd, output_tokens, rationale
  hybrid_rerank/run3.jsonl question 228: cited_study_ids, cost_usd, output_tokens, rationale
  hydragraph/run1.jsonl question 228: cost_usd, output_tokens, rationale
  hydragraph/run2.jsonl question 228: cited_study_ids, cost_usd, output_tokens, rationale
  ... 21 more, every one question 228 or 229
```

What this means:

- **11,050 of 11,076 records replay exactly** in every field except timing. The 26 that differ are all question 228 or its duplicate 229 (next section). `hydragraph_memory` and `hydragraph_aggregation_off` have no differences at all.
- **Every statistical comparison is identical.** No value under `comparisons` in `summary.json` changed: the H1, H2 and H3 tests, every McNemar count and p-value, every bootstrap CI and every Holm-adjusted p replay exactly, because they use run 1 and no run-1 label changed.
- **Accuracy is identical for 12 of 13 arms.** One label changes: `closed_book` run 3, question 228, from *uncertain effect* to *insufficient data* (the gold label). That moves the closed-book mean accuracy from 0.378 to 0.379 as displayed, with its macro-F1 and insufficient-data precision and recall.
- **Other summary values that move** are means and sds of citation precision and recall (in the third decimal for `hipporag2`, `hybrid_rerank`, `hydragraph`, `hydragraph_abstention_off`, `hydragraph_traversal_off` and `oracle`), and of output tokens and cost per question (in the last displayed digit at most). All come from the answer to question 228.
- **The 39 latency values** differ because retrieval is timed again on replay (for example `hybrid_rerank` p50 4,649 ms committed, 4,393 ms replayed, because reranking is timed again). Reader latency is read back from the log and is unchanged.

## Known gap: one duplicated question

MedEvidence lists the same question twice, as ids 228 and 229 ("Is the rate of breastfeeding higher, lower, or the same when comparing oxytocin to no intervention?", gold *insufficient data*, the same single relevant study). Every arm builds a byte-identical reader request for the two, so they share one cache key. In the live runs the two requests were sent concurrently; both calls were made, both answers were recorded in the results, and the cache kept the one written last. A replay returns that one answer for both questions. That is the only source of non-timing differences above.

We kept the committed results as they were scored rather than overwrite them with the replay. The preregistered tests compare run 1, where the replay changes no label. The cache race (two identical requests in flight are both sent, and the later response overwrites the earlier one) is a harness bug; coalescing in-flight identical requests would fix it without changing any result here.

## Latency

Replays report the reader latency recorded when each call was first made, but retrieval runs again and is timed again, so per-question latency (retrieval plus reader) and its percentiles in `summary.json` differ from the committed ones by design. Accuracy, citations, abstention metrics, token counts and cost do not depend on timing.

## Cache race, fixed after scoring

The 26 mismatches above come from one cause: MedEvidence lists question 228 twice, both copies hash to one cache key, and during the live runs the two identical requests were in flight together, so the second response overwrote the first. `CachedLLM` now serialises identical requests per key (a second caller waits and reads the stored answer), with a regression test (`test_identical_concurrent_requests_make_one_call_and_agree`). The committed results are left exactly as scored; the fix only prevents the overwrite in future runs.
