import json
from pathlib import Path

import pytest
from compare_replay import main, run_diffs, summary_diff


def _write(root: Path, summary: dict[str, object], rows: list[dict[str, object]]) -> None:
    (root / "bm25").mkdir(parents=True)
    (root / "summary.json").write_text(json.dumps(summary))
    (root / "bm25" / "run1.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


def _row(qid: str, label: str, latency: float) -> dict[str, object]:
    return {
        "question_id": qid,
        "label": label,
        "latency_ms": latency,
        "retrieval_latency_ms": latency / 2,
        "reader_cached": latency > 1,
        "latency_source": "live",
    }


def test_timing_is_separated_from_real_differences(tmp_path: Path) -> None:
    committed, replayed = tmp_path / "a", tmp_path / "b"
    _write(
        committed,
        {"arms": {"bm25": {"accuracy": 0.5, "latency_ms": {"p50": 10.0}}}},
        [_row("1", "higher", 1.0), _row("2", "lower", 1.0)],
    )
    _write(
        replayed,
        {"arms": {"bm25": {"accuracy": 0.6, "latency_ms": {"p50": 12.0}}}},
        [_row("1", "higher", 5.0), _row("2", "higher", 1.0)],
    )
    timing, other = summary_diff(committed / "summary.json", replayed / "summary.json")
    assert timing == ["arms.bm25.latency_ms.p50"]
    assert other == ["arms.bm25.accuracy"]
    assert run_diffs(committed, replayed) == ["bm25/run1.jsonl question 2: label"]


def test_main_reports_missing_replay_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    committed, replayed = tmp_path / "a", tmp_path / "b"
    _write(committed, {}, [_row("1", "higher", 1.0)])
    replayed.mkdir()
    (replayed / "summary.json").write_text("{}")
    assert main([str(committed), str(replayed)]) == 0
    assert "bm25/run1.jsonl: missing from the replay" in capsys.readouterr().out
    assert main([str(committed)]) == 2
