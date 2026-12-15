"""Score every arm in `results/` and write `results/RESULTS.md` and `results/summary.json`.

Statistics follow PREREGISTRATION.md: mean ± sample sd over reader runs; against the primary
baseline, an exact McNemar test on the first run and a paired bootstrap CI that resamples Cochrane
reviews; Holm correction across the secondary family.
"""

import argparse
import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Literal, cast

from bench.config import (
    DATA_PATH,
    EXPLORATORY_ARM,
    PRIMARY_BASELINE,
    PRIMARY_SYSTEM,
    RESULTS_DIR,
)
from bench.dataset import Question, load_medevidence
from bench.metrics import RunMetrics, percentile, run_metrics
from bench.records import PredictionRecord, read_records
from bench.stats import cluster_bootstrap_ci, exact_mcnemar, holm_adjust, mean_sd
from bench.types import Prediction

Subset = Literal["all", "multi-study", "single-study"]
Family = Literal["primary", "secondary"]
_RUN_FILE = re.compile(r"^run(\d+)\.jsonl$")


@dataclass(frozen=True)
class Stat:
    mean: float | None
    sd: float | None
    n_runs: int


@dataclass(frozen=True)
class Latency:
    n: int
    p50: float | None
    p95: float | None
    p99: float | None


@dataclass(frozen=True)
class ArmSummary:
    arm: str
    runs: int
    n_questions: int
    accuracy: Stat
    macro_f1: Stat
    insufficient_precision: Stat
    insufficient_recall: Stat
    citation_precision: Stat
    citation_recall: Stat
    study_recall: Stat
    parse_rate: Stat
    cost_per_question: Stat
    input_tokens_per_question: Stat
    output_tokens_per_question: Stat
    latency_ms: Latency


@dataclass(frozen=True)
class Comparison:
    arm: str
    baseline: str
    subset: Subset
    family: Family
    n: int
    accuracy_arm: float
    accuracy_baseline: float
    delta: float
    ci_low: float
    ci_high: float
    mcnemar_b: int
    mcnemar_c: int
    p_value: float
    p_holm: float | None
    recall_delta: float
    recall_ci_low: float
    recall_ci_high: float


@dataclass(frozen=True)
class Summary:
    baseline: str
    primary: str
    resamples: int
    arms: dict[str, ArmSummary]
    comparisons: list[Comparison]


def load_arm_runs(results_dir: Path) -> dict[str, dict[int, list[PredictionRecord]]]:
    arms: dict[str, dict[int, list[PredictionRecord]]] = {}
    for arm_dir in sorted(
        p for p in results_dir.iterdir() if p.is_dir() and p.name != EXPLORATORY_ARM
    ):
        runs: dict[int, list[PredictionRecord]] = {}
        for path in sorted(arm_dir.iterdir()):
            match = _RUN_FILE.match(path.name)
            if match:
                runs[int(match.group(1))] = read_records(path)
        if runs:
            arms[arm_dir.name] = runs
    return arms


def _stat(values: Sequence[float | None]) -> Stat:
    present = [v for v in values if v is not None]
    if not present:
        return Stat(mean=None, sd=None, n_runs=0)
    summary = mean_sd(present)
    return Stat(mean=summary.mean, sd=summary.sd, n_runs=len(present))


def _arm_summary(
    arm: str, runs: Mapping[int, list[PredictionRecord]], questions: Mapping[str, Question]
) -> ArmSummary:
    per_run: list[RunMetrics] = [
        run_metrics([r.prediction for r in records], questions)
        for _, records in sorted(runs.items())
    ]

    def stat(getter: Callable[[RunMetrics], float | None]) -> Stat:
        return _stat([getter(m) for m in per_run])

    # Cache replays have no live reader time; they are left out rather than reported as ~0 ms.
    latencies = [
        r.prediction.latency_ms
        for records in runs.values()
        for r in records
        if r.latency_source != "missing"
    ]
    latency = Latency(
        n=len(latencies),
        p50=percentile(latencies, 50) if latencies else None,
        p95=percentile(latencies, 95) if latencies else None,
        p99=percentile(latencies, 99) if latencies else None,
    )
    return ArmSummary(
        arm=arm,
        runs=len(per_run),
        n_questions=per_run[0].n,
        accuracy=stat(lambda m: m.accuracy),
        macro_f1=stat(lambda m: m.macro_f1),
        insufficient_precision=stat(lambda m: m.insufficient_precision),
        insufficient_recall=stat(lambda m: m.insufficient_recall),
        citation_precision=stat(lambda m: m.citation_precision),
        citation_recall=stat(lambda m: m.citation_recall),
        study_recall=stat(lambda m: m.study_recall),
        parse_rate=stat(lambda m: m.parse_rate),
        cost_per_question=stat(lambda m: m.cost_per_question),
        input_tokens_per_question=stat(lambda m: m.input_tokens_per_question),
        output_tokens_per_question=stat(lambda m: m.output_tokens_per_question),
        latency_ms=latency,
    )


def _recall(prediction: Prediction, question: Question) -> float:
    relevant = set(question.relevant_study_ids)
    return len(set(prediction.retrieved_study_ids) & relevant) / len(relevant)


def _compare(
    arm: str,
    baseline: str,
    arm_run: Mapping[str, Prediction],
    base_run: Mapping[str, Prediction],
    questions: Mapping[str, Question],
    *,
    subset: Subset,
    family: Family,
    resamples: int,
) -> Comparison | None:
    ids = sorted(set(arm_run) & set(base_run))
    if subset == "multi-study":
        ids = [i for i in ids if len(questions[i].relevant_study_ids) >= 2]
    elif subset == "single-study":
        ids = [i for i in ids if len(questions[i].relevant_study_ids) == 1]
    if not ids:
        return None
    a_correct = [arm_run[i].label == questions[i].answer for i in ids]
    b_correct = [base_run[i].label == questions[i].answer for i in ids]
    clusters = [questions[i].review_id for i in ids]
    accuracy_ci = cluster_bootstrap_ci(
        [float(x) for x in a_correct], [float(x) for x in b_correct], clusters, resamples=resamples
    )
    recall_ci = cluster_bootstrap_ci(
        [_recall(arm_run[i], questions[i]) for i in ids],
        [_recall(base_run[i], questions[i]) for i in ids],
        clusters,
        resamples=resamples,
    )
    mcnemar = exact_mcnemar(a_correct, b_correct)
    return Comparison(
        arm=arm,
        baseline=baseline,
        subset=subset,
        family=family,
        n=len(ids),
        accuracy_arm=sum(a_correct) / len(ids),
        accuracy_baseline=sum(b_correct) / len(ids),
        delta=accuracy_ci.delta,
        ci_low=accuracy_ci.low,
        ci_high=accuracy_ci.high,
        mcnemar_b=mcnemar.b,
        mcnemar_c=mcnemar.c,
        p_value=mcnemar.p_value,
        p_holm=None,
        recall_delta=recall_ci.delta,
        recall_ci_low=recall_ci.low,
        recall_ci_high=recall_ci.high,
    )


def build_summary(
    arm_runs: Mapping[str, Mapping[int, list[PredictionRecord]]],
    questions: Mapping[str, Question],
    *,
    baseline: str = PRIMARY_BASELINE,
    primary: str = PRIMARY_SYSTEM,
    resamples: int = 10_000,
) -> Summary:
    arms = {arm: _arm_summary(arm, runs, questions) for arm, runs in arm_runs.items()}
    comparisons: list[Comparison] = []
    if baseline in arm_runs:
        base_first = {
            r.prediction.question_id: r.prediction
            for r in arm_runs[baseline][min(arm_runs[baseline])]
        }
        for arm, runs in arm_runs.items():
            if arm == baseline:
                continue
            first = {r.prediction.question_id: r.prediction for r in runs[min(runs)]}
            # H2 splits the primary comparison by number of relevant studies.
            subsets: tuple[Subset, ...] = (
                ("all", "multi-study", "single-study") if arm == primary else ("all",)
            )
            for subset in subsets:
                family: Family = "primary" if arm == primary and subset == "all" else "secondary"
                result = _compare(
                    arm,
                    baseline,
                    first,
                    base_first,
                    questions,
                    subset=subset,
                    family=family,
                    resamples=resamples,
                )
                if result is not None:
                    comparisons.append(result)
    secondary = [i for i, c in enumerate(comparisons) if c.family == "secondary"]
    adjusted = holm_adjust([comparisons[i].p_value for i in secondary])
    for i, p_holm in zip(secondary, adjusted, strict=True):
        comparisons[i] = replace(comparisons[i], p_holm=p_holm)
    return Summary(
        baseline=baseline, primary=primary, resamples=resamples, arms=arms, comparisons=comparisons
    )


def summary_json(summary: Summary) -> str:
    return json.dumps(asdict(summary), indent=2, sort_keys=False) + "\n"


def _num(value: float | None, digits: int = 3) -> str:
    return "n/a" if value is None else f"{value:.{digits}f}"


def _mean_sd(stat: Stat, digits: int = 3) -> str:
    if stat.mean is None:
        return "n/a"
    return f"{stat.mean:.{digits}f} ± {_num(stat.sd, digits)}"


def render_markdown(summary: Summary) -> str:
    lines = [
        "# Results",
        "",
        "Generated by `python -m bench.report` from `results/<arm>/run<k>.jsonl`. Do not edit by hand.",
        "",
        "## Arms",
        "",
        "Mean ± sample sd over reader runs. Latency pools all runs and excludes cache replays "
        "without a recorded live latency (n = rows used).",
        "",
        "| arm | runs | n | accuracy | macro-F1 | insuff. P | insuff. R | cite P | cite R | study recall "
        "| parse ok | $/question | in tok/q | out tok/q | p50 ms | p95 ms | p99 ms | latency n |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for arm in sorted(summary.arms):
        s = summary.arms[arm]
        lines.append(
            f"| {arm} | {s.runs} | {s.n_questions} | {_mean_sd(s.accuracy)} | {_mean_sd(s.macro_f1)} "
            f"| {_mean_sd(s.insufficient_precision)} | {_mean_sd(s.insufficient_recall)} "
            f"| {_mean_sd(s.citation_precision)} | {_mean_sd(s.citation_recall)} | {_mean_sd(s.study_recall)} "
            f"| {_mean_sd(s.parse_rate)} | {_mean_sd(s.cost_per_question, 4)} "
            f"| {_mean_sd(s.input_tokens_per_question, 0)} | {_mean_sd(s.output_tokens_per_question, 0)} "
            f"| {_num(s.latency_ms.p50, 0)} | {_num(s.latency_ms.p95, 0)} | {_num(s.latency_ms.p99, 0)} "
            f"| {s.latency_ms.n} |"
        )
    lines += [
        "",
        f"## Comparisons against `{summary.baseline}` (first run)",
        "",
        f"Exact McNemar (two-sided); 95% CI from a paired bootstrap resampling Cochrane reviews "
        f"({summary.resamples} resamples). Holm correction across the secondary family. "
        "Recall delta is study recall of `relevant_sources` in the packed evidence.",
        "",
        "| arm | subset | family | n | acc arm | acc base | delta | 95% CI | b / c | McNemar p | Holm p "
        "| recall delta | recall 95% CI |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    if not summary.comparisons:
        lines.append(f"| (no comparisons: `{summary.baseline}` results missing) |||||||||||||")
    for c in summary.comparisons:
        lines.append(
            f"| {c.arm} | {c.subset} | {c.family} | {c.n} | {c.accuracy_arm:.3f} | {c.accuracy_baseline:.3f} "
            f"| {c.delta:+.3f} | [{c.ci_low:+.3f}, {c.ci_high:+.3f}] | {c.mcnemar_b} / {c.mcnemar_c} "
            f"| {c.p_value:.4f} | {_num(c.p_holm, 4)} | {c.recall_delta:+.3f} "
            f"| [{c.recall_ci_low:+.3f}, {c.recall_ci_high:+.3f}] |"
        )
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    parser.add_argument("--resamples", type=int, default=10_000)
    args = parser.parse_args(argv)
    results_dir = cast(Path, args.results_dir)

    benchmark = load_medevidence(DATA_PATH)
    questions = {q.question_id: q for q in benchmark.questions}
    summary = build_summary(
        load_arm_runs(results_dir), questions, resamples=cast(int, args.resamples)
    )
    (results_dir / "summary.json").write_text(summary_json(summary), encoding="utf-8")
    (results_dir / "RESULTS.md").write_text(render_markdown(summary), encoding="utf-8")
    print(
        f"wrote {results_dir / 'RESULTS.md'} and {results_dir / 'summary.json'} ({len(summary.arms)} arms)"
    )


if __name__ == "__main__":
    main()
