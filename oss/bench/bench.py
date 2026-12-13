import asyncio
import os
import statistics
import sys
import time
import uuid

import selfgraph
from selfgraph import HydraDBStore, SelfGraph
from selfgraph.errors import SelfGraphError

URI = os.environ["SG_HYDRADB_URI"]
TOKEN = os.environ["SG_HYDRADB_TOKEN"]


def counting(store):
    rows = {"n": 0}
    mn, me = store.match_nodes, store.match_edges

    async def nodes(*a, **k):
        out = await mn(*a, **k)
        rows["n"] += len(out)
        return out

    async def edges(*a, **k):
        out = await me(*a, **k)
        rows["n"] += len(out)
        return out

    store.match_nodes, store.match_edges = nodes, edges
    return rows


async def timed(label, fn, rows, reps=int(os.environ.get("BENCH_REPS", "2"))):
    times, read = [], []
    for i in range(reps + 1):
        rows["n"] = 0
        t = time.perf_counter()
        try:
            await fn()
        except SelfGraphError as exc:
            print(f"  {label:<48} FAILED after {time.perf_counter() - t:.1f} s: {str(exc)[:150]}", flush=True)
            return
        if i:
            times.append(time.perf_counter() - t)
            read.append(rows["n"])
        else:
            first = (time.perf_counter() - t, rows["n"])
    print(
        f"  {label:<48} first {first[0] * 1000:8.1f} ms ({first[1]:>6} rows)   "
        f"then p50 {statistics.median(times) * 1000:8.1f} ms ({statistics.median(read):>6.0f} rows)",
        flush=True,
    )


async def main(n):
    store = HydraDBStore(URI, auth=("neo4j", TOKEN))
    g = SelfGraph(store=store, namespace=f"bench-{n}-{uuid.uuid4().hex[:6]}", resolver="exact")
    t = time.perf_counter()
    for start in range(0, n, 2000):
        people = [{"name": f"Person {i}", "type": "Person"} for i in range(start, min(n, start + 2000))]
        await g.insert.facts({"entities": people})
    await g.insert.facts({"entities": [{"name": "Acme", "type": "Company"}]})
    for start in range(0, n, 2000):
        rels = [
            {"from_entity": f"person:person-{i}", "type": "KNOWS", "to_entity": f"person:person-{(i * 7 + 1) % n}"}
            for i in range(start, min(n, start + 2000))
        ]
        await g.insert.facts({"relations": rels})
    await g.insert.facts({"relations": [{"from_entity": "person:person-9", "type": "WORKS_AT", "to_entity": "company:acme"}]})
    print(f"N = {n} entities, {n + 1} relations (loaded in {time.perf_counter() - t:.0f} s)", flush=True)
    rows = counting(store)
    only = os.environ.get("BENCH_ONLY", "")
    if only != "search":
        await timed('check_answerable("Where does Zorblax work?")', lambda: g.check_answerable("Where does Zorblax work?"), rows)
    if only != "search":
        await timed('check_answerable("Does Person 9 work at Acme?")', lambda: g.check_answerable("Does Person 9 work at Acme?"), rows)
    if only != "answer":
        await timed('search("person 17")', lambda: g.search("person 17", k=5), rows)
    if only != "answer":
        await timed('search("person 17", as_of="2999-01-01")', lambda: g.search("person 17", k=5, as_of="2999-01-01"), rows)
    if only != "answer":
        await timed('search("person 17", known_at="2999-01-01")', lambda: g.search("person 17", k=5, known_at="2999-01-01"), rows)
    if only != "answer":
        await timed('retrieve("person 17")', lambda: g.retrieve("person 17", k=5, depth=1), rows)
    if only != "answer":
        await timed('retrieve("person 17", as_of="2999-01-01")', lambda: g.retrieve("person 17", k=5, depth=1, as_of="2999-01-01"), rows)
    await g.close()


print(f"selfgraph from {selfgraph.__file__}", flush=True)
for n in map(int, sys.argv[1:]):
    asyncio.run(main(n))
