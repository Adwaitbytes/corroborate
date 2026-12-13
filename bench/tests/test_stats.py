import math

import pytest

from bench.stats import (
    cluster_bootstrap_ci,
    exact_mcnemar,
    holm_adjust,
    mean_sd,
    paired_bootstrap_ci,
)


def test_mcnemar_no_discordant_pairs_is_p_one() -> None:
    result = exact_mcnemar([True, False, True], [True, False, True])
    assert result.b == 0 and result.c == 0
    assert result.p_value == 1.0


def test_mcnemar_matches_binomial_reference() -> None:
    # 10 pairs where only system A is right, 2 where only B is right.
    a = [True] * 10 + [False] * 2 + [True] * 5
    b = [False] * 10 + [True] * 2 + [True] * 5
    result = exact_mcnemar(a, b)
    assert (result.b, result.c) == (10, 2)
    # Two-sided exact binomial test with n=12, k=2, p=0.5.
    expected = 2 * sum(math.comb(12, k) for k in range(3)) / 2**12
    assert result.p_value == pytest.approx(expected)


def test_mcnemar_rejects_mismatched_lengths() -> None:
    with pytest.raises(ValueError):
        exact_mcnemar([True], [True, False])


def test_bootstrap_ci_contains_observed_delta_and_is_deterministic() -> None:
    a = [1.0] * 60 + [0.0] * 40
    b = [1.0] * 45 + [0.0] * 55
    first = paired_bootstrap_ci(a, b, resamples=2000, seed=7)
    second = paired_bootstrap_ci(a, b, resamples=2000, seed=7)
    assert first == second
    assert first.delta == pytest.approx(0.15)
    assert first.low < first.delta < first.high


def test_bootstrap_ci_is_zero_width_for_identical_systems() -> None:
    a = [1.0, 0.0, 1.0, 1.0]
    result = paired_bootstrap_ci(a, a, resamples=500, seed=0)
    assert result.delta == result.low == result.high == 0.0


def test_mean_sd_uses_sample_standard_deviation() -> None:
    summary = mean_sd([0.70, 0.72, 0.74])
    assert summary.mean == pytest.approx(0.72)
    assert summary.sd == pytest.approx(0.02)


def test_mean_sd_requires_values() -> None:
    with pytest.raises(ValueError):
        mean_sd([])


def test_cluster_bootstrap_matches_observed_delta_and_is_deterministic() -> None:
    a = [1.0, 1.0, 0.0, 1.0, 0.0, 1.0]
    b = [0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
    clusters = ["r1", "r1", "r2", "r2", "r3", "r3"]
    first = cluster_bootstrap_ci(a, b, clusters, resamples=2000, seed=3)
    assert first == cluster_bootstrap_ci(a, b, clusters, resamples=2000, seed=3)
    assert first.delta == pytest.approx(2 / 6)
    assert first.low <= first.delta <= first.high


def test_cluster_bootstrap_keeps_clusters_intact() -> None:
    # Every cluster has delta exactly 0.5, so any resample of whole clusters gives 0.5.
    a = [1.0, 0.0, 1.0, 0.0]
    b = [0.0, 0.0, 0.0, 0.0]
    result = cluster_bootstrap_ci(a, b, ["x", "x", "y", "y"], resamples=500, seed=0)
    assert result.low == pytest.approx(0.5) and result.high == pytest.approx(0.5)


def test_cluster_bootstrap_weights_clusters_by_size() -> None:
    # One big cluster with delta 1 and one singleton with delta 0: pooled delta is 0.75.
    a = [1.0, 1.0, 1.0, 0.0]
    b = [0.0, 0.0, 0.0, 0.0]
    result = cluster_bootstrap_ci(a, b, ["big", "big", "big", "one"], resamples=4000, seed=1)
    assert result.delta == pytest.approx(0.75)
    assert result.low == pytest.approx(0.0) and result.high == pytest.approx(1.0)


def test_cluster_bootstrap_rejects_mismatched_clusters() -> None:
    with pytest.raises(ValueError):
        cluster_bootstrap_ci([1.0, 0.0], [0.0, 0.0], ["a"])


def test_holm_adjusts_in_step_down_order_and_stays_monotone() -> None:
    adjusted = holm_adjust([0.01, 0.04, 0.03])
    # Sorted p: 0.01*3=0.03, 0.03*2=0.06, max(0.06, 0.04*1)=0.06.
    assert adjusted == pytest.approx([0.03, 0.06, 0.06])


def test_holm_caps_at_one_and_handles_empty() -> None:
    assert holm_adjust([0.6, 0.7]) == pytest.approx([1.0, 1.0])
    assert holm_adjust([]) == []
