from pathlib import Path

import pytest
from check_readme_numbers import (
    REPO_ROOT,
    TABLES,
    Json,
    check,
    load,
    main,
    matches_reported,
    split_readme,
)

RESULTS = REPO_ROOT / "results"
MINUS = chr(0x2212)  # typographic minus, as in hand-written prose


@pytest.fixture(scope="module")
def files() -> tuple[dict[str, Json], dict[str, Json]]:
    return load(RESULTS / "summary.json"), load(RESULTS / "analysis.json")


def _readme(files: tuple[dict[str, Json], dict[str, Json]], prose: str = "") -> str:
    summary, analysis = files
    tables = "\n\n".join(render(summary, analysis) for render in TABLES)
    return f"# Title\n\n{prose}\n\n{tables}\n"


def test_generated_tables_pass(files: tuple[dict[str, Json], dict[str, Json]]) -> None:
    assert check(_readme(files), *files) == []


def test_edited_table_number_fails(files: tuple[dict[str, Json], dict[str, Json]]) -> None:
    readme = _readme(files).replace("0.567 ± 0.007", "0.597 ± 0.007", 1)
    problems = check(readme, *files)
    assert len(problems) == 1 and "differs" in problems[0]


def test_hand_written_numeric_table_fails(files: tuple[dict[str, Json], dict[str, Json]]) -> None:
    readme = _readme(files) + "\n| arm | accuracy |\n|---|---|\n| ours | 0.9 |\n"
    assert any("not generated" in p for p in check(readme, *files))


def test_missing_table_fails(files: tuple[dict[str, Json], dict[str, Json]]) -> None:
    summary, analysis = files
    readme = TABLES[0](summary, analysis)
    assert any("missing" in p for p in check(readme, *files))


def test_text_only_table_is_allowed(files: tuple[dict[str, Json], dict[str, Json]]) -> None:
    readme = _readme(files) + "\n| feature | vector index |\n|---|---|\n| graph paths | no |\n"
    assert check(readme, *files) == []


def test_prose_numbers_must_be_reported(files: tuple[dict[str, Json], dict[str, Json]]) -> None:
    good = f"Accuracy 0.567 vs 0.609, Δ {MINUS}0.032, CI [-0.076, +0.012], p = 0.16."
    assert check(_readme(files, good), *files) == []
    bad = "Our system reached 0.912 accuracy."
    problems = check(_readme(files, bad), *files)
    assert len(problems) == 1 and "0.912" in problems[0]


def test_code_versions_and_units_are_not_numbers(
    files: tuple[dict[str, Json], dict[str, Json]],
) -> None:
    prose = (
        "Runs on `hydradb:0.5.0` with Qwen3-Embedding-0.6B and HydraDB 0.5.0.\n```\nx = 0.123\n```"
    )
    assert check(_readme(files, prose), *files) == []


def test_matches_reported_respects_precision_and_percent() -> None:
    assert matches_reported("0.57", [0.5667])
    assert not matches_reported("0.567", [0.5675001])
    assert matches_reported("-0.032", [-0.0317])
    assert matches_reported(f"{MINUS}0.032", [-0.0317])
    assert matches_reported("46.8%", [0.4683])


def test_split_readme_separates_tables_from_prose() -> None:
    tables, prose = split_readme("a `0.1`\n| x |\n|---|\n| 1 |\nb\n")
    assert tables == ["| x |\n|---|\n| 1 |"]
    assert prose == ["a ", "b"]


def test_main_reports_failure(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    readme = tmp_path / "README.md"
    readme.write_text("Accuracy was 0.999.\n")
    assert main(["--readme", str(readme), "--results", str(RESULTS)]) == 1
    assert "0.999" in capsys.readouterr().err


def test_main_fails_cleanly_without_readme(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["--readme", str(tmp_path / "missing.md"), "--results", str(RESULTS)]) == 1
    assert "does not exist" in capsys.readouterr().err


def test_digits_in_links_and_code_do_not_make_a_table_numeric(
    files: tuple[dict[str, Json], dict[str, Json]],
) -> None:
    links = "\n| ask | where |\n|---|---|\n| OSS | [issue A](https://x.test/1597), `make eval` |\n"
    assert check(_readme(files) + links, *files) == []
    assert check(_readme(files) + links.replace("issue A", "issue 1597"), *files) != []
