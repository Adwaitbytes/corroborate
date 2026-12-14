# Perf: on HydraDB, every check_answerable reads every entity and relation in the namespace, about 75 s per question at 10k relations

Template: Bug report. Labels the template adds: `bug`. Suggested for triage: `perf`, `area: retrieval`, `store: hydradb`.

### What happens

On HydraDB (the default local store), `check_answerable` reads the whole namespace on every call. In `check_answerable` (`src/selfgraph/retrieval.py`, lines 3364 to 3384 on c727aca):

- `seeded` is only for a store with `seed_candidates` (the Postgres store).
- `indexed` is only for a store with `answer_candidates`, which only the SQLite store has (#1388, scoped to SQLite in #1281).
- Every other store, HydraDB included, runs `scan_entities(...)` and `scan_relations(...)` in full, on every call, even when nothing was written between two questions.

HydraDB has no `iter_edges`, so `scan_relations` pages `list_relations` with `skip`/`limit`.

Measured on HydraDB 0.5.0 (Docker, single node, capped at 2 CPUs) with N `Person` entities, N `KNOWS` relations and one `WORKS_AT`, on 74cf99e. Rows are what `match_nodes` and `match_edges` returned during the call:

| N | question | latency per call | rows read per call |
|---|---|---|---|
| 1,000 | Where does Zorblax work? | 1.07 s | 2,002 |
| 1,000 | Does Person 9 work at Acme? | 1.07 s | 2,002 |
| 10,000 | Where does Zorblax work? | 75.8 s | 20,002 |
| 10,000 | Does Person 9 work at Acme? | 75.4 s | 20,002 |

The cost is the same on the first question and on every repeat with no write in between. The rows read are the same on c727aca (main now): 2,002 per call at N = 1,000.

On a real graph it is worse. On our loaded HydraDB namespace (329 studies, 4,606 findings, 16,441 synonym relations), one `check_answerable` call with explicit `terms` took 485 s (verdict `partial`).

In one earlier run on the same node, with other namespaces loaded, a relation page went past HydraDB's 30 s query deadline and the call failed:

```
selfgraph.errors.StoreError: HydraDB query failed: {neo4j_code: Neo.ClientError.Transaction.Terminated} {message: cypher_metadata_hydration exceeded query timeout after 30051 ms; limit is 29999 ms}
```

(raised from `check_answerable` -> `scan_relations` -> `_ops._paged` -> `list_relations` -> `HydraDBStore.match_edges`)

I expected the same behaviour #1388 gave SQLite: read only the entities a question can name and the relations near them, with the same report.

### How to reproduce

The SQLite test from #1388, pointed at HydraDB, with one warm-up question first so it measures questions asked after nothing was written. It fails on main:

```python
import pytest
from helpers import HYDRADB, fresh_graph, run

pytestmark = pytest.mark.skipif(not HYDRADB, reason="the answer-key read is HydraDB's")


def test_hydradb_check_answerable_rereads_nothing_between_writes():
    g = fresh_graph("ans", resolver="exact")
    people = [{"name": f"Person {i}", "type": "Person"} for i in range(400)]
    knows = [
        {"from_entity": f"person:person-{i}", "type": "KNOWS", "to_entity": "company:acme"} for i in range(0, 400, 9)
    ]
    run(g.insert.facts({"entities": [*people, {"name": "Acme", "type": "Company"}], "relations": knows}))
    run(g.check_answerable("Who is Acme?"))
    store = g.store
    match_nodes, match_edges = store.match_nodes, store.match_edges
    rows: list[int] = []

    async def nodes(*args, **kwargs):
        out = await match_nodes(*args, **kwargs)
        rows.append(len(out))
        return out

    async def edges(*args, **kwargs):
        out = await match_edges(*args, **kwargs)
        rows.append(len(out))
        return out

    store.match_nodes, store.match_edges = nodes, edges
    missing = run(g.check_answerable("Where does Zorblax work?"))
    named = run(g.check_answerable("Does Person 9 know Acme?"))
    store.match_nodes, store.match_edges = match_nodes, match_edges
    assert sum(rows) < 160
    assert missing.verdict == "not_answerable"
    assert named.verdict == "answerable"
    run(g.close())
```

```shell
SELFGRAPH_TEST_STORE=hydradb SG_HYDRADB_URI=bolt://127.0.0.1:27687 SG_HYDRADB_TOKEN=... \
  python -m pytest -q tests/test_hydradb_answerable.py
```

Output on main (c727aca, and the same on 74cf99e), HydraDB 0.5.0:

```
$ git rev-parse --short HEAD -> c727aca; store: hydradb 0.5.0
E       assert 892 < 160
E        +  where 892 = sum([401, 0, 45, 0, 401, 0, ...])
FAILED tests/test_hydradb_answerable.py::test_hydradb_check_answerable_rereads_nothing_between_writes
1 failed in 0.63s
```

892 rows is the count #1388 measured on SQLite before its fix: 401 entities and 45 relations, read again for each question.

A store-agnostic version that counts whole-namespace scans (entity pages through `_ops.scan_nodes`, relations through `scan_relations`) also fails on main, on HydraDB and Kuzu: three questions in a row scan entities and relations three times each, where one would do until the next write.

The TypeScript `checkAnswerable` has the same three branches (`typescript/src/retrieval.ts`, around line 4045 on c727aca), and the mirrored vitest case fails on main:

```
$ main 74cf99e, vitest, store: hydradb 0.5.0
     × reads the namespace once per write 1923ms
AssertionError: expected [ 'matchNodes', 'matchEdges', …(4) ] to have a length of 2 but got 6
```

### Which SDK

Both

### Version or commit

Measured on 74cf99e, fixture rerun on c727aca (main, 14 Dec). HydraDB `ghcr.io/hydra-db/hydradb:0.5.0`.

### Anything else

Two ways to fix it that I can see. I would like to know which one you prefer before opening a PR.

1. In-process index, two-way door (I have this working in both SDKs). Reuse the seed index that `search` and `retrieve` already keep per namespace until the write token changes (#1056). From its entities, build an in-memory map of `answer_keys` to entities, and with one read of the current relations, the vocabulary `answer_vocabulary` returns. Then run the existing `_answer_reads` against it, so the report is the same as the full read (#1388's equivalence argument holds unchanged). A later `check_answerable` reads only the write token and the relations within `depth - 1` hops of the named entities. It helps every store without an answer-key table (HydraDB, Kuzu, LadybugDB, Neo4j, Memgraph, FalkorDB), changes nothing stored, and needs no backfill. Limit: the first check after each write still reads the whole namespace, so a namespace that is written between every question gains nothing.
2. Stored answer keys on HydraDB, one-way door. Write `answer_keys` rows next to the existing `_SgEntityKey` rows in `_upsert_nodes` and implement `answer_candidates` / `answer_vocabulary` on `HydraDBStore` (and the TS store). This also makes the first call cheap, but it changes the stored shape, adds rows to every entity write (relevant to #1406), needs a backfill for entities written by earlier releases, and `answer_vocabulary` would still need the property keys of every entity and relation, which HydraDB keeps only inside `doc`.

Related:

- #1477 is a separate HydraDB read in the same call: `match_edges(ns, from_label="Profile")` from `preferences_as_of` walks the namespace even though it returns no rows. It is not in the row counts above, and fixing it does not remove the full entity and relation read this issue is about. With option 1 above applied, a repeat call at N = 10,000 reads 12 rows but still takes about 2.5 s, which fits that read.
- #1281 and #1388 fixed this for SQLite only. #1514, #1515 and #1516 bound `depth`, `terms` and `_near`; they do not change what is read. #1458 is about property values with `as_of`, which keeps the full read under either option.

Searched: `check_answerable scan`, `check_answerable hydradb`, `answer_candidates`, `answer keys`, `seed_candidates`, `scan_entities`, `scan_relations`, `whole namespace`, `every entity`.

I can open the PR once this is approved.
