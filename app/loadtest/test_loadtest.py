import pytest

from loadtest import Outcome, percentile, summarize


def test_percentile_nearest_rank() -> None:
    values = [float(v) for v in range(1, 101)]
    assert percentile(values, 50) == 50
    assert percentile(values, 95) == 95
    assert percentile(values, 99) == 99
    assert percentile([7.0], 99) == 7.0
    with pytest.raises(ValueError):
        percentile([], 50)


def test_summarize_separates_errors_from_latency() -> None:
    outcomes = [
        Outcome(100.0, 200, None),
        Outcome(300.0, 200, None),
        Outcome(5.0, 429, None),
        Outcome(30000.0, None, "ReadTimeout"),
    ]
    report = summarize(outcomes, target="t", concurrency=2, duration_s=2.0)
    assert report["ok"] == 2
    assert report["errors"] == 2
    assert report["error_breakdown"] == {"ReadTimeout": 1, "http_429": 1}
    assert report["latency_ms_successful"] == {
        "p50": 100.0, "p95": 300.0, "p99": 300.0, "mean": 200.0, "max": 300.0,
    }
    assert report["throughput_rps"] == 2.0
