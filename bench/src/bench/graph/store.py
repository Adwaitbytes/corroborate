"""Opens the same SelfGraph API over HydraDB or an in-memory store, and bulk-loads GraphFacts into it."""

import os
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from selfgraph import HydraDBStore, SQLiteStore, SyncSelfGraph
from selfgraph.errors import SelfGraphError

from bench.graph.build import GraphFacts
from bench.graph.paths import HYDRA_TOKEN_FILE

StoreKind = Literal["hydradb", "memory"]
NAMESPACE = "medevidence-v1"
SYNONYM_BATCH = 500


def hydra_uri() -> str:
    """HYDRADB_URL is the deploy contract (Fly secret); HYDRA_BOLT_PORT only moves the local compose port."""
    port = os.environ.get("HYDRA_BOLT_PORT", "7687")
    return os.environ.get("HYDRADB_URL", f"bolt://127.0.0.1:{port}")


def hydra_token() -> str:
    token = os.environ.get("HYDRADB_TOKEN")
    if token:
        return token
    if HYDRA_TOKEN_FILE.is_file():
        return HYDRA_TOKEN_FILE.read_text(encoding="utf-8").strip()
    raise RuntimeError(
        "set HYDRADB_TOKEN or run `make hydra-up` to create infra/.hydradb/auth-token"
    )


def open_graph(store: StoreKind, *, namespace: str = NAMESPACE) -> SyncSelfGraph:
    if store == "hydradb":
        backend = HydraDBStore(hydra_uri(), auth=("neo4j", hydra_token()))
    else:
        backend = SQLiteStore(":memory:")
    # Synonymy is modelled as SAME_AS edges, so SelfGraph's name-based merging stays off ("exact").
    graph = SyncSelfGraph(backend, namespace=namespace, resolver="exact", level="light")
    graph.initialize()
    return graph


@dataclass(frozen=True)
class LoadStats:
    studies: int
    findings: int
    synonym_edges: int
    seconds: float
    seconds_per_study: float


def _with_retry[T](action: Callable[[], T], *, attempts: int = 5) -> T:
    """A freshly started node accepts Bolt before it accepts writes (selfgraph#1405), so retry unreachable stores."""
    for attempt in range(attempts):
        try:
            return action()
        except SelfGraphError as error:
            if (
                getattr(error, "code", "") != "store_unreachable"
                or attempt == attempts - 1
            ):
                raise
            time.sleep(2.0 * (attempt + 1))
    raise AssertionError("unreachable")


def load_graph(
    graph: SyncSelfGraph, facts: GraphFacts, *, verbose: bool = False
) -> LoadStats:
    started = time.perf_counter()
    study_ids = sorted(facts.studies)
    skipped = 0
    for index, study_id in enumerate(study_ids, 1):
        study = facts.studies[study_id]
        study_facts = facts.study_facts(study_id)
        # Resume after an interrupted load: a source already holding all its relations is complete.
        stored = graph.sources.get(f"study:{study_id}")
        if stored is not None and stored.relations >= len(study_facts["relations"]):
            skipped += 1
            continue
        _with_retry(
            lambda study=study, study_facts=study_facts: graph.insert.text(
                study.content,
                source_id=f"study:{study.study_id}",
                event_time=study.date,
                facts=study_facts,
            )
        )
        if verbose and index % 25 == 0:
            rate = index / (time.perf_counter() - started)
            print(
                f"  {index}/{len(study_ids)} studies ({rate:.2f}/s, {skipped} already loaded)",
                file=sys.stderr,
            )
    synonyms = facts.synonym_facts()["relations"]
    for start in range(0, len(synonyms), SYNONYM_BATCH):
        batch = {"entities": [], "relations": synonyms[start : start + SYNONYM_BATCH]}
        _with_retry(lambda batch=batch: graph.insert.facts(batch))
    elapsed = time.perf_counter() - started
    return LoadStats(
        studies=len(study_ids),
        findings=len(facts.findings),
        synonym_edges=len(synonyms),
        seconds=round(elapsed, 1),
        seconds_per_study=round(elapsed / max(len(study_ids), 1), 3),
    )
