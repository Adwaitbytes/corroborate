from check_readme_numbers import REPO_ROOT, TABLES, Json, audit_table, check, load

RESULTS = REPO_ROOT / "results"


def _files() -> tuple[dict[str, Json], dict[str, Json], dict[str, Json]]:
    return (
        load(RESULTS / "summary.json"),
        load(RESULTS / "analysis.json"),
        load(RESULTS / "audit.json"),
    )


def _readme(prose: str = "", *, audit_row: str | None = None) -> str:
    summary, analysis, audit = _files()
    tables = [render(summary, analysis) for render in TABLES]
    rendered = audit_table(audit)
    if audit_row is not None:
        rendered = rendered.replace("| studies returned dated after as_of (leaks) | 0 |", audit_row)
    return "# Title\n\n" + prose + "\n\n" + "\n\n".join([*tables, rendered]) + "\n"


def test_generated_audit_table_passes() -> None:
    assert check(_readme(), *_files()) == []


def test_edited_audit_number_fails() -> None:
    problems = check(
        _readme(audit_row="| studies returned dated after as_of (leaks) | 1 |"), *_files()
    )
    assert any("differs" in p for p in problems)


def test_missing_audit_table_fails() -> None:
    summary, analysis, audit = _files()
    readme = "\n\n".join(render(summary, analysis) for render in TABLES)
    assert any("missing" in p for p in check(readme, summary, analysis, audit))


def test_audit_table_reads_the_audit_file() -> None:
    rendered = audit_table(load(RESULTS / "audit.json"))
    assert "| studies returned dated after as_of (leaks) | 0 |" in rendered
    assert "4,606 / 4,606" in rendered


def test_exploratory_table_is_required_and_checked() -> None:
    from check_readme_numbers import exploratory_table

    summary = load(REPO_ROOT / "results" / "summary.json")
    analysis = load(REPO_ROOT / "results" / "analysis.json")
    comparison: Json = {
        "arm": "hydradb_native",
        "baseline": "hybrid_rerank",
        "delta": -0.05,
        "ci_low": -0.1,
        "ci_high": 0.0,
        "mcnemar_b": 3,
        "mcnemar_c": 17,
        "p_value": 0.0026,
    }
    stat: Json = {"mean": 0.5, "sd": 0.01, "n_runs": 3}
    row: Json = {
        "arm": "hydradb_native",
        "retrieval_p50_ms": 41.25,
        "summary": {"accuracy": stat, "study_recall": stat, "cost_per_question": stat},
    }
    native: dict[str, Json] = {"rows": [row], "comparisons": [comparison]}
    rendered = exploratory_table(native)
    assert "| `hydradb_native` | 0.500 ± 0.010 | 0.500 | 0.5000 | 41.2 |" in rendered
    assert "-0.050 [-0.100, +0.000]" in rendered
    base = "\n\n".join(render(summary, analysis) for render in TABLES)
    missing = check(base, summary, analysis, None, native)
    assert any("missing the table '| exploratory" in p for p in missing)
    present = check(base + "\n\n" + rendered + "\n", summary, analysis, None, native)
    assert not any("exploratory" in p for p in present)
