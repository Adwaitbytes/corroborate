"""Compare a replayed results directory with the committed one, field by field.

Latency is re-measured on every replay (retrieval runs again; only the reader's latency is read back
from the log), so latency fields are reported separately from everything else. Any other difference
is listed with the arm, run and question it comes from.

python scripts/compare_replay.py COMMITTED_RESULTS_DIR REPLAYED_RESULTS_DIR
"""

import json
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import cast

type Json = dict[str, Json] | list[Json] | str | int | float | bool | None

# Measured again on replay by design; `reader_cached` and `latency_source` say how a latency was obtained.
TIMING_FIELDS = frozenset({"latency_ms", "retrieval_latency_ms", "reader_cached", "latency_source"})


def flatten(value: Json, prefix: str = "") -> Iterator[tuple[str, Json]]:
    if isinstance(value, dict):
        for key, item in value.items():
            yield from flatten(item, f"{prefix}.{key}" if prefix else key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from flatten(item, f"{prefix}[{index}]")
    else:
        yield prefix, value


def is_timing(path: str) -> bool:
    return "latency_ms" in path


def summary_diff(committed: Path, replayed: Path) -> tuple[list[str], list[str]]:
    """(timing paths that differ, other paths that differ) between two summary.json files."""
    a = dict(flatten(cast(Json, json.loads(committed.read_text(encoding="utf-8")))))
    b = dict(flatten(cast(Json, json.loads(replayed.read_text(encoding="utf-8")))))
    changed = sorted(p for p in a.keys() | b.keys() if a.get(p) != b.get(p))
    return [p for p in changed if is_timing(p)], [p for p in changed if not is_timing(p)]


def read_run(path: Path) -> dict[str, dict[str, Json]]:
    rows: dict[str, dict[str, Json]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = cast(dict[str, Json], json.loads(line))
            rows[str(row["question_id"])] = row
    return rows


def run_diffs(committed: Path, replayed: Path) -> list[str]:
    """One line per (arm, run, question) whose non-timing fields differ, naming the fields."""
    lines: list[str] = []
    for path in sorted(committed.glob("*/run*.jsonl")):
        other = replayed / path.parent.name / path.name
        if not other.is_file():
            lines.append(f"{path.parent.name}/{path.name}: missing from the replay")
            continue
        a, b = read_run(path), read_run(other)
        for qid in sorted(a.keys() | b.keys(), key=lambda q: (len(q), q)):
            x, y = a.get(qid, {}), b.get(qid, {})
            fields = sorted(
                f for f in x.keys() | y.keys() if f not in TIMING_FIELDS and x.get(f) != y.get(f)
            )
            if fields:
                lines.append(f"{path.parent.name}/{path.name} question {qid}: {', '.join(fields)}")
    return lines


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    committed, replayed = Path(args[0]), Path(args[1])
    timing, other = summary_diff(committed / "summary.json", replayed / "summary.json")
    print(f"summary.json: {len(timing)} latency values differ (re-measured by design)")
    print(f"summary.json: {len(other)} other values differ")
    for path in other:
        print(f"  {path}")
    rows = run_diffs(committed, replayed)
    print(f"run files: {len(rows)} (arm, run, question) rows differ outside timing fields")
    for row in rows:
        print(f"  {row}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
