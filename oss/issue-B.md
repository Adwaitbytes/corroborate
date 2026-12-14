# Perf: search and retrieve with as_of or known_at skip the seed index and read every entity two to four times on every call

Template: Bug report. Labels the template adds: `bug`. Suggested for triage: `perf`, `area: retrieval`, `store: hydradb`.

### What happens

`search` and `retrieve` keep every entity's seeding document in memory per namespace (the seed index from #1056) and reuse it until a write changes the namespace's write token. A read with `as_of` or `known_at` does not use it. `_scan_seeds` in `src/selfgraph/retrieval.py` (line 731 on c727aca) skips it:

```python
entries = None if as_of is not None else await _seed_index(graph, ns)
```

so every time-travel read streams every entity page again through `_entity_pages`, and then `entities_as_of` reads every visible entity again by id to get its `history_json`. That is two reads of the whole namespace per call, on every call, even when nothing was written in between. Past the in-memory candidate budget (`_SEED_DOC_UNITS`), `_scan_seeds` streams the pages a second time, so at 10,000 entities it is four reads (40,004 rows below). The TypeScript port has the same shape (`scanSeeds` in `typescript/src/retrieval.ts`).

On HydraDB (0.5.0, Docker, single node) with N `Person` entities and N `KNOWS` relations, on 74cf99e:

| N | call | latency | rows read |
|---|---|---|---|
| 1,000 | `search("person 17")` | 6 ms | 7 |
| 1,000 | `search("person 17", as_of="2999-01-01")` | 377 ms | 2,002 |
| 1,000 | `search("person 17", known_at="2999-01-01")` | 398 ms | 2,002 |
| 1,000 | `retrieve("person 17", as_of="2999-01-01")` | 408 ms | 2,072 |
| 10,000 | `search("person 17")` | 30 ms | 15 |
| 10,000 | `search("person 17", as_of="2999-01-01")` | 7.33 s | 40,004 |
| 10,000 | `search("person 17", known_at="2999-01-01")` | 8.03 s | 40,004 |
| 10,000 | `retrieve("person 17", as_of="2999-01-01")` | 7.55 s | 40,074 |

Each is a repeat call with no write in between (rows are what `match_nodes` and `match_edges` returned). The rows are the same on c727aca (main now): 2,002 for each time-travel `search` at N = 1,000.

The approved scope of #1056 left time-travel reads on the scan path ("as_of reads and very large namespaces keep the scan path"). This issue is the follow-up for the `as_of` and `known_at` part.

I expected a time-travel read to reuse the index too and only do the per-time work (visibility, properties as they stood then, source counts known then) in memory or for the entities that can score.

### How to reproduce

A test in the repo's style, added to `tests/test_seed_index.py`. It counts full entity scans the same way `test_seed_index_reads_entities_once_per_write` does. It fails on main on HydraDB, and so does its TypeScript mirror:

```python
def test_seed_index_serves_as_of_and_known_at_reads(monkeypatch):
    g = fresh_graph("seedasof", resolver="exact")
    scans = []
    scan = _ops.scan_nodes

    def counted(runner, ns, label, *args, **kwargs):
        if label == "Entity":
            scans.append(label)
        return scan(runner, ns, label, *args, **kwargs)

    monkeypatch.setattr(_ops, "scan_nodes", counted)

    async def check():
        await g.insert.facts({"entities": [{"type": "Person", "name": "Ann"}, {"type": "Company", "name": "Acme"}]})
        assert [h.id for h in (await g.search("ann")).hits] == ["person:ann"]
        assert [h.id for h in (await g.search("ann", as_of="2999-01-01")).hits] == ["person:ann"]
        assert [h.id for h in (await g.search("acme", known_at="2999-01-01")).hits] == ["company:acme"]
        assert (await g.search("ann", as_of="2000-01-01")).hits == []
        await g.retrieve("acme", as_of="2999-01-01")
        assert len(scans) == 1

    run(check())
```

```shell
SELFGRAPH_TEST_STORE=hydradb SG_HYDRADB_URI=bolt://127.0.0.1:27687 SG_HYDRADB_TOKEN=... \
  python -m pytest -q tests/test_seed_index.py::test_seed_index_serves_as_of_and_known_at_reads
```

Output on main (c727aca, and the same on 74cf99e), HydraDB 0.5.0:

```
$ git rev-parse --short HEAD -> c727aca; store: hydradb 0.5.0
>       assert len(scans) == 1
E       AssertionError: assert 5 == 1
E        +  where 5 = len(['Entity', 'Entity', 'Entity', 'Entity', 'Entity'])
tests/test_seed_index.py:165: AssertionError
FAILED tests/test_seed_index.py::test_seed_index_serves_as_of_and_known_at_reads
1 failed in 0.36s
```

The mirrored vitest case in `typescript/test/seedIndex.test.ts` fails the same way on main:

```
$ main 74cf99e, vitest, store: hydradb 0.5.0
     × serves as_of and known_at reads from the index 96ms
AssertionError: expected [ 'matchNodes', 'matchNodes', …(3) ] to have a length of 1 but got 5
```

### Which SDK

Both

### Version or commit

Measured on 74cf99e, fixture rerun on c727aca (main, 14 Dec). HydraDB `ghcr.io/hydra-db/hydradb:0.5.0`.

### Anything else

- A fix that keeps the report byte for byte: keep each entity's `history_json` in its seed index entry, and for an `as_of` read take the entities from the index, judge visibility with the existing `_visible_at`, apply the stored property history in memory (the same rule `entities_as_of` uses, split out as a pure helper), and recount sources known at `known_at` only for the entities that can score, since the corpus statistics do not use source counts. `_visible_at` still reads relations for entities created after `as_of`, as today. I have this working in both SDKs, with a test that checks every time-travel result against the unindexed path at past, current and future times, and can open the PR once this is approved.
- The index is still rebuilt after every write to the namespace, as for plain reads. That is separate.
- With that fix, most of what is left of an `as_of` search on HydraDB is `preferences_as_of`, which reads every edge leaving a `Profile` node with `to_label=None`. On HydraDB that took about 0.4 s per call on a 1,000 relation namespace that has no preferences at all. That read is #1477.
- Related, not the same: #1591 and #1575 (scheduled versions on default reads), #1458 and #1576 (`check_answerable` property values with `as_of`), #1437 (names in `as_of` reads).
- Searched before filing: `seed index`, `as_of seed`, `as_of index`, `search as_of`, `retrieve as_of`, `known_at`, `entities_as_of`, `_scan_seeds`, `write token`. #1056 added the index for plain reads; I found nothing for time-travel reads.
