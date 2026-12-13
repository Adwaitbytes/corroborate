from pathlib import Path

import pytest

from corroborate_api.settings import Settings


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        web_origins=("http://localhost:3000",),
        rate_limit=5,
        rate_window_s=60,
        trust_proxy=False,
        retriever_factory="tests.fakes:unused",
        reader_factory="tests.fakes:unused",
        dataset_path=tmp_path / "missing.csv",
        parity_baseline=tmp_path / "missing.jsonl",
    )
