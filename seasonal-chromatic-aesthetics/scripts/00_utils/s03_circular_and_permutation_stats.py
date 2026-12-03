#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""s03_circular_and_permutation_stats.py -- WB-T01 circular statistics.

Core anti-false-positive instrument for P01-SCA: adjacent solar terms are
strongly autocorrelated, so an ordinary Pearson p-value on two 24-point
seasonal curves is meaningless.  circular_phase_shift_test() builds an
empirical null by ALL cyclic rotations of the 24 (or 12) period bins,
plus random reflections and circular block bootstraps, and reports the
real effect size together with the empirical permutation p-value.

Reference: Jammalamadaka & Sarma (1988) circular correlation coefficient.
Global seed: SEED = 20261202; N_PERM = 10000 (FILE_CONVENTIONS.md section 3.5).
"""
from __future__ import annotations

from typing import Callable, Dict, Optional, Sequence

import numpy as np

SEED = 20261202
N_PERM = 10000


# ---------------------------------------------------------------------------
# Circular descriptive statistics
# ---------------------------------------------------------------------------
def circular_mean_deg(angles_deg: Sequence[float], weights=None) -> float:
    """Weighted circular mean angle in [0, 360); NaN for a uniform resultant."""
    a = np.deg2rad(np.asarray(angles_deg, dtype=np.float64))
    w = np.ones_like(a) if weights is None else np.asarray(weights, dtype=np.float64)
    if a.shape != w.shape:
        raise ValueError("angles_deg and weights must have the same shape")
    C = float(np.sum(w * np.cos(a)))
    S = float(np.sum(w * np.sin(a)))
    R = float(np.hypot(C, S))
    if R < 1e-12 or not np.isfinite(R):
        return float("nan")
    deg = float(np.rad2deg(np.arctan2(S, C)) % 360.0)
    # A tiny negative resultant angle maps to 359.999...; canonicalise to 0.
    return 0.0 if deg > 360.0 - 1e-9 else deg


def circular_resultant_length(angles_deg: Sequence[float], weights=None) -> float:
    """Mean resultant length R in [0, 1] (concentration of angles)."""
    a = np.deg2rad(np.asarray(angles_deg, dtype=np.float64))
    w = np.ones_like(a) if weights is None else np.asarray(weights, dtype=np.float64)
    C = float(np.sum(w * np.cos(a)))
    S = float(np.sum(w * np.sin(a)))
    denom = float(np.sum(np.abs(w)))
    if denom < 1e-12:
        return float("nan")
    return float(np.hypot(C, S) / denom)


def circular_corr(alpha, beta) -> float:
    """Jammalamadaka-Sarma circular correlation coefficient in [-1, 1]."""
    a = np.deg2rad(np.asarray(alpha, dtype=np.float64)).reshape(-1)
    b = np.deg2rad(np.asarray(beta, dtype=np.float64)).reshape(-1)
    if a.size != b.size or a.size < 3:
        raise ValueError("alpha and beta must be equal-length arrays with >= 3 points")
    a_bar = np.arctan2(np.mean(np.sin(a)), np.mean(np.cos(a)))
    b_bar = np.arctan2(np.mean(np.sin(b)), np.mean(np.cos(b)))
    sa = np.sin(a - a_bar)
    sb = np.sin(b - b_bar)
    denom = float(np.sqrt(np.sum(sa ** 2) * np.sum(sb ** 2)))
    if denom < 1e-12:
        return float("nan")
    return float(np.sum(sa * sb) / denom)


def circular_rmse(series_x, series_y) -> float:
    """Euclidean RMSE between two 24-point (or 12-point) OKLab a/b trajectories."""
    x = np.asarray(series_x, dtype=np.float64)
    y = np.asarray(series_y, dtype=np.float64)
    return float(np.sqrt(np.mean((x - y) ** 2)))


def rmse_metric(a, b) -> float:
    """Alias with (x, y) signature, for use as metric_fn(lower is better)."""
    return circular_rmse(a, b)


# ---------------------------------------------------------------------------
# Circular phase-shift permutation test
# ---------------------------------------------------------------------------
def circular_phase_shift_test(
    series_x: Sequence[float],
    series_y: Sequence[float],
    metric_fn: Optional[Callable[[np.ndarray, np.ndarray], float]] = None,
    n_perm: int = N_PERM,
    seed: int = SEED,
    alternative: str = "greater",
    block_bootstrap: bool = True,
    return_null: bool = False,
) -> Dict[str, object]:
    """Seasonal-autocorrelation-safe permutation test on periodic series.

    Null construction
    -----------------
    1. All n exact cyclic rotations of series_y (exhaustive, deterministic).
    2. Random reflections of a random rotation (removes direction artefacts).
    3. Circular block bootstrap of a rotated/reflected series with random
       block length 2..max(3, n//3), preserving short-range autocorrelation.
    Steps 2-3 are drawn with numpy.default_rng(seed) until n_perm samples.

    Parameters
    ----------
    alternative : {"greater", "less", "two_sided"}
        "greater" for correlation/effect metrics (larger = better fit);
        "less" for error metrics such as RMSE (smaller = better fit).

    Returns
    -------
    dict with true_effect, p_perm, p_two_sided, n_null, null_mean, null_std,
    null_q05/q50/q95, and optionally the null_distribution array.
    """
    x = np.asarray(series_x, dtype=np.float64).reshape(-1)
    y = np.asarray(series_y, dtype=np.float64).reshape(-1)
    if x.size != y.size or x.size < 3:
        raise ValueError("series_x and series_y must be equal length (>= 3)")
    if alternative not in ("greater", "less", "two_sided"):
        raise ValueError("alternative must be greater | less | two_sided")
    metric = metric_fn if metric_fn is not None else circular_corr
    n = x.size
    true_effect = float(metric(x, y))
    rng = np.random.default_rng(int(seed))

    nulls: list[float] = []
    # (1) exhaustive cyclic rotations -- the exact cyclic-shift null core.
    for shift in range(n):
        nulls.append(float(metric(x, np.roll(y, shift))))

    # (2) random reflections + (3) circular block bootstrap to fill n_perm.
    max_block = max(3, n // 3)
    while len(nulls) < int(n_perm):
        ys = np.roll(y, int(rng.integers(0, n)))
        if rng.random() < 0.5:
            ys = ys[::-1].copy()
        if block_bootstrap:
            block_len = int(rng.integers(2, max_block + 1))
            n_blocks = int(np.ceil(n / block_len))
            starts = rng.integers(0, n, size=n_blocks)
            ys = np.concatenate(
                [np.take(ys, (np.arange(s, s + block_len) % n)) for s in starts]
            )[:n]
        nulls.append(float(metric(x, ys)))

    null_arr = np.asarray(nulls[: int(n_perm)], dtype=np.float64)
    valid = np.isfinite(null_arr)
    null_arr = null_arr[valid]
    if null_arr.size == 0:
        raise RuntimeError("all permutation null values are non-finite")

    if alternative == "greater":
        count = int(np.sum(null_arr >= true_effect))
    elif alternative == "less":
        count = int(np.sum(null_arr <= true_effect))
    else:
        count = int(np.sum(np.abs(null_arr) >= abs(true_effect)))

    p_perm = (1.0 + count) / (1.0 + null_arr.size)
    count_two = int(np.sum(np.abs(null_arr) >= abs(true_effect)))
    p_two = (1.0 + count_two) / (1.0 + null_arr.size)

    out: Dict[str, object] = {
        "true_effect": true_effect,
        "p_perm": float(p_perm),
        "p_two_sided": float(p_two),
        "n_null": int(null_arr.size),
        "null_mean": float(np.mean(null_arr)),
        "null_std": float(np.std(null_arr, ddof=1)) if null_arr.size > 1 else float("nan"),
        "null_q05": float(np.quantile(null_arr, 0.05)),
        "null_q50": float(np.quantile(null_arr, 0.50)),
        "null_q95": float(np.quantile(null_arr, 0.95)),
        "alternative": alternative,
        "seed": int(seed),
        "n_period_bins": int(n),
    }
    if return_null:
        out["null_distribution"] = null_arr
    return out


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------
def run_self_tests(verbose: bool = True) -> Dict[str, float]:
    # (a) circular mean wraps correctly around 0/360.
    assert abs(circular_mean_deg([350.0, 10.0]) - 0.0) < 1e-9
    assert abs(circular_mean_deg([90.0, 90.0, 90.0]) - 90.0) < 1e-9
    assert abs(circular_resultant_length([10.0, 10.0, 10.0]) - 1.0) < 1e-9
    assert np.isnan(circular_mean_deg([0.0, 90.0, 180.0, 270.0]))

    # (b) Jammalamadaka-Sarma correlation: identity = +1, reversal = -1.
    # A clustered (non-uniform) angle set is required: a uniformly spread
    # circle has no defined circular mean, which degenerates the coefficient.
    ang_uniform = np.rad2deg(np.linspace(0, 2 * np.pi, 24, endpoint=False)) % 360.0
    ang_a = np.array([10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0])
    assert abs(circular_corr(ang_a, ang_a) - 1.0) < 1e-9
    assert abs(circular_corr(ang_a, (-ang_a) % 360.0) + 1.0) < 1e-6

    # (c) 24-bin seasonal signal: phase-shift test must reject the aligned case.
    t = np.linspace(0, 2 * np.pi, 24, endpoint=False)
    x = np.sin(t) + 0.3 * np.cos(2 * t)
    y_aligned = x.copy()
    rng = np.random.default_rng(SEED)
    y_random = rng.normal(size=24)
    hit = circular_phase_shift_test(x, y_aligned, n_perm=2000, seed=SEED)
    miss = circular_phase_shift_test(x, y_random, n_perm=2000, seed=SEED)
    assert hit["p_perm"] < 0.01, f"aligned series not detected: p={hit['p_perm']}"
    assert miss["p_perm"] > 0.05, f"random series falsely significant: p={miss['p_perm']}"
    assert hit["n_null"] == 2000

    # (d) 12-bin support and RMSE metric with alternative='less'.
    x12 = np.sin(np.linspace(0, 2 * np.pi, 12, endpoint=False))
    hit12 = circular_phase_shift_test(
        x12, x12, metric_fn=rmse_metric, n_perm=1000, seed=SEED, alternative="less"
    )
    assert hit12["p_perm"] < 0.02, f"RMSE metric gate failed: p={hit12['p_perm']}"

    # (e) exact reproducibility under the fixed global seed.
    rep = circular_phase_shift_test(x, y_aligned, n_perm=2000, seed=SEED)
    assert rep["p_perm"] == hit["p_perm"] and rep["null_q95"] == hit["null_q95"]

    out = {
        "aligned_p_perm": float(hit["p_perm"]),
        "random_p_perm": float(miss["p_perm"]),
        "rmse_p_perm": float(hit12["p_perm"]),
        "aligned_null_q95": float(hit["null_q95"]),
    }
    if verbose:
        print("s03_circular_and_permutation_stats self-test")
        print(f"  circular_mean_deg([350,10])          : {circular_mean_deg([350.0, 10.0]):.6f}")
        print(f"  circular_corr(identity)              : {circular_corr(ang_a, ang_a):.6f}")
        print(f"  aligned seasonal p_perm (n=24)       : {hit['p_perm']:.5f}  (< 0.01)")
        print(f"  random-noise  p_perm (n=24)          : {miss['p_perm']:.5f}  (> 0.05)")
        print(f"  RMSE metric p_perm (n=12, less)      : {hit12['p_perm']:.5f}  (< 0.02)")
        print(f"  reproducibility under SEED={SEED}    : OK")
    return out


if __name__ == "__main__":
    run_self_tests(verbose=True)
