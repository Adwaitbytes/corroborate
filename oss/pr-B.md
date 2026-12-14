<!-- PRs need a linked issue a maintainer has /approved, or they are closed. See CONTRIBUTING.md. -->

## Summary

`search` and `retrieve` with `as_of` or `known_at` now seed from the in-memory seed index instead of reading every entity twice per call.
The index keeps each entity's property history, so the past view is built in memory with the same scores and hits. Both SDKs.

<details>
<summary>Implementation details</summary>

**Door:** `two-way`

**Cleanup:** `none`

**What to delete:**

### Decisions

- Each seed index entry gains the entity's decoded `history_json` (Python `_SeedDoc`, TypeScript `SeedDoc`). It comes from the same `scan_nodes` rows the index is already built from, so building it costs no extra read.
- `_ops.entities_as_of` is split into a pure `entity_at(entity, history, as_of)` (`ops.entityAt`) and the read around it. The read path and the index path apply the same rule.
- `_index_at` (`indexAt`) does what `_entity_pages` does per page, over the index: `keep`, then `_visible_at` with the valid preferences, then the properties as they stood at `as_of`, rebuilding the seeding document only for an entity whose properties differed then. `_index_scores` and `_live(..., as_of, k)` then rank them as the streamed path does.
- With `known_at`, sources are recounted only for entities that can score (a query stem, an exact name, or a grep hit). The corpus statistics use only token counts, so this gives the same scores as recounting every visible entity.
- TypeScript keeps its own existing rule that a read with `asOf` but no `valid` preferences skips visibility, as its `entityPages` does.
- No conformance case: `scripts/precheck.py` warns because `ops` and `retrieval` changed in both SDKs, but no result, error or ordering changes, only how the entities are read. The new test compares every result with the unindexed path.

### Validation

`scripts/precheck.py --base origin/main` passes (the only warnings are scope and the conformance pair above).

Rerun after rebasing on c727aca (main, 14 Dec): the issue's repro fails on main (`assert 5 == 1` on HydraDB) and passes here on HydraDB and Kuzu, as does the new test. `test_seed_index` on HydraDB and SQLite (5 passed each); `test_as_of`, `test_retrieve`, `test_retrieve_entity_ids`, `test_retrieve_live`, `test_search`, `test_seed_index`, `test_event_time_range`, `test_relative_times` on Kuzu (178 passed, 4 skipped). TypeScript `seedIndex` and `search` on Kuzu (26 passed) and `seedIndex` on HydraDB (5 passed). `ruff check`, `ruff format --check` and `tsc --noEmit` are clean; pyright on the changed files reports the same count as main. The runs below are from before the rebase.

New test, mirrored in both SDKs: `test_seed_index_serves_as_of_and_known_at_reads` (`tests/test_seed_index.py`) and "serves as_of and known_at reads from the index" (`typescript/test/seedIndex.test.ts`). It writes an entity, edits its properties, adds a second source, then runs `search` with `as_of`, `search` with `as_of` and a type filter, `search` with `known_at`, and `retrieve` with both, at a time between the writes, before anything existed, and in the future. It asserts one full entity scan for all of them, and that every result equals the streamed path with the index switched off. Main reads 13 on Kuzu (5 on HydraDB and Kuzu for the shorter repro in the issue).

Mutation checks: making `entity_at` a no op, dropping the visibility filter, or dropping the `known_at` source recount each makes the new test fail. The existing tests are unchanged.

Timings on HydraDB 0.5.0 (Docker, single node, 2 CPUs), N `Person` entities and N `KNOWS` relations; each cell is a repeat call with no write in between (one repeat on main, two on this branch, median shown); rows are what `match_nodes` and `match_edges` returned:

| N | call | main | this PR |
|---|---|---|---|
| 1,000 | `search(q, as_of=...)` | 377 ms, 2,002 rows | 451 ms, 7 rows |
| 1,000 | `search(q, known_at=...)` | 398 ms, 2,002 rows | 464 ms, 7 rows |
| 1,000 | `retrieve(q, as_of=...)` | 408 ms, 2,072 rows | 550 ms, 77 rows |
| 10,000 | `search(q, as_of=...)` | 7.33 s, 40,004 rows | 3.49 s, 14 rows |
| 10,000 | `search(q, known_at=...)` | 8.03 s, 40,004 rows | 3.72 s, 14 rows |
| 10,000 | `retrieve(q, as_of=...)` | 7.55 s, 40,074 rows | 3.49 s, 84 rows |

At 1,000 entities the time is noise around one fixed cost: almost all of what is left is `preferences_as_of`, which reads every edge leaving a `Profile` node (about 0.4 s at 1,000 relations and about 3.4 s at 10,000, timed with a wrapper on that one call). The machine was under memory pressure during these runs, so treat the times as rough; the row counts are exact.

Ran: `tests/test_seed_index.py` and `tests/test_retrieve_live.py` on HydraDB and SQLite; the whole Python suite on Kuzu (`-n 2`): 2,821 passed, 79 skipped, with `test_import_cost` deselected (an import time budget that failed only because the machine was under heavy load). TypeScript `seedIndex` on HydraDB and Kuzu, and the whole TypeScript suite on Kuzu: 2,254 passed; the 4 failures are unrelated and reproduce on main or pass alone (`install` and `e2e` fail on main here, `code` and `codeResolve` timed out under load and pass when run alone, `pgHydradbStore` needs a Postgres host). `ruff check`, `ruff format --check`, `tsc --noEmit` and `biome ci` are clean; pyright reports 285 errors before and after.

Not run: the TypeScript suite on HydraDB.

### Limits

- The index is still rebuilt after every write to the namespace, as for plain reads.
- `_visible_at` still reads relations for the entities created after `as_of`, as before.
- Most of the remaining time of an `as_of` read on HydraDB is `preferences_as_of`, which reads every edge leaving a `Profile` node (`to_label=None`) on each call, even in a namespace with no preferences. That is #1477, untouched here.
- A namespace over `_SEED_INDEX_MAX` (200,000 entities) or without a write token streams every page, as before.

### Linked issue

Closes #1598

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
