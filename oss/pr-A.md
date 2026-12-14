<!-- PRs need a linked issue a maintainer has /approved, or they are closed. See CONTRIBUTING.md. -->
<!-- This implements option 1 from the issue. Open it only if the maintainer approves that option. -->

## Summary

On HydraDB and every store without an answer-key table, `check_answerable` reads the namespace once per write, then keeps its answer keys and vocabulary in memory.
Later checks read only the relations near the entities a question names, for the same report. Both SDKs.

<details>
<summary>Implementation details</summary>

**Door:** `two-way`

**Cleanup:** `none`

**What to delete:**

### Decisions

- `_answer_reads` (`answerReads`) from #1388 is unchanged in what it reads, but takes its two reads (candidates by `answer_keys`, and the vocabulary) as an argument instead of calling the store. `_answer_index` (`answerIndex`) gives the store's own reads when it has `answer_candidates` (SQLite, unchanged), and otherwise an in-process index.
- The in-process index is built from the seed index's entities (#1056), so it adds no entity read, plus one `scan_relations` for the current relation types and property keys. It is kept per namespace on the graph under the same write token as the seed index, and cleared where the seed index is cleared (`run_cypher`, a failed write). A namespace with no write token or over 200,000 entities keeps the full read.
- Candidates are an in-memory map of each `answer_keys` key to the entities holding it, so "any" and "every" give exactly the entities `answer_candidates` gives on SQLite, and the report equals the full read for the same reasons #1388 lays out.
- `as_of`, `known_at`, and default reads with scheduled versions keep the full read, as on SQLite.
- `test_whole_namespace_scans_read_kuzu_once` (and its TypeScript twin in `streamScan.test.ts`) compared a streamed and a paged `check_answerable` on the same graph with no write between them; the second one now hits the in-memory index. Both now clear the graph's seed and answer indexes before each round, so they still compare two cold full reads.
- No conformance case: `scripts/precheck.py` warns because `retrieval` changed in both SDKs, but no answer, error or ordering changes, only how often the namespace is read. The equivalence test pins that on every store.
- The random graph and question generators from `test_sqlite_answerable` move to `tests/answerable_graphs.py` and `typescript/test/answerableGraphs.ts` so the new store-agnostic test reuses them; the SQLite tests are otherwise unchanged.

### Validation

`scripts/precheck.py --base origin/main` passes (the only warnings are scope and the conformance pair above).

Rerun after rebasing on c727aca (main, 14 Dec): the issue's HydraDB repro (`assert sum(rows) < 160`, 892 on main) passes, and so do `test_answerable_index`, `test_seed_index` on HydraDB (7 passed), `test_answerable_index`, `test_sqlite_answerable`, `test_stream_scan`, `test_seed_index` on Kuzu (11 passed) and the first two on SQLite (5 passed, 1 skipped). TypeScript `answerableIndex`, `sqliteAnswerable`, `streamScan`, `seedIndex` on Kuzu (11 passed) and `answerableIndex` on HydraDB (2 passed). `ruff check`, `ruff format --check` and `tsc --noEmit` are clean; pyright on the changed files reports the same count as main. The runs below are from before the rebase.

New tests, mirrored in both SDKs (`tests/test_answerable_index.py`, `typescript/test/answerableIndex.test.ts`):
- "matches the full scan": 4 seeded random graphs from the #1388 generator (names, aliases, placeholders, properties, a 55-relation hub, deleted relations, passages, with and without a synonym schema), 40 random questions each, compared field by field with the index switched off. Runs on every store.
- "reads the namespace once per write": 400 entities and 45 relations, three questions, then a write and a fourth. Asserts one entity scan and one relation scan before the write and one more of each after it, with the expected verdicts. Main scans on every call: 6 scans for 3 questions in each SDK. Skipped on SQLite, which has its own table.

Timings on HydraDB 0.5.0 (Docker, single node, 2 CPUs), N `Person` entities, N `KNOWS` relations and one `WORKS_AT`; "first" is the first call after loading, "later" a repeat with no write in between (one repeat on main, two on this branch, median shown); rows are what `match_nodes` and `match_edges` returned:

| N | call | main | this PR |
|---|---|---|---|
| 1,000 | first check after loading | 1.07 s, 2,002 rows | 1.47 s, 2,009 rows |
| 1,000 | later checks, no write between | 1.07 s, 2,002 rows | 0.33 s, 7 to 17 rows |
| 10,000 | first check after loading | 75.8 s, 20,002 rows | 57.9 s, 20,014 rows |
| 10,000 | later checks, no write between | 75.4 s, 20,002 rows | 2.47 s, 12 to 24 rows |

Most of the 2.47 s left at 10,000 is the preferences read every check does (`preferences_as_of`), which reads every edge leaving a `Profile` node on HydraDB even with no preferences stored. That read is #1477 and is unchanged here. The machine was under memory pressure during these runs, so treat the times as rough; the row counts are exact.

Ran on HydraDB: `test_answerable_index`, `test_agent_benchmark`, `test_as_of`, `test_mcp_read_only`, `test_mcp`, `test_placeholders`, `test_public_types`, `test_retrieve`, `test_stream_scan`, `test_tiers`, `test_trust`, `test_unicode_pin`, `test_seed_index`: 356 passed, 1 failed, `test_mcp.py::test_results_are_compact_json_without_null_or_empty_fields`, which is one of the 10 HydraDB failures listed in #1403 and fails on main too. The whole Python suite on Kuzu (`-n 2`): 2,821 passed, 79 skipped, with `test_import_cost` deselected (an import time budget that fails under the machine's load on main too). On SQLite: `test_answerable_index`, `test_sqlite_answerable`. The whole TypeScript suite on Kuzu: 2,255 passed; the 4 failures are unrelated and reproduce on main or alone pass (`install` and `e2e` fail on main here, `code` and `codeResolve` timed out under load and pass when run alone, `pgHydradbStore` needs a Postgres host). `ruff check`, `ruff format --check`, `tsc --noEmit` and `biome ci` are clean; pyright reports 285 errors before and after.

Not run: the full TypeScript suite on HydraDB.

### Limits

- The first `check_answerable` after each write to the namespace still reads every entity and relation, so a namespace written between every question gains nothing. Stored answer keys on HydraDB (option 2 in the issue) would fix that, at the cost of a stored-shape change and a backfill.
- On HydraDB that first read still pages relations with `skip`/`limit`, so on a large enough namespace it can still reach the 30 s query deadline; this PR makes it happen once per write instead of once per question.
- The index holds each entity's answer keys in memory next to the seed index, bounded by the same 200,000 entity limit.

### Linked issue

Closes #1597

### AI Assistance

Claude (Anthropic) helped investigate, write and test this change. I reviewed and ran every change.

| Model | Effort |
|-------|--------|
| Claude Opus 5.5 | High |

### Checklist

- [ ] Implements an issue a maintainer has `/approved`.
- [x] Small and scoped to that issue.
- [x] New errors have a code and hint, the same on API, CLI, and MCP in both SDKs (see `AGENTS.md`).
- [x] Breaking changes described below, or none.

### Breaking changes

None.

</details>
