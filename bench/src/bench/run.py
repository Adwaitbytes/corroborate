"""Run one arm end to end: retrieve, read, and write `results/<arm>/run<k>.jsonl`.

python -m bench.run --arm bm25 --runs 3 [--limit N] [--fold F] [--offline]
"""

import argparse
import sys
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import cast

from bench.components import Workbench
from bench.config import (
    EVIDENCE_BUDGET_WORDS,
    EXPLORATORY_ARM,
    FIRST_RUN,
    RESULTS_DIR,
    TUNING_DIR,
)
from bench.dataset import Question, fold_of
from bench.reader import Reader, build_frozen_reader, to_prediction
from bench.records import PredictionRecord, write_records
from bench.retrievers import (
    BM25Retriever,
    ClosedBookRetriever,
    DenseRetriever,
    HybridRetriever,
    OracleRetriever,
    RerankRetriever,
)
from bench.tuning import load_hybrid_configs, load_rerank_configs
from bench.types import Retrieval, Retriever

GRAPH_ARMS = (
    "hydragraph",
    "hydragraph_traversal_off",
    "hydragraph_aggregation_off",
    "hydragraph_vector_seed_off",
    "hydragraph_abstention_off",
    "hydragraph_memory",
)


# bench.graph pulls in selfgraph and torch, so graph arms import it only when selected.
def _hipporag_arm(bench: Workbench, tuning: Path) -> Retriever:
    from bench.graph.arms import build_hipporag_arm

    return build_hipporag_arm()


def _native_arm(bench: Workbench, tuning: Path) -> Retriever:
    from bench.graph.native import HydraNativeRetriever, open_native_graph

    return HydraNativeRetriever(open_native_graph(), bench.corpus)


def _graph_arm(arm: str) -> Callable[[Workbench, Path], Retriever]:
    def build(bench: Workbench, tuning: Path) -> Retriever:
        from bench.graph.arms import build_graph_arm

        return build_graph_arm(arm, tuning)

    return build


ARMS: dict[str, Callable[[Workbench, Path], Retriever]] = {
    "closed_book": lambda bench, tuning: ClosedBookRetriever(),
    "bm25": lambda bench, tuning: BM25Retriever(bench.corpus, bench.bm25),
    "dense": lambda bench, tuning: DenseRetriever(bench.corpus, bench.dense),
    "hybrid": lambda bench, tuning: HybridRetriever(
        bench.corpus, bench.bm25, bench.dense, load_hybrid_configs(tuning / "hybrid.json")
    ),
    "hybrid_rerank": lambda bench, tuning: RerankRetriever(
        bench.corpus,
        bench.bm25,
        bench.dense,
        bench.reranker,
        load_rerank_configs(tuning / "hybrid_rerank.json"),
    ),
    "oracle": lambda bench, tuning: OracleRetriever(bench.corpus),
    "hipporag2": _hipporag_arm,
    # Post-hoc, exploratory (PREREGISTRATION.md, deviation 7); kept out of the preregistered report.
    EXPLORATORY_ARM: _native_arm,
    **{arm: _graph_arm(arm) for arm in GRAPH_ARMS},
}


def select_questions(
    questions: Sequence[Question], *, fold: int | None, limit: int | None
) -> list[Question]:
    picked = [q for q in questions if fold is None or fold_of(q.review_id) == fold]
    return picked if limit is None else picked[:limit]


def run_arm(
    retriever: Retriever,
    reader: Reader,
    questions: Sequence[Question],
    *,
    runs: Sequence[int],
    budget: int,
    concurrency: int,
) -> dict[int, list[PredictionRecord]]:
    # Retrieval runs once per question on this thread (local models are not thread-safe);
    # only the network-bound reader calls fan out. Retrieval is deterministic across runs.
    retrievals = [retriever.retrieve(q, budget) for q in questions]

    def answer(job: tuple[int, Question, Retrieval]) -> PredictionRecord:
        run, question, retrieval = job
        result = reader.read(question, retrieval, run)
        prediction = to_prediction(question, retrieval, result, arm=retriever.name, run=run)
        return PredictionRecord(
            prediction=prediction,
            retrieval_latency_ms=retrieval.latency_ms,
            reader_cached=result.cached,
            latency_source=result.latency_source,
        )

    jobs = [(run, q, r) for run in runs for q, r in zip(questions, retrievals, strict=True)]
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        records = list(pool.map(answer, jobs))
    return {run: [r for r in records if r.prediction.run == run] for run in runs}


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--arm", required=True, choices=sorted(ARMS))
    parser.add_argument("--runs", type=int, default=3, help="number of runs, written as run1..runN")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--fold", type=int, default=None)
    parser.add_argument(
        "--offline", action="store_true", help="replay from the cache; a miss is an error"
    )
    parser.add_argument("--concurrency", type=int, default=8)
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    parser.add_argument("--tuning-dir", type=Path, default=TUNING_DIR)
    args = parser.parse_args(argv)
    arm = cast(str, args.arm)
    offline = cast(bool, args.offline)
    results_dir = cast(Path, args.results_dir)

    bench = Workbench()
    retriever = ARMS[arm](bench, cast(Path, args.tuning_dir))
    questions = select_questions(
        bench.benchmark.questions,
        fold=cast(int | None, args.fold),
        limit=cast(int | None, args.limit),
    )
    reader = build_frozen_reader(offline=offline)
    results = run_arm(
        retriever,
        reader,
        questions,
        runs=range(FIRST_RUN, FIRST_RUN + cast(int, args.runs)),
        budget=EVIDENCE_BUDGET_WORDS,
        concurrency=cast(int, args.concurrency),
    )
    for run, records in results.items():
        path = results_dir / arm / f"run{run}.jsonl"
        write_records(path, records)
        live = sum(not r.reader_cached for r in records)
        tokens_in = sum(r.prediction.input_tokens for r in records)
        tokens_out = sum(r.prediction.output_tokens for r in records)
        cost = sum(r.prediction.cost_usd for r in records)
        print(
            f"{arm} run {run}: {len(records)} questions ({live} live calls) -> {path}; "
            f"input tokens {tokens_in}, output tokens {tokens_out}, cost ${cost:.4f}",
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()
