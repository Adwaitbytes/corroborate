import math

import pytest

from bench.stats import exact_mcnemar, mean_sd, paired_bootstrap_ci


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
