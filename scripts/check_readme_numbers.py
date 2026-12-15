"""Check that every number in README.md matches results/summary.json, analysis.json and audit.json.

Tables: every README table with a digit in its body must be byte-identical to a table this script
renders from the result files (`--print` writes them, to paste into the README). A numeric table
that matches none of them fails, so no hand-typed results table can slip in.

Prose: every decimal number outside tables and code must equal, at its printed precision, some
number stored in the two files. This is weaker than the table check (it proves the number was
reported, not which quantity it is), so headline numbers also appear in a checked table.

python scripts/check_readme_numbers.py [--print] [--readme README.md] [--results results]
"""

import argparse
import json
import math
import re
import sys
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from typing import cast

REPO_ROOT = Path(__file__).resolve().parents[1]
type Json = dict[str, Json] | list[Json] | str | int | float | bool | None

PRIMARY = "hydragraph"
# Post-hoc, exploratory arm (PREREGISTRATION.md, deviation 7); its own summary.json, outside the preregistered report.
EXPLORATORY = "hydradb_native"
BASELINE = "hybrid_rerank"
ROLES: dict[str, str] = {
    "oracle": "ceiling: gold studies given to the reader",
    "hybrid_rerank": "primary baseline",
    "bm25": "baseline",
    "hybrid": "baseline",
    "dense": "baseline",
    "hipporag2": "graph baseline (reimplemented)",
    "hydragraph": "**ours**: HydraDB + SelfGraph",
    "closed_book": "floor: no retrieval",
}
ABLATIONS: dict[str, str] = {
    "hydragraph_traversal_off": "no synonym hop or three-way finding intersection, so no tally",
    "hydragraph_aggregation_off": "no graph tally note",
    "hydragraph_vector_seed_off": "lexical-only entity matching, no dense fill",
    "hydragraph_abstention_off": "no abstention note",
    "hydragraph_memory": "same algorithm on an in-memory store instead of HydraDB",
}
TRUST_ARMS = (
    "oracle",
    "hybrid_rerank",
    "bm25",
    "hipporag2",
    "hydragraph",
    "hydragraph_memory",
    "closed_book",
)
ERROR_TYPES = (
    "parse failure",
    "false abstention",
    "missed abstention",
    "direction flip",
    "no difference vs uncertain",
    "missed effect",
    "spurious effect",
)
_DECIMAL = re.compile(r"(?<![\w.])([-+\u2212]?)(\d+\.\d+)(%?)(?![\w]|\.\d)")
_CODE_SPAN = re.compile(r"`[^`]*`")
# Link targets and bare URLs carry ids, not results, so they are ignored when deciding whether a table is numeric.
_LINK_TARGET = re.compile(r"\]\([^)]*\)|https?://\S+")


# --- typed access to the result files --------------------------------------------------------


def obj(value: Json) -> dict[str, Json]:
    if not isinstance(value, dict):
        raise TypeError(f"expected an object, got {type(value).__name__}")
    return value


def seq(value: Json) -> list[Json]:
    if not isinstance(value, list):
        raise TypeError(f"expected a list, got {type(value).__name__}")
    return value


def num(value: Json) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError(f"expected a number, got {value!r}")
    return float(value)


def opt_num(value: Json) -> float | None:
    return None if value is None else num(value)


def text(value: Json) -> str:
    if not isinstance(value, str):
        raise TypeError(f"expected a string, got {value!r}")
    return value


def load(path: Path) -> dict[str, Json]:
    return obj(cast(Json, json.loads(path.read_text(encoding="utf-8"))))


# --- formatting, shared with the README ------------------------------------------------------


def f3(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def signed(value: float) -> str:
    return f"{value:+.3f}"


def interval(values: Json) -> str:
    low, high = (num(v) for v in seq(values))
    return f"[{low:+.3f}, {high:+.3f}]"


def mean_sd(stat: Json) -> str:
    s = obj(stat)
    mean, sd = opt_num(s["mean"]), opt_num(s["sd"])
    return "n/a" if mean is None or sd is None else f"{mean:.3f} ± {sd:.3f}"


def stat_mean(stat: Json) -> float | None:
    return opt_num(obj(stat)["mean"])


def ms(value: Json) -> str:
    v = opt_num(value)
    return "n/a" if v is None else f"{v:,.0f}"


def table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


# --- the README tables -----------------------------------------------------------------------


def results_table(summary: dict[str, Json], analysis: dict[str, Json]) -> str:
    arms = obj(summary["arms"])
    rows: list[list[str]] = []
    for arm, role in ROLES.items():
        a = obj(arms[arm])
        latency = obj(a["latency_ms"])
        cost = stat_mean(a["cost_per_question"])
        rows.append(
            [
                f"`{arm}`",
                role,
                mean_sd(a["accuracy"]),
                f3(stat_mean(a["macro_f1"])),
                f3(stat_mean(a["study_recall"])),
                "n/a" if cost is None else f"{cost:.4f}",
                ms(latency["p50"]),
                ms(latency["p95"]),
            ]
        )
    return table(
        (
            "arm",
            "role",
            "accuracy (mean ± sd, 3 runs)",
            "macro-F1",
            "study recall",
            "$ / question",
            "p50 ms",
            "p95 ms",
        ),
        rows,
    )


def tests_table(summary: dict[str, Json], analysis: dict[str, Json]) -> str:
    arms = obj(summary["arms"])
    rows: list[list[str]] = []
    names = {"all": "H1 (primary)", "multi-study": "H2", "single-study": "H2"}
    for raw in seq(summary["comparisons"]):
        c = obj(raw)
        if text(c["arm"]) != PRIMARY:
            continue
        holm = opt_num(c["p_holm"])
        rows.append(
            [
                names[text(c["subset"])],
                f"accuracy, {text(c['subset'])}, run 1",
                str(int(num(c["n"]))),
                f3(num(c["accuracy_arm"])),
                f3(num(c["accuracy_baseline"])),
                signed(num(c["delta"])),
                interval([c["ci_low"], c["ci_high"]]),
                f"{int(num(c['mcnemar_b']))} / {int(num(c['mcnemar_c']))}",
                f"{num(c['p_value']):.3f}",
                "n/a" if holm is None else f"{holm:.3f}",
            ]
        )
    first = next(
        obj(c)
        for c in seq(summary["comparisons"])
        if text(obj(c)["arm"]) == PRIMARY and text(obj(c)["subset"]) == "all"
    )
    rows.append(
        [
            "H3",
            "study recall, all",
            str(int(num(first["n"]))),
            f3(stat_mean(obj(arms[PRIMARY])["study_recall"])),
            f3(stat_mean(obj(arms[BASELINE])["study_recall"])),
            signed(num(first["recall_delta"])),
            interval([first["recall_ci_low"], first["recall_ci_high"]]),
            "n/a",
            "n/a",
            "n/a",
        ]
    )
    pooled = obj(analysis["primary_vs_baseline"])
    rows.append(
        [
            "exploratory",
            "accuracy, all, mean of 3 runs",
            str(int(num(pooled["n"]))),
            f3(num(pooled["accuracy_arm"])),
            f3(num(pooled["accuracy_baseline"])),
            signed(num(pooled["delta_mean_runs"])),
            interval(pooled["ci_mean_runs"]),
            "n/a",
            "n/a",
            "n/a",
        ]
    )
    return table(
        (
            "test",
            "measure, subset",
            "n",
            PRIMARY,
            BASELINE,
            "Δ",
            "95% CI",
            "b / c",
            "McNemar p",
            "Holm p",
        ),
        rows,
    )


def ablations_table(summary: dict[str, Json], analysis: dict[str, Json]) -> str:
    arms = obj(summary["arms"])
    by_arm = {text(obj(p)["arm"]): obj(p) for p in seq(analysis["ablations"])}
    rows: list[list[str]] = []
    for arm, change in ABLATIONS.items():
        p = by_arm[arm]
        rows.append(
            [
                f"`{arm}`",
                change,
                mean_sd(obj(arms[arm])["accuracy"]),
                f3(stat_mean(obj(arms[arm])["study_recall"])),
                signed(num(p["delta_run1"])),
                interval(p["ci_run1"]),
                f"{num(p['p_value']):.3f}",
                f3(opt_num(p["p_holm"])),
            ]
        )
    return table(
        (
            "ablation",
            "what changes",
            "accuracy (mean ± sd)",
            "study recall",
            f"Δ vs {PRIMARY}, run 1",
            "95% CI",
            "McNemar p",
            "Holm p",
        ),
        rows,
    )


def headroom_table(summary: dict[str, Json], analysis: dict[str, Json]) -> str:
    h = obj(analysis["headroom"])
    rows: list[list[str]] = []
    for key in (
        "oracle_minus_best_baseline",
        "oracle_minus_primary",
        "best_baseline_minus_closed_book",
    ):
        p = obj(h[key])
        rows.append(
            [
                f"`{text(p['arm'])}` minus `{text(p['baseline'])}`",
                signed(num(p["delta_run1"])),
                interval(p["ci_run1"]),
                signed(num(p["delta_mean_runs"])),
                interval(p["ci_mean_runs"]),
            ]
        )
    return table(
        ("comparison", "Δ accuracy, run 1", "95% CI", "Δ accuracy, mean of 3 runs", "95% CI"),
        rows,
    )


def taxonomy_table(summary: dict[str, Json], analysis: dict[str, Json]) -> str:
    t = obj(analysis["taxonomy"])
    errors = obj(t["loser_errors"])
    flags = obj(t["flags"])
    primary_lost, baseline_lost = obj(errors[BASELINE]), obj(errors[PRIMARY])
    rows = [
        [error, str(int(num(primary_lost[error]))), str(int(num(baseline_lost[error])))]
        for error in ERROR_TYPES
    ]
    rows.append(
        [
            "**total discordant pairs**",
            str(int(num(t["baseline_wins"]))),
            str(int(num(t["primary_wins"]))),
        ]
    )
    for flag in (
        "graph tally contradicts gold",
        "abstention note shown",
        "loser missing a relevant study",
    ):
        rows.append(
            [
                f"*factor:* {flag}",
                str(int(num(obj(flags[BASELINE])[flag]))),
                str(int(num(obj(flags[PRIMARY])[flag]))),
            ]
        )
    return table(
        (
            "error of the arm that got it wrong (run 1)",
            f"{PRIMARY} wrong, {BASELINE} right",
            f"{BASELINE} wrong, {PRIMARY} right",
        ),
        rows,
    )


def tally_table(summary: dict[str, Json], analysis: dict[str, Json]) -> str:
    t = obj(analysis["tally"])
    with_tally = int(num(t["with_tally"]))
    p = obj(t["primary_vs_aggregation_off_with_tally"])
    rows = [
        [
            "questions where the graph found an exact finding match and showed a tally",
            f"{with_tally} of {int(num(t['questions']))}",
        ],
        [
            "tally's plurality label equals gold",
            f"{int(num(t['tally_agrees_with_gold']))} of {with_tally}",
        ],
        [
            "reader's run-1 label equals the tally's label",
            f"{int(num(t['reader_matches_tally']))} of {with_tally}",
        ],
        ["share of tallied studies that are relevant", f3(opt_num(t["tally_study_precision"]))],
        [
            "share of relevant studies that appear in the tally",
            f3(opt_num(t["tally_study_recall"])),
        ],
        [
            f"accuracy on these questions, {PRIMARY} vs aggregation off (mean of 3 runs)",
            f"{f3(num(p['accuracy_arm']))} vs {f3(num(p['accuracy_baseline']))}",
        ],
        [
            "Δ, mean of 3 runs (95% CI)",
            f"{signed(num(p['delta_mean_runs']))} {interval(p['ci_mean_runs'])}",
        ],
    ]
    return table(("graph tally (post hoc)", "value"), rows)


def trust_table(summary: dict[str, Json], analysis: dict[str, Json]) -> str:
    by_arm = {text(obj(r)["arm"]): obj(r) for r in seq(analysis["trust"])}
    rows: list[list[str]] = []
    for arm in TRUST_ARMS:
        r = by_arm[arm]
        rows.append(
            [
                f"`{arm}`",
                f3(opt_num(r["citation_precision"])),
                f3(num(r["citation_recall"])),
                f3(opt_num(r["insufficient_precision"])),
                f3(opt_num(r["insufficient_recall"])),
                f3(num(r["parse_rate"])),
                f"{ms(r['retrieval_ms_p50'])} / {ms(r['retrieval_ms_p95'])}",
                f"{ms(r['reader_ms_p50'])} / {ms(r['reader_ms_p95'])}",
            ]
        )
    return table(
        (
            "arm",
            "citation P",
            "citation R",
            "insufficient-data P",
            "insufficient-data R",
            "parse ok",
            "retrieval p50 / p95 ms",
            "reader p50 / p95 ms",
        ),
        rows,
    )


def efficiency_table(summary: dict[str, Json], analysis: dict[str, Json]) -> str:
    rows: list[list[str]] = []
    for r in (obj(r) for r in seq(obj(analysis["efficiency"])["arms"])):
        p50 = opt_num(r["retrieval_ms_p50"])
        frontier = r["on_frontier"]
        rows.append(
            [
                f"`{text(r['arm'])}`",
                f"{num(r['accuracy_mean']):.3f} ± {num(r['accuracy_sd']):.3f}",
                "not measured" if p50 is None else f"{p50:,.1f}",
                f"{num(r['cost_per_question_usd']):.4f}",
                f"not ranked ({text(r['role'])})"
                if frontier is None
                else ("yes" if frontier else "no"),
            ]
        )
    return table(
        (
            "arm",
            "accuracy, mean ± sd of 3 runs",
            "retrieval p50 ms",
            "online $/question",
            "on accuracy-latency frontier",
        ),
        rows,
    )


TABLES: tuple[Callable[[dict[str, Json], dict[str, Json]], str], ...] = (
    results_table,
    tests_table,
    ablations_table,
    headroom_table,
    taxonomy_table,
    tally_table,
    trust_table,
    efficiency_table,
)


def audit_table(audit: dict[str, Json]) -> str:
    """The post-hoc as_of and provenance audit (results/audit.json, written by bench.audit)."""
    t, p = obj(audit["temporal"]), obj(audit["provenance"])

    def count(value: Json) -> str:
        return f"{round(num(value)):,}"

    return table(
        ("audit check (post-hoc, descriptive)", "result"),
        [
            [
                "as_of checks (questions × cutoffs)",
                f"{count(t['checks'])} ({count(t['questions'])} questions)",
            ],
            ["studies returned dated after as_of (leaks)", count(t["leaks"])],
            ["studies dated on or before as_of but dropped", count(t["wrongly_dropped"])],
            [
                "abstentions without a model call",
                f"{count(t['abstentions_without_model_call'])} / {count(t['abstentions'])}",
            ],
            [
                "reader called with no study left, or skipped with one",
                count(t["abstention_mismatches"]),
            ],
            ["undated studies retrieved", count(t["undated_retrieved"])],
            [
                "finding quotes verbatim in their chunk, up to case and whitespace",
                f"{count(p['verbatim_case_whitespace'])} / {count(p['findings'])}",
            ],
            [
                "findings whose study or chunk is not in the dataset",
                count(num(p["unknown_study"]) + num(p["unknown_chunk"])),
            ],
            [
                "graph edges not resolving to a loaded node",
                f"{count(p['unresolved_edges'])} of {count(p['graph_edges'])}",
            ],
        ],
    )


def exploratory_table(native: dict[str, Json]) -> str:
    """The post-hoc, exploratory arm (results/hydradb_native/summary.json, written by bench.exploratory)."""
    rows: list[list[str]] = []
    for row in (obj(r) for r in seq(native["rows"])):
        a = obj(row["summary"])
        cost = stat_mean(a["cost_per_question"])
        rows.append(
            [
                f"`{text(row['arm'])}`",
                mean_sd(a["accuracy"]),
                f3(stat_mean(a["study_recall"])),
                "n/a" if cost is None else f"{cost:.4f}",
                f"{num(row['retrieval_p50_ms']):,.1f}",
            ]
        )
    for c in (obj(c) for c in seq(native["comparisons"])):
        rows.append(
            [
                f"`{text(c['arm'])}` vs `{text(c['baseline'])}`, run 1",
                f"{signed(num(c['delta']))} {interval([c['ci_low'], c['ci_high']])}",
                f"b / c {round(num(c['mcnemar_b']))} / {round(num(c['mcnemar_c']))}",
                f"McNemar p {num(c['p_value']):.3f}",
                "",
            ]
        )
    return table(
        (
            "exploratory, post-hoc (not preregistered)",
            "accuracy (mean ± sd, 3 runs) / Δ and 95% CI",
            "study recall",
            "$ / question",
            "retrieval p50 ms",
        ),
        rows,
    )


# --- checking --------------------------------------------------------------------------------


def numbers(value: Json) -> Iterator[float]:
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return
    if isinstance(value, int | float):
        yield float(value)
    elif isinstance(value, list):
        for item in value:
            yield from numbers(item)
    else:
        for item in value.values():
            yield from numbers(item)


def split_readme(readme: str) -> tuple[list[str], list[str]]:
    """Markdown tables, and prose lines with code removed."""
    tables: list[str] = []
    prose: list[str] = []
    current: list[str] = []
    fenced = False
    for line in readme.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        if line.startswith("|"):
            current.append(line)
            continue
        if current:
            tables.append("\n".join(current))
            current = []
        prose.append(_CODE_SPAN.sub("", line))
    if current:
        tables.append("\n".join(current))
    return tables, prose


def matches_reported(token: str, reported: Sequence[float]) -> bool:
    match = _DECIMAL.fullmatch(token)
    if match is None:
        raise ValueError(f"not a decimal number: {token!r}")
    sign, digits, percent = match.groups()
    value = float(digits) * (-1.0 if sign in ("-", "\u2212") else 1.0)
    places = len(digits.split(".")[1])
    if percent:
        value, places = value / 100.0, places + 2
    tolerance = 0.5 * 10.0**-places + 1e-9
    return any(math.isclose(value, r, abs_tol=tolerance) for r in reported)


def check(
    readme: str,
    summary: dict[str, Json],
    analysis: dict[str, Json],
    audit: dict[str, Json] | None = None,
    exploratory: dict[str, Json] | None = None,
) -> list[str]:
    expected = {render(summary, analysis) for render in TABLES}
    if audit is not None:
        expected.add(audit_table(audit))
    if exploratory is not None:
        expected.add(exploratory_table(exploratory))
    headers = {e.splitlines()[0]: e for e in expected}
    tables, prose = split_readme(readme)
    problems: list[str] = []
    seen: set[str] = set()
    for found in tables:
        header = found.splitlines()[0]
        body = "\n".join(found.splitlines()[2:])
        if header in headers:
            seen.add(header)
            if found != headers[header]:
                problems.append(f"table '{header[:60]}' differs from the result files")
        elif re.search(r"\d", _LINK_TARGET.sub("", _CODE_SPAN.sub("", body))):
            problems.append(f"numeric table '{header[:60]}' is not generated by this script")
    reported = sorted(
        set(numbers(summary))
        | set(numbers(analysis))
        | set(numbers(audit or {}))
        | set(numbers(exploratory or {}))
    )
    for line in prose:
        for match in _DECIMAL.finditer(line):
            if not matches_reported(match.group(0), reported):
                problems.append(
                    f"prose number {match.group(0)!r} matches no reported value: {line.strip()[:80]}"
                )
    for header in headers.keys() - seen:
        problems.append(f"README is missing the table '{header[:60]}'")
    return problems


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--readme", type=Path, default=REPO_ROOT / "README.md")
    parser.add_argument("--results", type=Path, default=REPO_ROOT / "results")
    parser.add_argument("--print", action="store_true", help="print the generated tables and exit")
    args = parser.parse_args(argv)
    results = cast(Path, args.results)
    summary = load(results / "summary.json")
    analysis = load(results / "analysis.json")
    audit = load(results / "audit.json")
    native_path = results / EXPLORATORY / "summary.json"
    exploratory = load(native_path) if native_path.is_file() else None
    if cast(bool, args.print):
        rendered = [render(summary, analysis) for render in TABLES]
        extra = [] if exploratory is None else [exploratory_table(exploratory)]
        print("\n\n".join([*rendered, audit_table(audit), *extra]))
        return 0
    readme = cast(Path, args.readme)
    if not readme.is_file():
        print(f"FAIL {readme} does not exist", file=sys.stderr)
        return 1
    problems = check(readme.read_text(encoding="utf-8"), summary, analysis, audit, exploratory)
    for problem in problems:
        print(f"FAIL {problem}", file=sys.stderr)
    if problems:
        return 1
    print(
        f"{readme.name}: every table and decimal number matches {results.name}/summary.json, analysis.json and audit.json"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
