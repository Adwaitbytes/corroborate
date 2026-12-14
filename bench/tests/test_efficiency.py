import json
from pathlib import Path

import pytest

from bench.efficiency import (
    Point,
    build_efficiency,
    pareto_frontier,
    render_markdown,
    render_svg,
    write_efficiency,
)


def test_frontier_keeps_points_no_other_point_dominates() -> None:
    points = [
        Point("fast", accuracy=0.58, latency_ms=0.4),
        Point("slow_best", accuracy=0.61, latency_ms=1749.0),
        Point("dominated", accuracy=0.57, latency_ms=64.0),
        Point("middle", accuracy=0.59, latency_ms=0.5),
    ]
    assert pareto_frontier(points) == {"fast", "slow_best", "middle"}


def test_frontier_drops_a_point_beaten_on_both_axes() -> None:
    points = [Point("a", accuracy=0.6, latency_ms=1.0), Point("b", accuracy=0.5, latency_ms=2.0)]
    assert pareto_frontier(points) == {"a"}


def test_frontier_drops_a_point_tied_on_one_axis_and_worse_on_the_other() -> None:
    same_accuracy = [
        Point("a", accuracy=0.6, latency_ms=1.0),
        Point("b", accuracy=0.6, latency_ms=2.0),
    ]
    assert pareto_frontier(same_accuracy) == {"a"}
    same_latency = [
        Point("a", accuracy=0.6, latency_ms=1.0),
        Point("b", accuracy=0.5, latency_ms=1.0),
    ]
    assert pareto_frontier(same_latency) == {"a"}


def test_frontier_keeps_exact_duplicates() -> None:
    points = [Point("a", accuracy=0.6, latency_ms=1.0), Point("b", accuracy=0.6, latency_ms=1.0)]
    assert pareto_frontier(points) == {"a", "b"}


def test_frontier_of_nothing_is_empty() -> None:
    assert pareto_frontier([]) == set()


def _arm(accuracy: float, sd: float, cost: float) -> dict[str, object]:
    return {
        "accuracy": {"mean": accuracy, "sd": sd, "n_runs": 3},
        "cost_per_question": {"mean": cost, "sd": 0.0, "n_runs": 3},
    }


def _files() -> tuple[dict[str, object], dict[str, object]]:
    arms = {
        "bm25": _arm(0.59, 0.01, 0.002),
        "hybrid_rerank": _arm(0.61, 0.01, 0.002),
        "hydragraph": _arm(0.57, 0.01, 0.0021),
        "oracle": _arm(0.62, 0.01, 0.001),
        "closed_book": _arm(0.38, 0.01, 0.0004),
    }
    latency = {"bm25": 0.5, "hybrid_rerank": 1749.0, "hydragraph": 64.0, "oracle": 0.0}
    trust: list[dict[str, object]] = [
        {"arm": arm, "retrieval_ms_p50": ms, "retrieval_ms_n": 284} for arm, ms in latency.items()
    ]
    return {"arms": arms}, {"trust": trust}


def test_build_marks_the_frontier_among_retrieval_arms_only() -> None:
    summary, analysis = _files()
    rows = {r.arm: r for r in build_efficiency(summary, analysis, graph_build_cost_usd=1.5).arms}
    assert rows["bm25"].on_frontier is True
    assert rows["hybrid_rerank"].on_frontier is True
    assert rows["hydragraph"].on_frontier is False
    # The ceiling and the floor are references, not retrieval choices, so they are not ranked.
    assert rows["oracle"].on_frontier is None
    assert rows["closed_book"].on_frontier is None


def test_build_reports_missing_latency_as_not_measured() -> None:
    summary, analysis = _files()
    rows = {r.arm: r for r in build_efficiency(summary, analysis, graph_build_cost_usd=None).arms}
    assert rows["closed_book"].retrieval_ms_p50 is None
    assert "not measured" in render_markdown(build_efficiency(summary, analysis, None))


def test_build_carries_accuracy_and_cost_from_the_summary() -> None:
    summary, analysis = _files()
    row = next(r for r in build_efficiency(summary, analysis, 1.5).arms if r.arm == "hydragraph")
    assert (row.accuracy_mean, row.accuracy_sd, row.cost_per_question_usd) == (0.57, 0.01, 0.0021)
    assert row.retrieval_ms_p50 == 64.0


def test_svg_labels_every_plotted_arm_and_has_a_title() -> None:
    summary, analysis = _files()
    svg = render_svg(build_efficiency(summary, analysis, 1.5))
    assert svg.startswith("<svg")
    assert "<title" in svg
    for arm in ("bm25", "hybrid_rerank", "hydragraph"):
        assert f">{arm}<" in svg
    assert "#1E3BD6" in svg


def test_write_adds_one_key_and_one_section_idempotently(tmp_path: Path) -> None:
    summary, analysis = _files()
    (tmp_path / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    (tmp_path / "analysis.json").write_text(json.dumps(analysis), encoding="utf-8")
    (tmp_path / "ANALYSIS.md").write_text("# Analysis\n\nbody\n", encoding="utf-8")
    svg = tmp_path / "efficiency.svg"
    write_efficiency(tmp_path, svg)
    first = [(tmp_path / n).read_bytes() for n in ("analysis.json", "ANALYSIS.md")] + [
        svg.read_bytes()
    ]
    write_efficiency(tmp_path, svg)
    second = [(tmp_path / n).read_bytes() for n in ("analysis.json", "ANALYSIS.md")] + [
        svg.read_bytes()
    ]
    assert first == second
    written = json.loads((tmp_path / "analysis.json").read_text(encoding="utf-8"))
    assert set(written) == {"trust", "efficiency"}
    markdown = (tmp_path / "ANALYSIS.md").read_text(encoding="utf-8")
    assert markdown.startswith("# Analysis\n\nbody\n")
    assert markdown.count("post-hoc, descriptive") >= 1


def test_write_fails_without_the_result_files(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        write_efficiency(tmp_path, tmp_path / "efficiency.svg")
