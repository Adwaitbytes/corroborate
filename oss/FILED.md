# SelfGraph issues filed

Author: Adwait Keshari (GitHub `Adwaitbytes`). Filed 14 Dec 2026, about 18:15 UTC, against `hydra-db/selfgraph`
main `c727aca`.

| Draft | Issue | Status at filing | Fix branch (local) | PR body |
|---|---|---|---|---|
| A: `check_answerable` reads the whole namespace on HydraDB | https://github.com/hydra-db/selfgraph/issues/1597 | `/approved` (adityamishra-hydradb, option 1) | `perf/answerable-index` 9001366 | https://github.com/hydra-db/selfgraph/pull/1623 |
| B: `as_of` / `known_at` reads skip the seed index | https://github.com/hydra-db/selfgraph/issues/1598 | `/approved` (adityamishra-hydradb, plan as proposed) | `perf/seed-index-as-of` 5628c3a | https://github.com/hydra-db/selfgraph/pull/1624 |

Both issues were `/approved` by adityamishra-hydradb after reproducing on c727aca6 (A: go with option 1, #1477 stays
separate; B: the proposed plan, both SDKs). Upstream main had not moved, so the branches stayed on c727aca6. Checks
rerun before pushing (precheck, the HydraDB repro and suites on a capped HydraDB 0.5.0 node, Kuzu suites, TS vitest
on Kuzu and HydraDB, `tsc`, ruff), all passing. Fork: https://github.com/Adwaitbytes/selfgraph. PRs opened from it:
#1623 (closes #1597) and #1624 (closes #1598), bodies from `oss/pr-A.md` / `oss/pr-B.md` with the approval box ticked.

## Dedupe (done before filing)

Read: #1477, #1514, #1515, #1516, #1458, #1437, #1388, #1281, #1056, #831, #1508, #1476, #1544, #1551, #1406, #1407,
#1518, #1575, #1591, #1595, and every open PR touching `retrieval.py` / `retrieval.ts` (#1591, #1576, #1574, #1538,
#1533, #1524, #1425). Searched: `check_answerable scan`, `check_answerable`, `answer_candidates`, `answer keys`,
`seed index`, `seed_candidates`, `as_of performance`, `as_of seed`, `as_of index`, `search as_of`, `retrieve as_of`,
`known_at`, `entities_as_of`, `_scan_seeds`, `scan_entities`, `scan_relations`, `write token`, `whole namespace`,
`every entity`, `query timeout`, `cypher_metadata_hydration`, `cleared column`, `bulk load`.

- **A: unique, partly overlapping with #1477.** #1477 (approved) is a different read in the same call:
  `preferences_as_of` -> `match_edges(from_label="Profile")` walks the namespace on HydraDB and returns no rows. It
  does not touch the `scan_entities` / `scan_relations` read. The issue references it and notes that the 2.5 s left
  after our fix at 10k fits that read. #1281 / #1388 are SQLite only; #1514 / #1515 / #1516 bound depth, terms and
  `_near`; #1458 is property values with `as_of`. None reads less on HydraDB.
- **B: unique.** #1056's approved scope left time-travel reads on the scan path on purpose ("as_of reads and very
  large namespaces keep the scan path"), and nothing since covers it. #1591 / #1575 are scheduled versions on default
  reads, #1458 / #1576 are `check_answerable` property values, #1437 is names. B references them.
- **FINDINGS #1 (evidence cleared-column probe hits the 30 s limit): not filed, already covered.** #1508 (approved,
  insert.text slows as the graph grows on HydraDB) and its open PR #1551 rewrite exactly this probe in
  `_upsert_nodes` from a label scan to an id seek ("probe cleared columns by id on HydraDB"). The edge-side twin is
  #1476, whose scope already says a row whose id is new needs no probe (added from #1544). No comment posted: it
  would only restate what #1551 measured.

Before filing, both repros were rerun on `c727aca` against HydraDB 0.5.0 (Docker, port 27688, 2 CPUs, 2.5 GB):
A still fails with `assert 892 < 160`, B with `assert 5 == 1`. Rows per call at N = 1,000 are unchanged from
`74cf99e` (2,002 for `check_answerable` and for each time-travel `search`).

## Verified on the rebased branches (c727aca)

- A: issue repro passes on HydraDB; `test_answerable_index` + `test_seed_index` on HydraDB 7 passed; Kuzu 11 passed;
  SQLite 5 passed, 1 skipped; TS `answerableIndex` / `sqliteAnswerable` / `streamScan` / `seedIndex` on Kuzu 11
  passed, `answerableIndex` on HydraDB 2 passed; precheck passes; ruff, format and `tsc --noEmit` clean; pyright
  count unchanged from main. 775 changed lines (under the 1,000 limit).
- B: issue repro passes on HydraDB and Kuzu; `test_seed_index` on HydraDB and SQLite 5 passed each; retrieval,
  search and as_of suites on Kuzu 178 passed, 4 skipped; TS `seedIndex` / `search` on Kuzu 26 passed, `seedIndex` on
  HydraDB 5 passed; precheck passes; ruff, format and `tsc --noEmit` clean; pyright count unchanged. 354 changed
  lines.

`oss/fix-A.patch` and `oss/fix-B.patch` are the rebased commits (A needed one import line merged in
`typescript/src/retrieval.ts`).

## How the PRs were opened (kept for re-runs)

Check first: `gh issue view 1597 -R hydra-db/selfgraph --comments` (and 1598). For A, open the PR only if the
maintainer picks option 1 (in-process index); option 2 needs a different change. Follow the approval's scope text if
it narrows anything.

```shell
# once: fork and a clean clone
gh repo fork hydra-db/selfgraph --clone=false
git clone https://github.com/hydra-db/selfgraph.git selfgraph-oss && cd selfgraph-oss
git remote add fork https://github.com/Adwaitbytes/selfgraph.git
git config user.name "Adwait Keshari" && git config user.email adwaitkeshari289@gmail.com
pip install -e ".[dev,kuzu]" neo4j && (cd typescript && npm ci)

# A (#1597)
git fetch origin && git checkout -b perf/answerable-index origin/main
git am -3 /Users/adwaitkeshari/Desktop/hydra-db/oss/fix-A.patch
python scripts/precheck.py --base origin/main
cp /Users/adwaitkeshari/Desktop/hydra-db/oss/fixtures/test_hydradb_answerable.py tests/
SELFGRAPH_TEST_STORE=hydradb SG_HYDRADB_URI=bolt://127.0.0.1:27688 SG_HYDRADB_TOKEN=... \
  python -m pytest -q tests/test_hydradb_answerable.py tests/test_answerable_index.py tests/test_seed_index.py
rm tests/test_hydradb_answerable.py
SELFGRAPH_TEST_STORE=kuzu python -m pytest -q tests/test_answerable_index.py tests/test_sqlite_answerable.py tests/test_stream_scan.py
(cd typescript && SELFGRAPH_TEST_STORES=kuzu npx vitest run test/answerableIndex.test.ts test/sqliteAnswerable.test.ts test/streamScan.test.ts)
git push -u fork perf/answerable-index
sed -e '2d' -e 's/- \[ \] Implements an issue a maintainer has `\/approved`./- [x] Implements an issue a maintainer has `\/approved`./' \
  /Users/adwaitkeshari/Desktop/hydra-db/oss/pr-A.md > /tmp/pr-A-body.md
gh pr create -R hydra-db/selfgraph --base main --head Adwaitbytes:perf/answerable-index \
  --title "Answer check_answerable from an in-memory index between writes" --body-file /tmp/pr-A-body.md

# B (#1598)
git checkout -b perf/seed-index-as-of origin/main
git am -3 /Users/adwaitkeshari/Desktop/hydra-db/oss/fix-B.patch
python scripts/precheck.py --base origin/main
SELFGRAPH_TEST_STORE=hydradb SG_HYDRADB_URI=bolt://127.0.0.1:27688 SG_HYDRADB_TOKEN=... python -m pytest -q tests/test_seed_index.py
SELFGRAPH_TEST_STORE=kuzu python -m pytest -q tests/test_seed_index.py tests/test_search.py tests/test_as_of.py tests/test_retrieve.py
(cd typescript && SELFGRAPH_TEST_STORES=kuzu npx vitest run test/seedIndex.test.ts test/search.test.ts)
git push -u fork perf/seed-index-as-of
sed -e 's/- \[ \] Implements an issue a maintainer has `\/approved`./- [x] Implements an issue a maintainer has `\/approved`./' \
  /Users/adwaitkeshari/Desktop/hydra-db/oss/pr-B.md > /tmp/pr-B-body.md
gh pr create -R hydra-db/selfgraph --base main --head Adwaitbytes:perf/seed-index-as-of \
  --title "Serve as_of and known_at seeding from the seed index" --body-file /tmp/pr-B-body.md
```

If `git am` conflicts after main moves, resolve, rerun the checks above, and update the "Rerun after rebasing" line
in the PR body with the new commit.

HydraDB node for the checks (token in `$D/auth-token`, remove the container afterwards):

```shell
D=$(mktemp -d) && mkdir -p $D/store $D/cache && python3 -c 'import secrets;print(secrets.token_hex(32))' > $D/auth-token
docker run -d --rm --name sg-oss-hydradb-27688 --cpus 2 --memory 2560m --user "$(id -u):$(id -g)" \
  -p 127.0.0.1:27688:7687 --mount type=bind,src=$D,dst=/data \
  -e CLOUD_PROVIDER=local -e GRAPH_ALLOW_PLAINTEXT=true -e LOCAL_PATH=/data/store -e GRAPH_DATA_CACHE_DIR=/data/cache \
  -e GRAPH_AUTH_TOKEN_FILE=/data/auth-token -e GRAPH_USAGE_REPORT_ENABLED=false -e RUST_MIN_STACK=33554432 \
  ghcr.io/hydra-db/hydradb:0.5.0
docker rm -f sg-oss-hydradb-27688
```
