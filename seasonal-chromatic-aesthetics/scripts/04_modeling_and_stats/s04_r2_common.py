#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WB-R2-T04 common utilities: v2 table loading, time-bin alignment,
sample-size-weighted Z-score / Procrustes centering, WLS fitting and the
10,000-rotation circular phase-shift permutation wrapper.

Shared by s05_fit_competing_models_r2.py (Tasks A/B) and
s06_winter_compensation_and_tang_song_r2.py (Tasks C/D).  No synthetic data,
no interpolation: every series comes from an actual *_v2.csv table.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "00_utils"))
from s03_circular_and_permutation_stats import circular_phase_shift_test  # noqa: E402

PROCESSED = ROOT / "data" / "processed"
TABLES = ROOT / "results" / "phase1_r2" / "tables"
DIAGNOSTICS = ROOT / "results" / "phase1_r2" / "diagnostics"
for _d in (TABLES, DIAGNOSTICS):
    _d.mkdir(parents=True, exist_ok=True)

MODIS_V2 = PROCESSED / "env_modis_mcd43a4_24st_by_region_v2.csv"
POETRY_V2 = PROCESSED / "cul_tang_song_poetry_seasonal_colors_v2.csv"
KASANE_V2 = PROCESSED / "cul_kasane_irome_24st_and_12m_agg_v2.csv"
PHENO_V2 = PROCESSED / "env_phenocam_24st_calibration_v2.csv"
CFG = ROOT / "configs" / "study_regions_and_solar_terms.json"

SEED = 20261202
N_PERM = 10000
MIN_N_24 = 5
PRIMARY_PERIOD = "2001_2025"
REGIONS = ["cn_yellow_river_core", "cn_jiangnan_core",
           "jp_kyoto_kansai", "eu_western_temperate"]

NAT_COLS = [
    "greenness_index", "d_greenness_dt", "greenup_velocity",
    "senescence_velocity", "mean_oklab_a", "mean_oklab_b", "mean_oklab_L",
    "mean_oklch_C", "spatial_entropy_bits", "snow_white_pixel_share",
    "pos_surprise_oklab_a", "pos_surprise_oklab_b", "pos_surprise_chroma_C",
    "n_dates_composited", "delta_greenness_fwd",
]
SHARE5 = ["share_green_foliage", "share_red_pink_floral",
          "share_yellow_autumn", "share_white_snow_frost", "share_cyan_dark_ink"]

_ST2MONTH = None


def st2month() -> dict[int, int]:
    global _ST2MONTH
    if _ST2MONTH is None:
        cfg = json.loads(CFG.read_text(encoding="utf-8"))
        _ST2MONTH = {int(t["solar_term_index"]): int(t["approx_lunar_month"])
                     for t in cfg["solar_terms"]}
    return _ST2MONTH


def winter_indicator(bins) -> np.ndarray:
    """1 for lunar months 10-12 (12-bin axis) or ST19-ST24 (24-bin axis)."""
    b = np.asarray(bins, dtype=int)
    if b.max() <= 12:
        return np.isin(b, [10, 11, 12]).astype(float)
    return (b >= 19).astype(float)


# ---------------------------------------------------------------------------
# loaders
# ---------------------------------------------------------------------------
def load_tables():
    for p in (MODIS_V2, POETRY_V2, KASANE_V2, PHENO_V2):
        assert p.exists(), f"missing required v2 table: {p}"
    return {
        "modis": pd.read_csv(MODIS_V2),
        "poetry": pd.read_csv(POETRY_V2),
        "kasane": pd.read_csv(KASANE_V2),
        "pheno": pd.read_csv(PHENO_V2),
    }


def modis_bins(mdf, region_id, bin_type, period=PRIMARY_PERIOD) -> pd.DataFrame:
    """Natural predictors on a 12-lunar-month or 24-solar-term axis.

    For the 12-month axis the 24 solar terms are collapsed with sample-size
    weights w = log(1 + n_valid_pixel_obs); the 24-term axis is returned as-is.
    """
    g = mdf[(mdf["region_id"] == region_id) & (mdf["period_bin"] == period)].copy()
    # v1 baselines carry two mask_type layers; R2 v2 has only strict_natural.
    # Filter defensively so the 24-row invariant holds for either schema.
    if "mask_type" in g.columns and g["mask_type"].nunique() > 1:
        g = g[g["mask_type"] == "strict_natural"].copy()
    g = g.sort_values("solar_term_index")
    assert len(g) == 24, f"{region_id}/{period}: expected 24 ST rows, got {len(g)}"
    if bin_type == "solar_term_24":
        out = g.copy()
        out["bin"] = out["solar_term_index"].astype(int)
        out["n"] = out["n_valid_pixel_obs"].astype(float)
        return out[["bin", "n"] + [c for c in NAT_COLS if c in out.columns]]

    m = st2month()
    g["bin"] = g["solar_term_index"].map(m).astype(int)
    rows = []
    for b, sub in g.groupby("bin"):
        n = sub["n_valid_pixel_obs"].to_numpy(dtype=float)
        w = np.log1p(np.maximum(n, 0.0))
        rec = {"bin": int(b), "n": float(np.nansum(n))}
        for c in NAT_COLS:
            if c not in sub.columns:
                continue
            v = sub[c].to_numpy(dtype=float)
            ok = np.isfinite(v)
            rec[c] = float(np.average(v[ok], weights=w[ok])) if ok.any() else np.nan
        rows.append(rec)
    return pd.DataFrame(rows).sort_values("bin").reset_index(drop=True)


def pheno_bins(pdf, group="north_america_lat_matched", bin_type="lunar_month_12"):
    g = pdf[pdf["region_group"] == group].copy().sort_values("solar_term_index")
    assert len(g) == 24
    g["greenness_index"] = g["greenness_index_gcc"]
    g["greenup_velocity"] = g["greenup_velocity_gcc"]
    g["senescence_velocity"] = g["senescence_velocity_gcc"]
    g["d_greenness_dt"] = g["d_greenness_dt"]
    g["spatial_entropy_bits"] = np.nan
    g["mean_oklab_b"] = g["mean_oklab_b"]
    g["snow_white_pixel_share"] = np.nan
    cols = ["greenness_index", "greenup_velocity", "senescence_velocity",
            "d_greenness_dt", "mean_oklab_b"]
    if bin_type == "solar_term_24":
        out = g.copy()
        out["bin"] = out["solar_term_index"].astype(int)
        out["n"] = out["n_sites"].astype(float)
        return out[["bin", "n"] + cols]
    m = st2month()
    g["bin"] = g["solar_term_index"].map(m).astype(int)
    rows = []
    for b, sub in g.groupby("bin"):
        rec = {"bin": int(b), "n": float(sub["n_sites"].mean())}
        for c in cols:
            rec[c] = float(np.nanmean(sub[c].to_numpy(dtype=float)))
        rows.append(rec)
    return pd.DataFrame(rows).sort_values("bin").reset_index(drop=True)


def poetry_bins(pdf, dynasty, geo, filter_mode, anchor_mode, bin_type, col):
    g = pdf[(pdf["dynasty"] == dynasty) & (pdf["geo_macro_region"] == geo)
            & (pdf["filter_mode"] == filter_mode) & (pdf["anchor_mode"] == anchor_mode)
            & (pdf["time_bin_type"] == bin_type)].sort_values("time_bin_index")
    return (g["time_bin_index"].to_numpy(dtype=int),
            g[col].to_numpy(dtype=float) if col in g.columns else np.array([]),
            g["n_color_mentions"].to_numpy(dtype=float))


def kasane_bins(kdf, bin_type, col):
    g = kdf[(kdf["time_bin_type"] == bin_type)
            & (kdf["weighting"] == "uniform_1.0")].sort_values("time_bin_index")
    return (g["time_bin_index"].to_numpy(dtype=int),
            g[col].to_numpy(dtype=float),
            g["n_active_records"].to_numpy(dtype=float))


# ---------------------------------------------------------------------------
# alignment / standardization
# ---------------------------------------------------------------------------
def align(nat: pd.DataFrame, cul_bins, cul_vals, cul_n, bin_type, min_n=MIN_N_24):
    """Return dict of aligned, finite numpy arrays on a common bin axis."""
    nb = nat["bin"].to_numpy(dtype=int)
    cb = np.asarray(cul_bins, dtype=int)
    cv = np.asarray(cul_vals, dtype=float)
    cn = np.asarray(cul_n, dtype=float)
    common = np.array(sorted(set(nb.tolist()) & set(cb.tolist())), dtype=int)
    if bin_type == "solar_term_24":
        keep_c = cn >= min_n          # drop extremely sparse 24-term buckets
    else:
        keep_c = np.ones_like(cn, dtype=bool)
    d = {int(b): (float(v), float(n), bool(k))
         for b, v, n, k in zip(cb, cv, cn, keep_c)}
    common = np.array([b for b in common if d[int(b)][2]], dtype=int)
    common = np.array([b for b in common if np.isfinite(d[int(b)][0])], dtype=int)

    nat_i = nat.set_index("bin")
    rows = {}
    rows["bin"] = common
    rows["y"] = np.array([d[int(b)][0] for b in common], dtype=float)
    rows["n_cul"] = np.array([d[int(b)][1] for b in common], dtype=float)
    rows["n_nat"] = nat_i.loc[common, "n"].to_numpy(dtype=float) if "n" in nat_i.columns else np.ones(len(common))
    for c in NAT_COLS:
        if c in nat_i.columns:
            rows[c] = nat_i.loc[common, c].to_numpy(dtype=float)
    # Only y must be finite here; predictor NaNs are dropped per-model inside
    # fit_wls (different models use different predictor subsets).
    finite = np.isfinite(rows["y"])
    rows["bin"] = rows["bin"][finite]
    rows["y"] = rows["y"][finite]
    rows["n_cul"] = rows["n_cul"][finite]
    rows["n_nat"] = rows["n_nat"][finite]
    for c in NAT_COLS:
        if c in rows:
            rows[c] = rows[c][finite]
    return rows


def weighted_z(x, w):
    """Sample-size-weighted Z-score (Procrustes centering + scaling)."""
    x = np.asarray(x, dtype=float)
    w = np.asarray(w, dtype=float)
    ok = np.isfinite(x) & np.isfinite(w) & (w > 0)
    z = np.full(x.shape, np.nan)
    if ok.sum() < 3:
        return z, np.nan, np.nan
    ww = w[ok] / w[ok].sum()
    m = float(np.sum(ww * x[ok]))
    sd = float(np.sqrt(np.sum(ww * (x[ok] - m) ** 2)))
    if sd < 1e-12:
        z[ok] = 0.0
    else:
        z[ok] = (x[ok] - m) / sd
    return z, m, sd


# ---------------------------------------------------------------------------
# WLS model fitting (equal df k=2 for M1 vs M2)
# ---------------------------------------------------------------------------
def fit_wls(X, y, w):
    """Weighted least squares with sqrt(w); returns fit statistics."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    w = np.asarray(w, dtype=float)
    ok = np.isfinite(y) & np.all(np.isfinite(X), axis=1) & np.isfinite(w) & (w > 0)
    X, y, w = X[ok], y[ok], w[ok]
    n, k = X.shape
    if n <= k + 1:
        return None
    sw = np.sqrt(w)
    beta = np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)[0]
    yhat = X @ beta
    rss = float(np.sum(w * (y - yhat) ** 2))
    ybar = float(np.average(y, weights=w))
    tss = float(np.sum(w * (y - ybar) ** 2))
    r2 = 1.0 - rss / tss if tss > 1e-15 else np.nan
    # leave-one-out (refit, n is only 12 or 24)
    loo = np.empty(n)
    for i in range(n):
        m = np.ones(n, dtype=bool)
        m[i] = False
        try:
            b = np.linalg.lstsq(X[m] * sw[m, None], y[m] * sw[m], rcond=None)[0]
            loo[i] = X[i] @ b
        except Exception:
            loo[i] = ybar
    loo_r2 = 1.0 - float(np.sum(w * (y - loo) ** 2)) / tss if tss > 1e-15 else np.nan
    ll = -0.5 * n * np.log(max(rss / n, 1e-300))
    return {
        "n": int(n), "k": int(k), "r2": float(r2), "loo_r2": float(loo_r2),
        "rss": rss, "loglik": float(ll),
        "aic": float(-2 * ll + 2 * k), "bic": float(-2 * ll + k * np.log(n)),
        "beta": beta.tolist(),
    }


def r2_metric(x, y):
    """Unweighted R^2 of x predicting y; used as the permutation metric."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if x.size < 4 or np.std(x) < 1e-12:
        return 0.0
    X = np.column_stack([np.ones(x.size), x])
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    yh = X @ beta
    tss = float(np.sum((y - y.mean()) ** 2))
    return float(1.0 - np.sum((y - yh) ** 2) / tss) if tss > 1e-15 else 0.0


def corr_metric(x, y):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if x.size < 4 or np.std(x) < 1e-12 or np.std(y) < 1e-12:
        return 0.0
    return float(np.corrcoef(x, y)[0, 1])


def rotation_perm(x, y, metric="r2", n_perm=N_PERM, seed=SEED, alternative="greater"):
    """10,000-sample circular phase-shift test; rotates the SECOND series."""
    fn = r2_metric if metric == "r2" else corr_metric
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if x.size < 4:
        return {"true_effect": np.nan, "p_perm": np.nan, "p_two_sided": np.nan,
                "n_null": 0, "null_mean": np.nan, "null_std": np.nan}
    res = circular_phase_shift_test(x, y, metric_fn=fn, n_perm=n_perm, seed=seed,
                                    alternative=alternative, return_null=False)
    return {k: (float(v) if isinstance(v, (int, float, np.floating)) else v)
            for k, v in res.items() if k in
            ("true_effect", "p_perm", "p_two_sided", "n_null", "null_mean",
             "null_std", "null_q05", "null_q50", "null_q95")}


def save_table(df, name):
    # STATUS_BOARD / WB-R2-T04 specify results/phase1_r2/tables/stat_p1_r2_*.
    # Normalise the short r2_* names used by the modelling scripts.
    if name.startswith("r2_") and name.endswith(".csv"):
        name = "stat_p1_" + name
    p = TABLES / name
    df.to_csv(p, index=False, float_format="%.8f")
    return p
