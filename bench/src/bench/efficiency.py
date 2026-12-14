"""Accuracy against retrieval latency and cost per arm, from the committed result files only.

Post-hoc and descriptive. Reads results/summary.json (accuracy over three runs, cost per question)
and the `trust` rows of results/analysis.json (retrieval latency, measured once per question), adds
an `efficiency` key to analysis.json, appends a section to ANALYSIS.md and draws
docs/assets/efficiency.svg. Makes no runs and no calls; rerunning it changes nothing.

python -m bench.efficiency [--results-dir results] [--svg docs/assets/efficiency.svg]
"""

import argparse
import json
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Literal, cast

from bench.config import REPO_ROOT, RESULTS_DIR

Role = Literal["retrieval", "ceiling", "floor"]

# Only real retrieval choices are ranked. The oracle is handed the gold studies and closed-book
# retrieves nothing, so neither is an option a deployment could pick on the latency axis.
ROLES: dict[str, Role] = {
    "hybrid_rerank": "retrieval",
    "bm25": "retrieval",
    "hybrid": "retrieval",
    "hipporag2": "retrieval",
    "dense": "retrieval",
    "hydragraph": "retrieval",
    "oracle": "ceiling",
    "closed_book": "floor",
}
SECTION_HEADING = "## 8. Efficiency: accuracy against retrieval latency"
SVG_PATH = REPO_ROOT / "docs" / "assets" / "efficiency.svg"

ULTRAMARINE = "#1E3BD6"
PARCHMENT = "#F2E8D5"
# A mid-tone grey stays legible on GitHub's white and near-black backgrounds alike.
MID = "#8A8FA6"


@dataclass(frozen=True)
class Point:
    arm: str
    accuracy: float
    latency_ms: float


def pareto_frontier(points: Iterable[Point]) -> set[str]:
    """Arms no other arm matches or beats on both accuracy (higher) and latency (lower)."""
    candidates = list(points)

    def dominated(p: Point) -> bool:
        return any(
            q.accuracy >= p.accuracy
            and q.latency_ms <= p.latency_ms
            and (q.accuracy > p.accuracy or q.latency_ms < p.latency_ms)
            for q in candidates
        )

    return {p.arm for p in candidates if not dominated(p)}


@dataclass(frozen=True)
class EfficiencyRow:
    arm: str
    role: Role
    accuracy_mean: float
    accuracy_sd: float
    n_runs: int
    retrieval_ms_p50: float | None
    retrieval_ms_n: int
    cost_per_question_usd: float
    on_frontier: bool | None


@dataclass(frozen=True)
class Efficiency:
    note: str
    latency_basis: str
    cost_basis: str
    frontier_arms: list[str]
    graph_build_cost_usd: float | None
    arms: list[EfficiencyRow]


NOTE = (
    "Post-hoc, descriptive. Frontier is over the six retrieval arms on mean accuracy and "
    "retrieval p50; it ignores run-to-run spread, and accuracy gaps of about one sd are noise."
)
LATENCY_BASIS = (
    "Retrieval wall-clock per question, run 1, on one laptop (Apple silicon, models on MPS). "
    "Benchmark question embeddings are precomputed, so dense vector scoring excludes query "
    "encoding; the hybrid_rerank cross-encoder runs inside the timer."
)
COST_BASIS = (
    "Online cost per question: the reader call at list price, mean over runs. Retrieval runs "
    "locally and is not priced. graph_build_cost_usd is the one-time graph extraction for "
    "hydragraph, from results/graph/extract_summary.txt."
)


def _obj(value: object) -> Mapping[str, object]:
    if not isinstance(value, dict):
        raise TypeError(f"expected an object, got {type(value).__name__}")
    return cast(Mapping[str, object], value)


def _num(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError(f"expected a number, got {value!r}")
    return float(value)


def build_efficiency(
    summary: Mapping[str, object],
    analysis: Mapping[str, object],
    graph_build_cost_usd: float | None,
) -> Efficiency:
    arms = _obj(summary["arms"])
    trust_rows = analysis["trust"]
    if not isinstance(trust_rows, list):
        raise TypeError("analysis.json 'trust' must be a list")
    trust = {str(_obj(r)["arm"]): _obj(r) for r in cast(list[object], trust_rows)}

    rows: list[EfficiencyRow] = []
    for arm, role in ROLES.items():
        if arm not in arms:
            continue
        stats = _obj(arms[arm])
        accuracy = _obj(stats["accuracy"])
        latency = trust.get(arm)
        rows.append(
            EfficiencyRow(
                arm=arm,
                role=role,
                accuracy_mean=_num(accuracy["mean"]),
                accuracy_sd=_num(accuracy["sd"]),
                n_runs=int(_num(accuracy["n_runs"])),
                retrieval_ms_p50=None if latency is None else _num(latency["retrieval_ms_p50"]),
                retrieval_ms_n=0 if latency is None else int(_num(latency["retrieval_ms_n"])),
                cost_per_question_usd=_num(_obj(stats["cost_per_question"])["mean"]),
                on_frontier=None,
            )
        )
    ranked = [
        Point(r.arm, r.accuracy_mean, r.retrieval_ms_p50)
        for r in rows
        if r.role == "retrieval" and r.retrieval_ms_p50 is not None
    ]
    frontier = pareto_frontier(ranked)
    ranked_arms = {p.arm for p in ranked}
    rows = [replace(r, on_frontier=r.arm in frontier) if r.arm in ranked_arms else r for r in rows]
    retrieval_first = sorted(rows, key=lambda r: (r.role != "retrieval", -r.accuracy_mean))
    return Efficiency(
        note=NOTE,
        latency_basis=LATENCY_BASIS,
        cost_basis=COST_BASIS,
        frontier_arms=[r.arm for r in retrieval_first if r.on_frontier],
        graph_build_cost_usd=graph_build_cost_usd,
        arms=retrieval_first,
    )


def read_graph_build_cost(results_dir: Path) -> float | None:
    """`cost_usd` of the extraction summary; its first line is prose, the rest is JSON."""
    path = results_dir / "graph" / "extract_summary.txt"
    if not path.is_file():
        return None
    _, _, body = path.read_text(encoding="utf-8").partition("\n")
    return _num(_obj(json.loads(body))["cost_usd"])


# --- rendering --------------------------------------------------------------------------------


def _ms(value: float | None) -> str:
    return "not measured" if value is None else f"{value:,.1f}"


def _frontier(row: EfficiencyRow) -> str:
    if row.on_frontier is None:
        return f"not ranked ({row.role})"
    return "yes" if row.on_frontier else "no"


def render_markdown(e: Efficiency) -> str:
    out = [
        f"{SECTION_HEADING} (post-hoc, descriptive)",
        "",
        "Built by `bench.efficiency` from `summary.json` and the trust rows above; no new runs. "
        + e.note,
        "",
        e.latency_basis + " " + e.cost_basis,
        "",
        "| arm | accuracy, mean ± sd of 3 runs | retrieval p50 ms | online $/question | on accuracy-latency frontier |",
        "|---|---|---|---|---|",
    ]
    for r in e.arms:
        out.append(
            f"| {r.arm} | {r.accuracy_mean:.3f} ± {r.accuracy_sd:.3f} | {_ms(r.retrieval_ms_p50)} "
            f"| {r.cost_per_question_usd:.4f} | {_frontier(r)} |"
        )
    if e.graph_build_cost_usd is not None:
        out += [
            "",
            f"One-time graph extraction for hydragraph: ${e.graph_build_cost_usd:.2f}.",
        ]
    return "\n".join(out) + "\n"


# Label offsets keep the three sub-millisecond lexical and dense arms legible where they cluster.
_LABELS: dict[str, tuple[float, float, Literal["start", "end"]]] = {
    "hybrid_rerank": (-10, -10, "end"),
    "bm25": (8, -9, "start"),
    "hybrid": (-9, 4, "end"),
    "dense": (8, 15, "start"),
    "hipporag2": (9, 4, "start"),
    "hydragraph": (9, 4, "start"),
}
_W, _H = 720, 440
_LEFT, _RIGHT, _TOP, _BOTTOM = 64, 24, 52, 58


def _decades(values: Sequence[float]) -> tuple[int, int]:
    return math.floor(math.log10(min(values))), math.ceil(math.log10(max(values)))


def render_svg(e: Efficiency) -> str:
    plotted = [r for r in e.arms if r.role == "retrieval" and r.retrieval_ms_p50 is not None]
    ceiling = next((r for r in e.arms if r.role == "ceiling"), None)
    lo_dec, hi_dec = _decades([cast(float, r.retrieval_ms_p50) for r in plotted])
    accuracies = [r.accuracy_mean + s * r.accuracy_sd for r in plotted for s in (-1, 1)]
    if ceiling is not None:
        accuracies.append(ceiling.accuracy_mean)
    y_lo = math.floor(min(accuracies) * 50) / 50
    y_hi = math.ceil(max(accuracies) * 50) / 50
    plot_w, plot_h = _W - _LEFT - _RIGHT, _H - _TOP - _BOTTOM

    def x(ms: float) -> float:
        return _LEFT + (math.log10(ms) - lo_dec) / (hi_dec - lo_dec) * plot_w

    def y(acc: float) -> float:
        return _TOP + (y_hi - acc) / (y_hi - y_lo) * plot_h

    font = "Inter, ui-sans-serif, system-ui, -apple-system, 'Segoe UI', sans-serif"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_W} {_H}" width="{_W}" '
        f'height="{_H}" role="img" aria-labelledby="eff-title eff-desc" '
        f'font-family="{font}">',
        '<title id="eff-title">Accuracy against retrieval latency, per arm</title>',
        '<desc id="eff-desc">'
        + "; ".join(
            f"{r.arm}: accuracy {r.accuracy_mean:.3f}, retrieval p50 {_ms(r.retrieval_ms_p50)} ms"
            f"{', on the frontier' if r.on_frontier else ''}"
            for r in plotted
        )
        + ".</desc>",
        f'<text x="{_LEFT}" y="22" font-size="15" font-weight="600" fill="{MID}">'
        "Accuracy vs retrieval latency (post-hoc, descriptive)</text>",
        f'<text x="{_LEFT}" y="40" font-size="11.5" fill="{MID}">'
        "Mean of 3 runs, bars ±1 sd. Filled: on the accuracy-latency frontier. "
        "Latency on a log scale.</text>",
    ]
    steps = round((y_hi - y_lo) / 0.02)
    for i in range(steps + 1):
        acc = y_lo + i * 0.02
        parts.append(
            f'<line x1="{_LEFT}" x2="{_W - _RIGHT}" y1="{y(acc):.1f}" y2="{y(acc):.1f}" '
            f'stroke="{MID}" stroke-opacity="0.25" stroke-width="1"/>'
            f'<text x="{_LEFT - 8}" y="{y(acc) + 4:.1f}" font-size="11" text-anchor="end" '
            f'fill="{MID}">{acc:.2f}</text>'
        )
    for dec in range(lo_dec, hi_dec + 1):
        ms = 10.0**dec
        label = f"{ms:,.0f}" if dec >= 0 else f"{ms:g}"
        parts.append(
            f'<line x1="{x(ms):.1f}" x2="{x(ms):.1f}" y1="{_TOP}" y2="{_H - _BOTTOM}" '
            f'stroke="{MID}" stroke-opacity="0.15" stroke-width="1"/>'
            f'<text x="{x(ms):.1f}" y="{_H - _BOTTOM + 18}" font-size="11" text-anchor="middle" '
            f'fill="{MID}">{label}</text>'
        )
    parts += [
        f'<text x="{_LEFT + plot_w / 2:.1f}" y="{_H - 14}" font-size="12" text-anchor="middle" '
        f'fill="{MID}">retrieval p50, ms (log scale)</text>',
        f'<text transform="translate(16 {_TOP + plot_h / 2:.1f}) rotate(-90)" font-size="12" '
        f'text-anchor="middle" fill="{MID}">answer accuracy</text>',
    ]
    if ceiling is not None:
        cy = y(ceiling.accuracy_mean)
        parts.append(
            f'<line x1="{_LEFT}" x2="{_W - _RIGHT}" y1="{cy:.1f}" y2="{cy:.1f}" stroke="{MID}" '
            f'stroke-width="1" stroke-dasharray="2 4"/>'
            f'<text x="{_LEFT + 6}" y="{cy - 6:.1f}" font-size="11" fill="{MID}">'
            f"oracle ceiling {ceiling.accuracy_mean:.3f} (gold studies, no retrieval)</text>"
        )
    frontier = sorted(
        (r for r in plotted if r.on_frontier), key=lambda r: cast(float, r.retrieval_ms_p50)
    )
    if frontier:
        first = frontier[0]
        path = [f"M{x(cast(float, first.retrieval_ms_p50)):.1f},{y(first.accuracy_mean):.1f}"]
        for r in frontier[1:]:
            path.append(f"H{x(cast(float, r.retrieval_ms_p50)):.1f}V{y(r.accuracy_mean):.1f}")
        parts.append(
            f'<path d="{"".join(path)}" fill="none" stroke="{ULTRAMARINE}" stroke-width="1.5" '
            f'stroke-dasharray="5 4" stroke-opacity="0.8"/>'
        )
    for r in plotted:
        px, py = x(cast(float, r.retrieval_ms_p50)), y(r.accuracy_mean)
        y_top, y_bottom = y(r.accuracy_mean + r.accuracy_sd), y(r.accuracy_mean - r.accuracy_sd)
        fill = ULTRAMARINE if r.on_frontier else PARCHMENT
        dx, dy, anchor = _LABELS.get(r.arm, (9, 4, "start"))
        parts.append(
            f'<line x1="{px:.1f}" x2="{px:.1f}" y1="{y_top:.1f}" y2="{y_bottom:.1f}" '
            f'stroke="{ULTRAMARINE}" stroke-opacity="0.45" stroke-width="1.5"/>'
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5.5" fill="{fill}" stroke="{ULTRAMARINE}" '
            f'stroke-width="2"/>'
            f'<text x="{px + dx:.1f}" y="{py + dy:.1f}" font-size="12" font-weight="600" '
            f'text-anchor="{anchor}" fill="{MID}">{r.arm}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


# --- files ------------------------------------------------------------------------------------


def _load(path: Path) -> Mapping[str, object]:
    return _obj(json.loads(path.read_text(encoding="utf-8")))


def write_efficiency(results_dir: Path, svg_path: Path) -> Efficiency:
    analysis_path = results_dir / "analysis.json"
    markdown_path = results_dir / "ANALYSIS.md"
    analysis = dict(_load(analysis_path))
    efficiency = build_efficiency(
        _load(results_dir / "summary.json"), analysis, read_graph_build_cost(results_dir)
    )
    analysis["efficiency"] = asdict(efficiency)
    analysis_path.write_text(
        json.dumps(analysis, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    markdown = markdown_path.read_text(encoding="utf-8")
    before, _, _ = markdown.partition(SECTION_HEADING)
    markdown_path.write_text(
        before.rstrip("\n") + "\n\n" + render_markdown(efficiency), encoding="utf-8"
    )
    svg_path.parent.mkdir(parents=True, exist_ok=True)
    svg_path.write_text(render_svg(efficiency), encoding="utf-8")
    return efficiency


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--results-dir", type=Path, default=RESULTS_DIR)
    parser.add_argument("--svg", type=Path, default=SVG_PATH)
    args = parser.parse_args(argv)
    results_dir, svg = cast(Path, args.results_dir), cast(Path, args.svg)
    write_efficiency(results_dir, svg)
    print(f"wrote the efficiency key of {results_dir / 'analysis.json'}, ANALYSIS.md and {svg}")


if __name__ == "__main__":
    main()
