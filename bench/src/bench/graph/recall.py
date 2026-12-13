"""Study-level retrieval recall of relevant_study_ids at the shared word budget; no reader calls.

Graph thresholds are cross-fit: for each fold, the grid point with the best mean recall on the other four folds
is applied to it, so every reported number comes from a configuration that never saw its questions. Recall
reads only relevant_study_ids, never answers. Tuning runs on the in-memory store (same algorithm, faster).
Run: `python -m bench.graph.recall [--skip-hydradb | --hydradb-only] [--graph-only]`. Writes results/graph/recall.json
and the per-fold choices the runner's graph arms read, results/tuning/hydragraph.json.
"""

import argparse
import itertools
import json
import statistics
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, replace

import numpy as np

from bench.components import Workbench
from bench.config import TUNING_DIR
from bench.dataset import NUM_FOLDS, Question, fold_of
from bench.graph.arms import TUNING_FILE
from bench.graph.embed import CachedEmbedder
from bench.graph.hipporag import HippoRAG2Retriever
from bench.graph.load import EMBED_CACHE, corpus, make_retriever
from bench.graph.model import read_extractions
from bench.graph.paths import FINDINGS_JSONL, RESULTS_DIR, dataset_path
from bench.graph.retriever import GraphConfig, HydraGraphRetriever, config_from_json
from bench.retrievers import BM25Retriever
from bench.types import Evidence, Retrieval

BUDGET_WORDS = 6000
# Widened after a first sweep chose the edges (lowest thresholds, 16 matches) in every fold.
GRID = {
    "treatment_threshold": (0.5, 0.6, 0.7, 0.8),
    "outcome_threshold": (0.4, 0.5, 0.6),
    "max_matches": (8, 16),
    # 0 (dense passages only) is left out on purpose: the arm under test is the graph.
    "max_studies": (1, 2, 4, 8),
}


def study_recall(evidence: Sequence[Evidence], relevant: Sequence[str]) -> float:
    if not relevant:
        return 1.0
    found = {e.chunk.study_id for e in evidence}
    return len(found & set(relevant)) / len(relevant)


RetrieveFn = Callable[[Question], Retrieval]


def per_question_recall(questions: Sequence[Question], retrieve: RetrieveFn) -> dict[str, float]:
    return {
        q.question_id: study_recall(retrieve(q).evidence, q.relevant_study_ids) for q in questions
    }


def summarize(questions: Sequence[Question], recall: dict[str, float]) -> dict[str, float]:
    def mean(qs: list[Question]) -> float:
        return round(statistics.fmean(recall[q.question_id] for q in qs), 4) if qs else float("nan")

    multi = [q for q in questions if len(q.relevant_study_ids) >= 2]
    single = [q for q in questions if len(q.relevant_study_ids) < 2]
    out = {
        "all": mean(list(questions)),
        "multi_study": mean(multi),
        "single_study": mean(single),
    }
    for fold in range(NUM_FOLDS):
        out[f"fold{fold}"] = mean([q for q in questions if fold_of(q.review_id) == fold])
    return out


def crossfit(
    questions: Sequence[Question], grid_recall: dict[GraphConfig, dict[str, float]]
) -> tuple[dict[int, GraphConfig], dict[str, float]]:
    """For each fold pick the config with the best mean recall on the other folds; return its held-out scores."""
    chosen: dict[int, GraphConfig] = {}
    held_out: dict[str, float] = {}
    for fold in range(NUM_FOLDS):
        train = [q.question_id for q in questions if fold_of(q.review_id) != fold]
        test = [q.question_id for q in questions if fold_of(q.review_id) == fold]
        best = max(
            grid_recall,
            key=lambda c: (
                statistics.fmean(grid_recall[c][qid] for qid in train),
                -c.max_matches,
            ),
        )
        chosen[fold] = best
        held_out.update({qid: grid_recall[best][qid] for qid in test})
    return chosen, held_out


def _grid(base: GraphConfig) -> list[GraphConfig]:
    keys = list(GRID)
    return [
        replace(base, **dict(zip(keys, values, strict=True)))
        for values in itertools.product(*GRID.values())
    ]


def _fold_config(retriever: HydraGraphRetriever, chosen: dict[int, GraphConfig]) -> RetrieveFn:
    return lambda q: retriever.with_config(chosen[fold_of(q.review_id)]).retrieve(q, BUDGET_WORDS)


BASELINES = ("bm25", "hipporag2")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--skip-hydradb",
        action="store_true",
        help="tune and score on the memory store only",
    )
    parser.add_argument(
        "--hydradb-only",
        action="store_true",
        help="score HydraDB with the configs a previous run chose",
    )
    parser.add_argument(
        "--graph-only",
        action="store_true",
        help="re-tune the graph arms and keep the baselines from the previous run",
    )
    args = parser.parse_args()
    data, chunks = corpus()
    questions = list(data.questions)
    report: dict[str, object] = {
        "budget_words": BUDGET_WORDS,
        "questions": len(questions),
    }
    results: dict[str, dict[str, float]] = {}

    base = GraphConfig(abstention=False, aggregation=False)
    chosen_by_variant: dict[str, dict[int, GraphConfig]] = {}
    if args.hydradb_only:
        previous = json.loads((RESULTS_DIR / "recall.json").read_text())
        results.update(previous["recall"])
        report["chosen_configs"] = previous["chosen_configs"]
        chosen_by_variant = {
            variant: {int(fold): config_from_json(cfg) for fold, cfg in folds.items()}
            for variant, folds in previous["chosen_configs"].items()
        }
    else:
        if args.graph_only:
            previous = json.loads((RESULTS_DIR / "recall.json").read_text())
            results.update({k: v for k, v in previous["recall"].items() if k in BASELINES})
        else:
            # The harness's own BM25 arm (stream 1), so the comparison uses the scored baseline as is.
            workbench = Workbench(dataset_path())
            bm25 = BM25Retriever(workbench.corpus, workbench.bm25)
            results["bm25"] = summarize(
                questions,
                per_question_recall(questions, lambda q: bm25.retrieve(q, BUDGET_WORDS)),
            )
            print(f"bm25 {results['bm25']['all']}", file=sys.stderr)

            embedder = CachedEmbedder(EMBED_CACHE)
            started = time.perf_counter()
            hippo = HippoRAG2Retriever(chunks, read_extractions(FINDINGS_JSONL), embedder)
            print(
                f"hipporag2 index built in {time.perf_counter() - started:.0f}s",
                file=sys.stderr,
            )
            results["hipporag2"] = summarize(
                questions,
                per_question_recall(questions, lambda q: hippo.retrieve(q, BUDGET_WORDS)),
            )
            print(f"hipporag2 {results['hipporag2']['all']}", file=sys.stderr)
            embedder.release()

        # No notes are scored here, so skip the abstention check during the sweep; it never changes evidence.
        memory = make_retriever("memory", base)
        grids: dict[str, dict[GraphConfig, dict[str, float]]] = {}
        for variant, variant_base in (
            ("hydragraph", base),
            ("hydragraph_traversal_off", replace(base, traversal=False)),
            ("hydragraph_vector_seed_off", replace(base, vector_seed=False)),
        ):
            started = time.perf_counter()
            grid = {
                c: per_question_recall(
                    questions,
                    lambda q, c=c: memory.with_config(c).retrieve(q, BUDGET_WORDS),
                )
                for c in _grid(variant_base)
            }
            grids[variant] = grid
            chosen, held_out = crossfit(questions, grid)
            chosen_by_variant[variant] = chosen
            results[f"{variant}_memory"] = summarize(questions, held_out)
            print(
                f"{variant} memory {results[f'{variant}_memory']['all']} ({time.perf_counter() - started:.0f}s)",
                file=sys.stderr,
            )

        report["chosen_configs"] = {
            variant: {str(fold): asdict(c) for fold, c in chosen.items()}
            for variant, chosen in chosen_by_variant.items()
        }
        TUNING_DIR.mkdir(parents=True, exist_ok=True)
        (TUNING_DIR / TUNING_FILE).write_text(json.dumps(report["chosen_configs"], indent=2) + "\n")
    if not args.skip_hydradb:
        hydra = make_retriever("hydradb", base)
        for variant, chosen in chosen_by_variant.items():
            started = time.perf_counter()
            fn = _fold_config(hydra, chosen)
            latencies: list[float] = []

            def timed(
                q: Question, fn: RetrieveFn = fn, latencies: list[float] = latencies
            ) -> Retrieval:
                result = fn(q)
                latencies.append(result.latency_ms)
                return result

            results[variant] = summarize(questions, per_question_recall(questions, timed))
            results[variant]["latency_ms_p50"] = round(float(np.percentile(latencies, 50)), 1)
            results[variant]["latency_ms_p95"] = round(float(np.percentile(latencies, 95)), 1)
            print(
                f"{variant} hydradb {results[variant]['all']} ({time.perf_counter() - started:.0f}s)",
                file=sys.stderr,
            )
    report["recall"] = results
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "recall.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
