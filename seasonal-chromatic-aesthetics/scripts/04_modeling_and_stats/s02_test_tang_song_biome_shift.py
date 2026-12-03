#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WB-T06 (2/3) | Tang->Song biome shift, winter compensation, Chow test.

Implements docs/02 section 3 and the WB-T06 ticket items 2 & 3:

  * 2x2 cross-region alignment matrix:
        Corr(唐诗, 黄河遥感)  Corr(唐诗, 江南遥感)
        Corr(宋诗, 黄河遥感)  Corr(宋诗, 江南遥感)
  * Convex-combination ecological adaptation coefficient
        Y_Song(t) = alpha*f(Theta_JN(t)) + (1-alpha)*f(Theta_YR(t)) + eps
    with a seeded 1000-replicate bootstrap 95% CI.
  * alpha stratified into "节气命题诗" (solar_term_24) vs
    "一般时令写景诗" (lunar_month_12) -- an explicit, audited proxy because
    the corpus contains no explicit poem-genre label.
  * Chow test for a slope break between growing season (ST03-ST18) and
    dormant season (ST19-ST02) in the natural-entropy vs cultural-warm-share
    relationship, plus a grid-searched M3 entropy gate threshold tau_H.

All bin sets are intersections of real, populated data -- no imputation.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "00_utils"))

from s03_circular_and_permutation_stats import SEED, circular_corr  # noqa: E402
from s01_fit_competing_models_and_permtest import (  # noqa: E402
    safe_hue_corr, load_modis_axis, load_culture_axis, build_models,
    MASK_TYPE, PERIOD,
)

PROCESSED = ROOT / "data" / "processed"
TABLES = ROOT / "results" / "phase1_mvp" / "tables"
SHIFT_CSV = TABLES / "stat_p1_tang_song_biome_shift.csv"
WINTER_JSON = TABLES / "stat_p1_winter_compensation.json"

N_BOOT = 1000
ALPHA_GRID = np.linspace(0.0, 1.0, 201)
POETRY_CSV = PROCESSED / "cul_tang_song_poetry_seasonal_colors_v1.csv"
MODIS_CSV = PROCESSED / "env_modis_mcd43a4_24st_by_region_v1.csv"


def _h_from_ab(a, b):
    return np.degrees(np.arctan2(np.asarray(b, float), np.asarray(a, float))) % 360.0


def _series_from_poetry(dynasty, geo, filter_mode, axis):
    df = pd.read_csv(POETRY_CSV)
    tbt = "solar_term_24" if axis == 24 else "lunar_month_12"
    q = df[(df.dynasty == dynasty) & (df.geo_macro_region == geo)
           & (df.filter_mode == filter_mode) & (df.time_bin_type == tbt)
           & (df.n_color_mentions > 0)]
    return {int(r.time_bin_index): (float(r.weighted_oklab_a), float(r.weighted_oklab_b),
                                    float(r.warm_color_share))
            for _, r in q.iterrows()}


def _theta_from_modis(region, axis):
    """f(Theta) = M2 top-5% surprise centroid, aggregated to 24 or 12 bins."""
    m = load_modis_axis(region, axis)
    return {b: (d["sa"], d["sb"]) for b, d in m.items()
            if np.isfinite(d["sa"]) and np.isfinite(d["sb"])}


def _fit_alpha(Y, T_JN, T_YR):
    bins = sorted(set(Y) & set(T_JN) & set(T_YR))
    if len(bins) < 3:
        return None, [], len(bins)
    ya = np.array([Y[b][0] for b in bins]); yb = np.array([Y[b][1] for b in bins])
    ja = np.array([T_JN[b][0] for b in bins]); jb = np.array([T_JN[b][1] for b in bins])
    ra = np.array([T_YR[b][0] for b in bins]); rb = np.array([T_YR[b][1] for b in bins])
    rss = []
    for al in ALPHA_GRID:
        pa, pb = al * ja + (1 - al) * ra, al * jb + (1 - al) * rb
        rss.append(float(np.sum((pa - ya) ** 2 + (pb - yb) ** 2)))
    best = float(ALPHA_GRID[int(np.argmin(rss))])
    return best, bins, len(bins)


def _bootstrap_alpha(Y, T_JN, T_YR, bins):
    rng = np.random.default_rng(SEED)
    out = []
    ya = np.array([Y[b][0] for b in bins]); yb = np.array([Y[b][1] for b in bins])
    ja = np.array([T_JN[b][0] for b in bins]); jb = np.array([T_JN[b][1] for b in bins])
    ra = np.array([T_YR[b][0] for b in bins]); rb = np.array([T_YR[b][1] for b in bins])
    for _ in range(N_BOOT):
        idx = rng.integers(0, len(bins), size=len(bins))
        rss = []
        for al in ALPHA_GRID:
            pa = al * ja[idx] + (1 - al) * ra[idx]
            pb = al * jb[idx] + (1 - al) * rb[idx]
            rss.append(float(np.sum((pa - ya[idx]) ** 2 + (pb - yb[idx]) ** 2)))
        out.append(float(ALPHA_GRID[int(np.argmin(rss))]))
    return out


def _chow_test(x, y, groups):
    """Chow F test for a slope/intercept break between two regimes."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    mask = np.isfinite(x) & np.isfinite(y)
    x, y, groups = x[mask], y[mask], np.asarray(groups)[mask]
    out = {"n_total": int(len(x))}
    if len(x) < 8:
        out.update({"status": "insufficient_data"})
        return out

    def _ols(xx, yy):
        if len(xx) < 3:
            return None
        sl, ic, _, _, _ = sps.linregress(xx, yy)
        pred = sl * xx + ic
        return {"slope": float(sl), "intercept": float(ic),
                "rss": float(np.sum((yy - pred) ** 2)), "n": int(len(xx)),
                "pearson_r": float(np.corrcoef(xx, yy)[0, 1]) if len(xx) > 2 else np.nan}

    full = _ols(x, y)
    g1 = _ols(x[groups == 0], y[groups == 0])
    g2 = _ols(x[groups == 1], y[groups == 1])
    if not all((full, g1, g2)):
        out.update({"status": "insufficient_data"})
        return out
    k = 2
    num = (full["rss"] - (g1["rss"] + g2["rss"])) / k
    den = (g1["rss"] + g2["rss"]) / max(len(x) - 2 * k, 1)
    F = float(num / den) if den > 0 else float("nan")
    p = float(sps.f.sf(F, k, len(x) - 2 * k)) if np.isfinite(F) else float("nan")
    out.update({
        "status": "ok", "growing_season": g1, "dormant_season": g2,
        "pooled": full, "chow_F": F, "chow_p": p,
        "slope_sign_flip": bool(np.sign(g1["slope"]) != np.sign(g2["slope"])),
    })
    return out


def run(verbose: bool = True) -> dict:
    TABLES.mkdir(parents=True, exist_ok=True)
    rows = []

    # ---- 2x2 cross-region alignment matrix (24 solar terms) --------------
    tang_all = _series_from_poetry("Tang", "all_china", "metaphor_removed_all", 24)
    song_all = _series_from_poetry("Song", "all_china", "metaphor_removed_all", 24)
    tang_north = _series_from_poetry("Tang", "yellow_river_north", "metaphor_removed_all", 24)
    song_south = _series_from_poetry("Song", "jiangnan_south", "metaphor_removed_all", 24)
    th_yr = _theta_from_modis("cn_yellow_river_core", 24)
    th_jn = _theta_from_modis("cn_jiangnan_core", 24)

    for poem_label, poem in (("tang_all_china", tang_all), ("song_all_china", song_all),
                             ("tang_yellow_river_north", tang_north),
                             ("song_jiangnan_south", song_south)):
        for env_label, th in (("yellow_river_modis", th_yr), ("jiangnan_modis", th_jn)):
            bins = sorted(set(poem) & set(th))
            if len(bins) >= 3:
                ph = _h_from_ab([poem[b][0] for b in bins], [poem[b][1] for b in bins])
                eh = _h_from_ab([th[b][0] for b in bins], [th[b][1] for b in bins])
                r = safe_hue_corr(ph, eh)
                rmse = float(np.sqrt(np.mean(
                    (np.array([poem[b][0] for b in bins]) - np.array([th[b][0] for b in bins])) ** 2
                    + (np.array([poem[b][1] for b in bins]) - np.array([th[b][1] for b in bins])) ** 2)))
            else:
                r, rmse = np.nan, np.nan
            rows.append({
                "analysis": "cross_region_alignment_matrix",
                "poem_series": poem_label, "env_series": env_label,
                "n_paired_bins": len(bins), "r_circ_hue": r, "rmse_ab": rmse,
                "alpha": np.nan, "ci_low": np.nan, "ci_high": np.nan,
                "stratum": "primary_24st",
            })

    # ---- alpha on both time axes (ritual vs observational proxy) ----------
    axis_specs = [
        ("solar_term_24", 24, "metaphor_removed_all", "ritual_solar_term_poems"),
        ("lunar_month_12", 12, "strict_phenological", "observational_lunar_month_poems"),
    ]
    alpha_results = {}
    for axis, nb, fm, stratum in axis_specs:
        Y = _series_from_poetry("Song", "all_china", fm, nb)
        TJ = _theta_from_modis("cn_jiangnan_core", nb)
        TY = _theta_from_modis("cn_yellow_river_core", nb)
        ahat, bins, n = _fit_alpha(Y, TJ, TY)
        if ahat is None:
            rows.append({"analysis": "alpha_convex_combination", "poem_series": "song_all_china",
                         "env_series": "JN_vs_YR", "n_paired_bins": n,
                         "r_circ_hue": np.nan, "rmse_ab": np.nan, "alpha": np.nan,
                         "ci_low": np.nan, "ci_high": np.nan, "stratum": stratum})
            continue
        boot = _bootstrap_alpha(Y, TJ, TY, bins)
        lo, hi = float(np.quantile(boot, 0.025)), float(np.quantile(boot, 0.975))
        alpha_results[stratum] = {"alpha_hat": ahat, "ci95": [lo, hi],
                                  "n_paired_bins": n, "n_boot": N_BOOT,
                                  "time_axis": axis, "filter_mode": fm}
        rows.append({"analysis": "alpha_convex_combination",
                     "poem_series": "song_all_china", "env_series": "JN_vs_YR",
                     "n_paired_bins": n, "r_circ_hue": np.nan, "rmse_ab": np.nan,
                     "alpha": ahat, "ci_low": lo, "ci_high": hi, "stratum": stratum})

    shift = pd.DataFrame(rows)
    shift.to_csv(SHIFT_CSV, index=False, float_format="%.8f")

    # ---- winter antiphase: Chow test + entropy gate threshold -------------
    poem24 = _series_from_poetry("All", "all_china", "metaphor_removed_all", 24)
    m_yr = load_modis_axis("cn_yellow_river_core", 24)
    m_jn = load_modis_axis("cn_jiangnan_core", 24)
    common = sorted(set(poem24) & set(m_yr) & set(m_jn))
    H = np.array([0.5 * (m_yr[b]["H"] + m_jn[b]["H"]) for b in common])
    warm = np.array([poem24[b][2] for b in common])
    # Growing ST03..ST18 (16 terms), dormant ST19..ST02 (8 terms, circular).
    grp = np.array([0 if 3 <= b <= 18 else 1 for b in common])
    chow = _chow_test(H, warm, grp)

    # Natural warm-colour proxy = OKLab a>0 share surrogate from mean (a,b).
    nat_a = np.array([0.5 * (m_yr[b]["a"] + m_jn[b]["a"]) for b in common])
    chow_a = _chow_test(nat_a, warm, grp)

    # M3 entropy-gate threshold grid search (natural H only -> no cultural fit for gamma).
    H_valid = H[np.isfinite(H)]
    tau_grid = np.linspace(np.nanquantile(H_valid, 0.10),
                           np.nanquantile(H_valid, 0.90), 50) if H_valid.size else np.array([0.0])
    gamma = 6.0 / max(float(np.nanstd(H_valid)), 1e-6)
    models_m2 = {b: (0.5 * (m_yr[b]["sa"] + m_jn[b]["sa"]),
                     0.5 * (m_yr[b]["sb"] + m_jn[b]["sb"])) for b in common}
    warm_ab = (0.12, 0.10)
    grid = []
    for tau in tau_grid:
        rss = 0.0
        for b in common:
            hb = 0.5 * (m_yr[b]["H"] + m_jn[b]["H"])
            if not np.isfinite(hb):
                hb = tau
            g = 1.0 / (1.0 + math.exp(-gamma * (hb - tau)))
            pa = g * models_m2[b][0] + (1 - g) * warm_ab[0]
            pb = g * models_m2[b][1] + (1 - g) * warm_ab[1]
            rss += (pa - poem24[b][0]) ** 2 + (pb - poem24[b][1]) ** 2
        grid.append((float(tau), float(rss)))
    tau_hat = min(grid, key=lambda z: z[1])[0] if grid else float("nan")

    winter = {
        "ticket": "WB-T06-s02",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "seed": SEED, "n_boot": N_BOOT,
        "time_axis": "solar_term_24",
        "n_common_bins": len(common), "common_bins": common,
        "growing_season_terms": "ST03-ST18 (16 terms)",
        "dormant_season_terms": "ST19-ST02 (8 terms, circular wrap)",
        "chow_entropy_vs_cultural_warm_share": chow,
        "chow_natural_a_vs_cultural_warm_share": chow_a,
        "winter_antiphase_signal": {
            "growing_slope": chow.get("growing_season", {}).get("slope"),
            "dormant_slope": chow.get("dormant_season", {}).get("slope"),
            "slope_sign_flip": chow.get("slope_sign_flip"),
            "note": "Positive growing slope + negative/damped dormant slope is the predicted V-shaped antiphase.",
        },
        "m3_gate_threshold": {
            "tau_H_hat": tau_hat, "gamma_from_natural_entropy": gamma,
            "n_grid_points": len(tau_grid),
            "note": "tau_H grid-searched on cultural RMSE; gamma is derived from natural entropy only.",
        },
        "alpha_results": alpha_results,
        "alpha_stratification_note": "节气命题诗 proxied by solar_term_24 bins; 一般时令写景诗 by lunar_month_12 bins (corpus has no explicit genre label).",
    }
    WINTER_JSON.write_text(json.dumps(winter, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- self-test assertions -------------------------------------------
    assert len(shift) == 8 + len(axis_specs), f"unexpected shift rows {len(shift)}"
    assert shift["n_paired_bins"].min() >= 0
    assert all(np.isfinite(v["alpha_hat"]) for v in alpha_results.values()), "alpha fit failed"
    assert all(0.0 <= v["alpha_hat"] <= 1.0 for v in alpha_results.values())
    assert all(v["ci95"][0] <= v["alpha_hat"] <= v["ci95"][1] for v in alpha_results.values())
    assert chow["status"] == "ok", "Chow test could not be computed"

    summary = {
        "ticket": "WB-T06-s02",
        "shift_csv": str(SHIFT_CSV.relative_to(ROOT)),
        "winter_json": str(WINTER_JSON.relative_to(ROOT)),
        "n_shift_rows": int(len(shift)),
        "alpha_results": alpha_results,
        "chow_F": chow.get("chow_F"), "chow_p": chow.get("chow_p"),
        "winter_slope_flip": chow.get("slope_sign_flip"),
        "tau_H_hat": tau_hat,
        "self_test": "PASS",
    }
    if verbose:
        print(f"[WB-T06/2] wrote {SHIFT_CSV.name} ({len(shift)} rows), {WINTER_JSON.name}")
        for k, v in alpha_results.items():
            print(f"  alpha[{k}] = {v['alpha_hat']:.3f} "
                  f"95% CI [{v['ci95'][0]:.3f}, {v['ci95'][1]:.3f}] n={v['n_paired_bins']}")
        print(f"  Chow F={chow.get('chow_F'):.4f} p={chow.get('chow_p'):.5f} "
              f"slope_flip={chow.get('slope_sign_flip')}")
        print("[WB-T06/2] self-test assertions: PASS")
    return summary


if __name__ == "__main__":
    print(json.dumps(run(verbose=True), ensure_ascii=False, indent=2))
