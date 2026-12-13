"""Paired significance statistics for comparing two systems on the same questions."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy.stats import binomtest


@dataclass(frozen=True)
class McNemarResult:
    b: int  # only system A correct
    c: int  # only system B correct
    p_value: float


@dataclass(frozen=True)
class BootstrapCI:
    delta: float
    low: float
    high: float


@dataclass(frozen=True)
class MeanSd:
    mean: float
    sd: float


def _check_paired(a: Sequence[object], b: Sequence[object]) -> None:
    if len(a) != len(b):
        raise ValueError(f"paired inputs differ in length: {len(a)} vs {len(b)}")
    if not a:
        raise ValueError("paired inputs are empty")


def exact_mcnemar(
    a_correct: Sequence[bool], b_correct: Sequence[bool]
) -> McNemarResult:
    _check_paired(a_correct, b_correct)
    b = sum(1 for x, y in zip(a_correct, b_correct, strict=True) if x and not y)
    c = sum(1 for x, y in zip(a_correct, b_correct, strict=True) if y and not x)
    if b + c == 0:
        return McNemarResult(b=0, c=0, p_value=1.0)
    p_value = float(binomtest(min(b, c), b + c, 0.5, alternative="two-sided").pvalue)
    return McNemarResult(b=b, c=c, p_value=min(1.0, p_value))


def paired_bootstrap_ci(
    a_scores: Sequence[float],
    b_scores: Sequence[float],
    *,
    resamples: int = 10_000,
    seed: int = 0,
    level: float = 0.95,
) -> BootstrapCI:
    """CI for mean(a) - mean(b), resampling questions with replacement."""
    _check_paired(a_scores, b_scores)
    diffs = np.asarray(a_scores, dtype=float) - np.asarray(b_scores, dtype=float)
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, len(diffs), size=(resamples, len(diffs)))
    means = diffs[indices].mean(axis=1)
    alpha = (1.0 - level) / 2.0
    return BootstrapCI(
        delta=float(diffs.mean()),
        low=float(np.quantile(means, alpha)),
        high=float(np.quantile(means, 1.0 - alpha)),
    )


def mean_sd(values: Sequence[float]) -> MeanSd:
    if not values:
        raise ValueError("mean_sd needs at least one value")
    array = np.asarray(values, dtype=float)
    sd = float(array.std(ddof=1)) if len(array) > 1 else 0.0
    return MeanSd(mean=float(array.mean()), sd=sd)
