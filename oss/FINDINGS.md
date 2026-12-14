# SelfGraph / HydraDB findings from building the graph arm

Author: Adwait Keshari. HydraDB image `ghcr.io/hydra-db/hydradb:0.5.0`, SelfGraph `main@74cf99e`
(reports `0.3.1.dev0`), Python 3.12, macOS 27, Docker Desktop, container capped at 2 CPUs / 2.5 GB. #2 is filed as
hydra-db/selfgraph#1597 and #3 as #1598; #1 is already covered upstream by #1508 / PR #1551 and #1476. See `FILED.md`.

#2 and #3 are the issues drafted in `oss/issue-A.md` and `oss/issue-B.md` (with patches and fixtures). This file adds
the measurement on the real benchmark graph (#2: 484.9 s for one call). #1, #4, #5 and #6 are new.

## 1. Evidence upserts hit HydraDB's 30 s query limit as the store grows (bug, blocks bulk load)

**What happened.** Loading 329 studies with `insert.text(text, source_id=..., event_time=..., facts=...)`, each
relation carrying `evidence=[{"quote": ...}]`, slowed from 2.3 to 1.2 studies/s and then failed at study ~250
(~3,500 findings, ~14,000 evidence rows) with:

```
selfgraph.errors.StoreError: HydraDB query failed: {neo4j_code: Neo.ClientError.Transaction.Terminated}
{message: cypher_metadata_hydration exceeded query timeout after 29999 ms; limit is 29999 ms}
```

**Where.** `HydraDBStore._upsert_nodes` (`stores/hydradb.py:741-752` at `74cf99e`). For any row whose properties
contain a `None`, it runs a cleared-column probe before the write:

```cypher
MATCH (n:Evidence) WHERE n.id IN $iids AND (n.`chunk_id` IS NOT NULL OR n.`confidence` IS NOT NULL OR ...)
RETURN n.sid AS sid
```

`encode_evidence_props` dumps every `Evidence` field, so evidence given as only a quote always has `None` for
`chunk_id`, `start_offset`, `end_offset` and `confidence`, and every evidence write pays the probe. Its cost grows
with the size of the `Evidence` label (the timeout is in metadata hydration, not in the id lookup), so bulk
loads degrade until they fail.

**Minimal repro.** One namespace, `insert.facts` in a loop, each batch with 200 relations whose evidence is
`{"quote": "..."}` and a `source_id`. Time each batch; it grows with the number of stored `Evidence` nodes, and
on our data reached the 30 s limit at ~14k evidence rows.

**Workaround (ours, `bench/src/bench/graph/build.py:evidence_for`).** Give every evidence field a value (our chunk
id, character offsets located in the source text, confidence 1.0 for a quote verified verbatim). No `None`
means no probe: the full 329-study load then ran at 6.8 → 4.7 studies/s and finished in 89 s (4,606 findings,
16,441 synonym edges).

**Suggested fix.** Skip the probe for rows whose id is new in this write (evidence ids are content-addressed and
`_plan_evidence` already knows which are unstored), or drop `None` fields from new evidence props instead of
clearing them. On the HydraDB side, `WHERE n.id IN $iids` should not hydrate the whole label.

## 2. `check_answerable` on HydraDB grows superlinearly with namespace size (audit candidate A, measured)

`oss/probes/check_answerable_scan.py` fills a fresh namespace with N `Person -[WORKS_AT]-> Acme` facts and times
`check_answerable("Where does Person 7 work?")` (median of 5, output in `oss/probes/check_answerable_scan.out.txt`):

| N | SQLite | HydraDB |
|---:|---:|---:|
| 200 | 6.6 ms | 99.6 ms |
| 1,000 | 46.6 ms | 1,016.8 ms |
| 4,000 | 271.6 ms | **37,749.0 ms** |

4x the entities costs 37x the time on HydraDB. On our loaded graph (namespace `medevidence-v1`: 329 studies, 4,606 findings,
16,441 synonym edges) one call, `check_answerable("Is hair growth ... minoxidil to placebo?", terms=[...])`, took
**484.9 s** (verdict `partial`). The SQLite store was not timed on this graph. The cause is the full
`scan_entities` / `scan_relations` read on stores without `answer_candidates` (`retrieval.py:2903-2925`), paged
500 rows at a time. Our retriever no longer calls it: the abstention note is built from the entity matching
its own graph walk already did (`HydraGraphRetriever._abstain`).

## 3. `retrieve(as_of=...)` is slower than `retrieve()` on every store (audit candidate B, measured)

Same probe: `retrieve("Person 7 Acme")` vs the same call with `as_of="2030-01-01"` (same answer):

| N | SQLite now / as_of | HydraDB now / as_of |
|---:|---:|---:|
| 200 | 10.6 / 15.3 ms | 102.1 / 217.4 ms |
| 1,000 | 36.6 / 76.7 ms | 504.0 / 789.4 ms |
| 4,000 | 221.7 / 317.3 ms | 3,349.6 / 5,866.9 ms |

Consistent with `retrieval.py:706` (`entries = None if as_of is not None else await _seed_index(...)`): time
travel reads skip the cached seed index. Our retriever avoids `retrieve` and walks with `neighbors(as_of=...)`.

## 4. HydraDB: a Docker named volume leaves the node read-only (docs gap)

The README's Docker recipe bind-mounts a host directory. With a Compose named volume, Docker creates it owned by
root, the node runs as uid 10001, `/readyz` never turns 200 and the log repeats `object store failed the
create-only probe: serving reads only, not ready, retrying ... Permission denied (os error 13)`. Workaround: a
one-shot `busybox chown -R 10001:10001 /data` service (`infra/docker-compose.yml`). Suggested fix: document it,
or ship the image with `/data` declared as a volume owned by 10001.

## 5. HydraDB: anonymous usage reporting is on by default (docs)

The node logs `anonymous usage reporting is on; set GRAPH_USAGE_REPORT_ENABLED=false to turn it off` and posts
to `telemetry.hydradb.com` hourly. The README's Docker recipe does not mention it. We turn it off.

## 6. SelfGraph entity ids collapse names that differ only in a sign (low severity)

`selfgraph.ids.entity_id("Treatment", "-5°C") == entity_id("Treatment", "5°C")` is `True` at `74cf99e`: the slug
drops `-`, so two different doses (or temperatures) become one node and their relations merge silently. We have
not checked whether this is already reported upstream. Suggested fix: keep a sign, or hash the exact name into
the id when slugging changes it.

## Not upstream: harness note

`bench.llm_cache.CachedLLM` shared one sqlite connection across threads without a lock; under 8+ extraction
threads it raised `sqlite3.InterfaceError: bad parameter or other API misuse` (a handful of calls, retried
single-threaded from the cache). Main has since fixed this (commit `32190f2`, serialised sqlite access).
