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
