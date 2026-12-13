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
