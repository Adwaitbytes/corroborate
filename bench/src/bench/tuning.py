"""Cross-fit retrieval tuning: each fold's configuration is chosen on the other four folds.

The only objective is study-level recall of `relevant_study_ids` in the packed evidence.
Answer labels are never read here (see PREREGISTRATION.md, "Folds and tuning").
"""

import argparse
import json
from collections.abc import Callable, Hashable, Sequence
from dataclasses import asdict, dataclass
from itertools import product
from pathlib import Path
from typing import cast

from bench.components import Workbench
from bench.config import EVIDENCE_BUDGET_WORDS, TUNING_DIR
from bench.dataset import NUM_FOLDS, Question, fold_of
from bench.ranking import HybridConfig, RerankConfig
from bench.retrievers import HybridRetriever, RerankRetriever
from bench.types import Evidence

# Grid order matters: ties go to the earliest entry, so the conventional defaults come first.
DENSE_WEIGHTS = (0.5, 0.25, 0.75)
CANDIDATE_DEPTHS = (50, 20, 100)
# 50 is the planned depth; deeper reranking is out of compute budget on a laptop GPU.
RERANK_DEPTHS = (50, 20, 30)
HYBRID_GRID: tuple[HybridConfig, ...] = tuple(
    HybridConfig(dense_weight=w, depth=d) for w, d in product(DENSE_WEIGHTS, CANDIDATE_DEPTHS)
)


@dataclass(frozen=True)
class FoldChoice[C: Hashable]:
    config: C
    train_recall: float
    n_train: int


def study_recall(evidence: Sequence[Evidence], relevant: Sequence[str]) -> float:
    if not relevant:
        raise ValueError("study recall is undefined without relevant studies")
    found = {e.chunk.study_id for e in evidence}
    return len(found & set(relevant)) / len(set(relevant))


def cross_fit[C: Hashable](
    questions: Sequence[Question],
    candidates_for_fold: Callable[[int], Sequence[C]],
    evaluate: Callable[[C, Question], float],
) -> dict[int, FoldChoice[C]]:
    memo: dict[tuple[C, str], float] = {}

    def score(config: C, question: Question) -> float:
        key = (config, question.question_id)
        if key not in memo:
            memo[key] = evaluate(config, question)
        return memo[key]

    choices: dict[int, FoldChoice[C]] = {}
    for fold in range(NUM_FOLDS):
        train = [q for q in questions if fold_of(q.review_id) != fold]
        if not train:
            raise ValueError(f"fold {fold} has no training questions")
        best: FoldChoice[C] | None = None
        for config in candidates_for_fold(fold):
            mean = sum(score(config, q) for q in train) / len(train)
            if best is None or mean > best.train_recall:
                best = FoldChoice(config=config, train_recall=mean, n_train=len(train))
        if best is None:
            raise ValueError(f"no candidate configurations for fold {fold}")
        choices[fold] = best
    return choices


def write_choices(
    path: Path,
    arm: str,
    choices: dict[int, FoldChoice[HybridConfig]] | dict[int, FoldChoice[RerankConfig]],
) -> None:
    payload = {
        "arm": arm,
        "objective": "mean study-level recall of relevant_study_ids in packed evidence, other four folds",
        "folds": {
            str(fold): {
                "config": asdict(choice.config),
                "train_recall": choice.train_recall,
                "n_train": choice.n_train,
            }
            for fold, choice in sorted(choices.items())
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def _fold_configs(path: Path) -> dict[int, dict[str, object]]:
    payload = cast(dict[str, object], json.loads(path.read_text(encoding="utf-8")))
    folds = cast(dict[str, dict[str, object]], payload["folds"])
    configs = {int(fold): cast(dict[str, object], entry["config"]) for fold, entry in folds.items()}
    if set(configs) != set(range(NUM_FOLDS)):
        raise ValueError(f"{path} must hold a configuration for each of {NUM_FOLDS} folds")
    return configs


def _hybrid(raw: dict[str, object]) -> HybridConfig:
    return HybridConfig(
        dense_weight=float(cast(float, raw["dense_weight"])), depth=int(cast(int, raw["depth"]))
    )


def load_hybrid_configs(path: Path) -> dict[int, HybridConfig]:
    return {fold: _hybrid(raw) for fold, raw in _fold_configs(path).items()}


def load_rerank_configs(path: Path) -> dict[int, RerankConfig]:
    return {
        fold: RerankConfig(
            hybrid=_hybrid(cast(dict[str, object], raw["hybrid"])),
            rerank_depth=int(cast(int, raw["rerank_depth"])),
        )
        for fold, raw in _fold_configs(path).items()
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=TUNING_DIR)
    args = parser.parse_args()
    out_dir = cast(Path, args.out)

    bench = Workbench()
    questions = bench.benchmark.questions
    corpus = bench.corpus

    def hybrid_recall(config: HybridConfig, question: Question) -> float:
        retriever = HybridRetriever(
            corpus, bench.bm25, bench.dense, dict.fromkeys(range(NUM_FOLDS), config)
        )
        evidence = retriever.retrieve(question, EVIDENCE_BUDGET_WORDS).evidence
        return study_recall(evidence, question.relevant_study_ids)

    def rerank_recall(config: RerankConfig, question: Question) -> float:
        retriever = RerankRetriever(
            corpus,
            bench.bm25,
            bench.dense,
            bench.cached_reranker,
            dict.fromkeys(range(NUM_FOLDS), config),
        )
        evidence = retriever.retrieve(question, EVIDENCE_BUDGET_WORDS).evidence
        return study_recall(evidence, question.relevant_study_ids)

    hybrid = cross_fit(questions, lambda fold: HYBRID_GRID, hybrid_recall)
    write_choices(out_dir / "hybrid.json", "hybrid", hybrid)
    for fold, choice in sorted(hybrid.items()):
        print(f"hybrid fold {fold}: {choice.config} train recall {choice.train_recall:.4f}")

    rerank = cross_fit(
        questions,
        lambda fold: [RerankConfig(hybrid[fold].config, depth) for depth in RERANK_DEPTHS],
        rerank_recall,
    )
    write_choices(out_dir / "hybrid_rerank.json", "hybrid_rerank", rerank)
    for fold, choice in sorted(rerank.items()):
        print(f"hybrid_rerank fold {fold}: {choice.config} train recall {choice.train_recall:.4f}")


if __name__ == "__main__":
    main()
