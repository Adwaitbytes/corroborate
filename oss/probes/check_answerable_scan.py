"""Minimal repro: on HydraDB, check_answerable cost grows with namespace size; on SQLite it stays flat.

Usage (HydraDB from infra/docker-compose.yml):
    HYDRA_TOKEN=$(cat infra/.hydradb/auth-token) uv run --project bench python oss/probes/check_answerable_scan.py
Each size gets its own namespace. Prints p50 latency of check_answerable and of retrieve with and without as_of.
"""

import os
import statistics
import time
import uuid
from collections.abc import Callable

from selfgraph import HydraDBStore, SQLiteStore, SyncSelfGraph
from selfgraph.protocols import GraphStore

SIZES = (200, 1000, 4000)
REPEATS = 5


def facts(n: int) -> dict[str, list[dict[str, object]]]:
    entities: list[dict[str, object]] = [{"type": "Company", "name": "Acme"}]
    relations: list[dict[str, object]] = []
    for i in range(n):
        entities.append({"type": "Person", "name": f"Person {i}"})
        relations.append(
            {
                "from_entity": {"type": "Person", "name": f"Person {i}"},
                "type": "WORKS_AT",
                "to_entity": {"type": "Company", "name": "Acme"},
                "event_time": "2020-01-01",
            }
        )
    return {"entities": entities, "relations": relations}


def p50(action: Callable[[], object]) -> float:
    samples = []
    for _ in range(REPEATS):
        started = time.perf_counter()
        action()
        samples.append((time.perf_counter() - started) * 1000)
    return statistics.median(samples)


def run(label: str, make_store: Callable[[], GraphStore]) -> None:
    for n in SIZES:
        graph = SyncSelfGraph(make_store(), namespace=f"probe-{n}-{uuid.uuid4().hex[:6]}", resolver="exact")
        graph.initialize()
        batch = facts(n)
        for start in range(0, len(batch["relations"]), 500):
            graph.insert.facts(
                {
                    "entities": batch["entities"][start : start + 501],
                    "relations": batch["relations"][start : start + 500],
                }
            )
        ask = p50(lambda: graph.check_answerable("Where does Person 7 work?"))
        now = p50(lambda: graph.retrieve("Person 7 Acme"))
        then = p50(lambda: graph.retrieve("Person 7 Acme", as_of="2030-01-01"))
        print(f"{label:8} n={n:5}  check_answerable {ask:8.1f} ms  retrieve {now:8.1f} ms  retrieve(as_of) {then:8.1f} ms")
        graph.close()


if __name__ == "__main__":
    token = os.environ["HYDRA_TOKEN"]
    uri = os.environ.get("HYDRA_BOLT_URI", "bolt://127.0.0.1:7687")
    run("sqlite", lambda: SQLiteStore(":memory:"))
    run("hydradb", lambda: HydraDBStore(uri, auth=("neo4j", token)))
