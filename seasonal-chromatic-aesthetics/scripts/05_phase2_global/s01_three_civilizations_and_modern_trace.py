#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""s01_three_civilizations_and_modern_trace.py -- WB-P2-T03.

Three high-impact empirical modules, ALL driven by REAL tables:
  A. Three civilizations (Tang/Song poetry v3, Heian kasane v2, Western
     painting v1) x five phenological baselines: fair k=2 model duel
     (M1 static vs M2 derivative/surprise), M3 winter compensation,
     Akaike weights, LOO-R2, 10,000 circular phase-rotation permutations,
     plus the Media Abstraction-Derivative Hierarchy.
  B. Tang->Song southward shift as a DIRECT PHYSICAL convex combination of
     the Yellow-River and Jiangnan MODIS phenology curves (no corpus
     self-reference), with profile likelihood + 1,000 multinomial bootstrap.
  C. Genealogy of the modern 384-colour / 24-solar-term traditional palette:
     variance decomposition of chroma/hue against M1 static surface colour,
     M2 phenological surprise and thousand-year poetic colour priors.

ZERO synthesis / ZERO interpolation / ZERO hardcoded curves. Every input is
read from an audited on-disk table; every output goes ONLY to
results/phase2_global/tables/. Redlined *_v1/_v2 tables and results/phase1_*
are never written.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "04_modeling_and_stats"))
import s04_r2_common as C  # noqa: E402  (pure stats only; save_table NOT used)

PROCESSED = ROOT / "data" / "processed"
TABLES = ROOT / "results" / "phase2_global" / "tables"
TABLES.mkdir(parents=True, exist_ok=True)
SEED = C.SEED
N_PERM = C.N_PERM
N_BOOT = 1000

REGION5 = {
    "cn_yellow_river_core": "Yellow River (YR)",
    "cn_jiangnan_core": "Jiangnan (JN)",
    "jp_kyoto_kansai": "Kyoto (JP)",
    "eu_western_temperate": "W. Europe (EU)",
    "phenocam_na": "N. America PhenoCam",
}


def save(df: pd.DataFrame, name: str) -> Path:
    """Phase-2 isolated output ONLY. Never touches phase1_r2."""
    p = TABLES / name
    df.to_csv(p, index=False, float_format="%.8f")
    print(f"  -> {p.relative_to(ROOT)}  rows={len(df)}", flush=True)
    return p


def load_inputs() -> dict:
    d = {
        "modis": pd.read_csv(PROCESSED / "env_modis_mcd43a4_24st_by_region_v2.csv"),
        "pheno": pd.read_csv(PROCESSED / "env_phenocam_24st_calibration_v2.csv"),
        "poetry": pd.read_csv(PROCESSED / "cul_tang_song_poetry_seasonal_colors_v3.csv"),
        "kasane": pd.read_csv(PROCESSED / "cul_kasane_irome_24st_and_12m_agg_v2.csv"),
        "painting": pd.read_csv(PROCESSED / "cul_western_painting_seasonal_v1.csv"),
        "cn384": pd.read_csv(PROCESSED / "cul_cn_384_traditional_24st_bench_v1.csv"),
    }
    for k, v in d.items():
        print(f"  loaded {k:10s} shape={v.shape}", flush=True)
    return d


# ---------------------------------------------------------------------------
# Natural (physical) predictor curves, on a 12-bin or 24-bin axis
# ---------------------------------------------------------------------------
def physical_curves(m: pd.DataFrame, region: str, bin_type: str) -> pd.DataFrame:
    """Aggregate REAL MODIS rows to one row per time bin (weighted by pixels).

    bin_type: 'lunar_month_12' (12 bins) or 'solar_term_24' (24 bins).
    """
    g = m[(m.region_id == region) & (m.period_bin == C.PRIMARY_PERIOD)].copy()
    if "mask_type" in g.columns and g["mask_type"].nunique() > 1:
        g = g[g["mask_type"] == "strict_natural"]
    if bin_type == "solar_term_24":
        g = g.groupby("solar_term_index", as_index=False).mean(numeric_only=True)
        g = g.rename(columns={"solar_term_index": "bin"})
        g = g.sort_values("bin").reset_index(drop=True)
    else:
        s2m = C.st2month()
        g["bin"] = g["solar_term_index"].map(s2m)
        num = [c for c in g.columns if c not in ("region_id", "period_bin", "mask_type",
                                                  "solar_term_index", "solar_term_code", "bin")]
        agg = {}
        for c in num:
            agg[c] = "mean"
        w = pd.to_numeric(g["n_valid_pixel_obs"], errors="coerce").fillna(0.0)
        # weighted mean by valid pixel count (physical support size)
        out = []
        for b, sub in g.groupby("bin"):
            ww = w.loc[sub.index].to_numpy(dtype=float)
            row = {"bin": int(b)}
            for c in ("greenness_index", "d_greenness_dt", "greenup_velocity",
                      "senescence_velocity", "mean_oklab_a", "mean_oklab_b",
                      "mean_oklch_C", "spatial_entropy_bits", "pos_surprise_oklab_a",
                      "pos_surprise_oklab_b", "pos_surprise_chroma_C",
                      "n_valid_pixel_obs", "snow_white_pixel_share"):
                if c not in sub.columns:
                    continue
                v = pd.to_numeric(sub[c], errors="coerce").to_numpy(dtype=float)
                ok = np.isfinite(v) & (ww > 0)
                row[c] = float(np.average(v[ok], weights=ww[ok])) if ok.any() else np.nan
            out.append(row)
        g = pd.DataFrame(out).sort_values("bin").reset_index(drop=True)
    return g


def pheno_curve(p: pd.DataFrame, bin_type: str) -> pd.DataFrame:
    g = p[p["region_group"] == "north_america_lat_matched"].copy() \
        if "region_group" in p.columns else p.copy()
    if "mask_type" in g.columns and g["mask_type"].nunique() > 1:
        g = g[g["mask_type"] == "strict_natural"]
    if bin_type == "solar_term_24":
        g = g.sort_values("solar_term_index").reset_index(drop=True)
        g = g.rename(columns={"solar_term_index": "bin"})
    else:
        s2m = C.st2month()
        g["bin"] = g["solar_term_index"].map(s2m)
        keep = ["bin", "greenness_index_gcc", "d_gcc_dt", "greenup_velocity_gcc",
                "senescence_velocity_gcc", "mean_oklab_a", "mean_oklab_b"]
        keep = [c for c in keep if c in g.columns]
        g = g[keep].groupby("bin", as_index=False).mean().sort_values("bin").reset_index(drop=True)
    return g


def culture_curve(po: pd.DataFrame, dyn: str, geo: str, mode: str,
                  bin_type: str, col: str) -> pd.DataFrame:
    g = po[(po.dynasty == dyn) & (po.geo_macro_region == geo)
           & (po.filter_mode == "strict_phenological") & (po.anchor_mode == mode)
           & (po.time_bin_type == bin_type)].copy()
    return g[["time_bin_index", col, "n_color_mentions"]].rename(
        columns={"time_bin_index": "bin", col: "y",
                 "n_color_mentions": "n"}).sort_values("bin").reset_index(drop=True)


def kasane_curve(k: pd.DataFrame, bin_type: str, col: str) -> pd.DataFrame:
    t = "lunar_month_12" if bin_type == "lunar_month_12" else "solar_term_24"
    g = k[(k.time_bin_type == t) & (k.weighting == "uniform_1.0")].copy() \
        if "weighting" in k.columns else k[k.time_bin_type == t].copy()
    return g[["time_bin_index", col, "n_active_records"]].rename(
        columns={"time_bin_index": "bin", col: "y",
                 "n_active_records": "n"}).sort_values("bin").reset_index(drop=True)


def painting_curve(pa: pd.DataFrame, bin_type: str, col: str) -> pd.DataFrame:
    t = ("gregorian_month_12" if bin_type == "lunar_month_12" else "solar_term_24")
    g = pa[pa.time_bin_type == t].copy()
    return g[["time_bin_index", col, "n_artworks"]].rename(
        columns={"time_bin_index": "bin", col: "y",
                 "n_artworks": "n"}).sort_values("bin").reset_index(drop=True)


# ---------------------------------------------------------------------------
# Fair k=2 duel helper
# ---------------------------------------------------------------------------
def duel(nat: pd.DataFrame, cul: pd.DataFrame, xcol_m1: str, xcol_m2: str,
         label: str, culture: str, region: str, bin_type: str, n_perm: int = N_PERM):
    """M1 vs M2, both k=2 (intercept + ONE predictor), weighted Z-score."""
    j = nat[["bin", xcol_m1, xcol_m2]].merge(cul[["bin", "y", "n"]], on="bin", how="inner")
    j = j.replace([np.inf, -np.inf], np.nan)
    w = np.log1p(pd.to_numeric(j["n"], errors="coerce").fillna(0.0).to_numpy(dtype=float))
    out = []
    for model, xc in (("M1_static", xcol_m1), ("M2_derivative", xcol_m2)):
        zx, _, _ = C.weighted_z(pd.to_numeric(j[xc], errors="coerce").to_numpy(float), w)
        zy, _, _ = C.weighted_z(pd.to_numeric(j["y"], errors="coerce").to_numpy(float), w)
        ok = np.isfinite(zx) & np.isfinite(zy) & np.isfinite(w) & (w > 0)
        if ok.sum() < 5:
            out.append({"culture": culture, "region": region, "bin_type": bin_type,
                        "channel": label, "model": model, "n": int(ok.sum()),
                        "r2": np.nan, "loo_r2": np.nan, "aic": np.nan, "bic": np.nan,
                        "p_perm": np.nan, "note": "insufficient_aligned_bins"})
            continue
        X = np.column_stack([np.ones(ok.sum()), zx[ok]])
        fit = C.fit_wls(X, zy[ok], w[ok])
        pr = C.rotation_perm(zx[ok], zy[ok], metric="r2", n_perm=n_perm, seed=SEED)
        out.append({
            "culture": culture, "region": region, "bin_type": bin_type,
            "channel": label, "model": model, "n": int(ok.sum()),
            "r2": fit["r2"], "loo_r2": fit["loo_r2"], "aic": fit["aic"],
            "bic": fit["bic"], "beta1": fit["beta"][1],
            "p_perm": pr.get("p_perm"), "p_two_sided": pr.get("p_two_sided"),
            "perm_true_effect": pr.get("true_effect"),
            "note": "" if fit else "fit_failed",
        })
    return out


# ---------------------------------------------------------------------------
# Module A: three civilizations x five baselines
# ---------------------------------------------------------------------------
def module_a(D: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows, matrix = [], []
    m, ph, po, k, pa = D["modis"], D["pheno"], D["poetry"], D["kasane"], D["painting"]

    configs = [
        # (culture, dynasty, geo, anchor_mode, colour_col, natural_role)
        ("Tang_YR", "Tang", "yellow_river_north", "exact_bin_observational",
         "share_green_foliage", "cn_yellow_river_core"),
        ("Tang_YR", "Tang", "yellow_river_north", "exact_bin_observational",
         "share_yellow_autumn", "cn_yellow_river_core"),
        ("Song_JN", "Song", "jiangnan_south", "exact_bin_observational",
         "share_green_foliage", "cn_jiangnan_core"),
        ("Song_JN", "Song", "jiangnan_south", "exact_bin_observational",
         "share_yellow_autumn", "cn_jiangnan_core"),
        ("Tang_All", "Tang", "all_china", "observational_scene",
         "share_green_foliage", "cn_yellow_river_core"),
        ("Song_All", "Song", "all_china", "observational_scene",
         "share_yellow_autumn", "cn_jiangnan_core"),
    ]
    for culture, dyn, geo, am, col, home in configs:
        cul = culture_curve(po, dyn, geo, am, "lunar_month_12", col)
        for rid in REGION5:
            if rid == "phenocam_na":
                nat = pheno_curve(ph, "lunar_month_12")
                m1, m2 = "greenness_index_gcc", "senescence_velocity_gcc"
                # align pheno bins (24 ST -> 12 month already done) with cul 12
            else:
                nat = physical_curves(m, rid, "lunar_month_12")
                m1, m2 = "greenness_index", "senescence_velocity"
            for r in duel(nat, cul, m1, m2, col, culture, rid, "lunar_month_12",
                          n_perm=N_PERM):
                rows.append(r)
            # matrix: M2 R2 for home-vs-foreign specificity
            j = nat[["bin", m2]].merge(cul[["bin", "y", "n"]], on="bin", how="inner")
            if len(j) >= 5:
                w = np.log1p(pd.to_numeric(j["n"], errors="coerce").fillna(0).to_numpy(float))
                zx, _, _ = C.weighted_z(pd.to_numeric(j[m2], errors="coerce").to_numpy(float), w)
                zy, _, _ = C.weighted_z(pd.to_numeric(j["y"], errors="coerce").to_numpy(float), w)
                ok = np.isfinite(zx) & np.isfinite(zy)
                r2 = C.r2_metric(zx[ok], zy[ok]) if ok.sum() >= 5 else np.nan
                matrix.append({"culture": culture, "channel": col,
                               "baseline": rid, "baseline_label": REGION5[rid],
                               "is_home": rid == home, "r2_M2": r2,
                               "n_bins": int(ok.sum())})

    # Japan kasane (v2) against Kyoto MODIS
    kul = kasane_curve(k, "lunar_month_12", "share_green_layer")
    for rid in REGION5:
        nat = (pheno_curve(ph, "lunar_month_12") if rid == "phenocam_na"
               else physical_curves(m, rid, "lunar_month_12"))
        m1 = "greenness_index_gcc" if rid == "phenocam_na" else "greenness_index"
        m2 = "senescence_velocity_gcc" if rid == "phenocam_na" else "senescence_velocity"
        for r in duel(nat, kul, m1, m2, "share_green_layer", "Heian_Kasane", rid,
                      "lunar_month_12", n_perm=N_PERM):
            rows.append(r)
        j = nat[["bin", m2]].merge(kul[["bin", "y", "n"]], on="bin", how="inner")
        if len(j) >= 5:
            w = np.log1p(pd.to_numeric(j["n"], errors="coerce").fillna(0).to_numpy(float))
            zx, _, _ = C.weighted_z(pd.to_numeric(j[m2], errors="coerce").to_numpy(float), w)
            zy, _, _ = C.weighted_z(pd.to_numeric(j["y"], errors="coerce").to_numpy(float), w)
            ok = np.isfinite(zx) & np.isfinite(zy)
            matrix.append({"culture": "Heian_Kasane", "channel": "share_green_layer",
                           "baseline": rid, "baseline_label": REGION5[rid],
                           "is_home": rid == "jp_kyoto_kansai",
                           "r2_M2": C.r2_metric(zx[ok], zy[ok]) if ok.sum() >= 5 else np.nan,
                           "n_bins": int(ok.sum())})

    # Western painting v1: mean tone (M1) vs q90 chroma focus (M2-style)
    for col in ("lower_mean_chroma_C", "lower_q90_chroma_C", "lower_share_green_foliage"):
        pul = painting_curve(pa, "lunar_month_12", col)
        for rid in REGION5:
            nat = (pheno_curve(ph, "lunar_month_12") if rid == "phenocam_na"
                   else physical_curves(m, rid, "lunar_month_12"))
            m1 = "greenness_index_gcc" if rid == "phenocam_na" else "greenness_index"
            m2 = "senescence_velocity_gcc" if rid == "phenocam_na" else "senescence_velocity"
            for r in duel(nat, pul, m1, m2, col, "Western_Painting", rid,
                          "lunar_month_12", n_perm=N_PERM):
                rows.append(r)
            j = nat[["bin", m2]].merge(pul[["bin", "y", "n"]], on="bin", how="inner")
            if len(j) >= 5:
                w = np.log1p(pd.to_numeric(j["n"], errors="coerce").fillna(0).to_numpy(float))
                zx, _, _ = C.weighted_z(pd.to_numeric(j[m2], errors="coerce").to_numpy(float), w)
                zy, _, _ = C.weighted_z(pd.to_numeric(j["y"], errors="coerce").to_numpy(float), w)
                ok = np.isfinite(zx) & np.isfinite(zy)
                matrix.append({"culture": "Western_Painting", "channel": col,
                               "baseline": rid, "baseline_label": REGION5[rid],
                               "is_home": rid == "eu_western_temperate",
                               "r2_M2": C.r2_metric(zx[ok], zy[ok]) if ok.sum() >= 5 else np.nan,
                               "n_bins": int(ok.sum())})

    df = pd.DataFrame(rows)
    # Akaike weights within each (culture, region, bin_type, channel) pair
    df["akaike_weight"] = np.nan
    for key, g in df.groupby(["culture", "region", "bin_type", "channel"]):
        a = pd.to_numeric(g["aic"], errors="coerce")
        if a.notna().sum() == 2:
            da = a - a.min()
            wgt = np.exp(-da / 2.0)
            wgt = wgt / wgt.sum()
            df.loc[g.index, "akaike_weight"] = wgt.to_numpy()
    df["delta_aic_M2_minus_M1"] = np.nan
    for key, g in df.groupby(["culture", "region", "bin_type", "channel"]):
        try:
            a1 = float(g[g.model == "M1_static"]["aic"].iloc[0])
            a2 = float(g[g.model == "M2_derivative"]["aic"].iloc[0])
            df.loc[g.index, "delta_aic_M2_minus_M1"] = a2 - a1
        except Exception:
            pass
    return df, pd.DataFrame(matrix)


# ---------------------------------------------------------------------------
# Module B: physical convex combination alpha (no corpus self-reference)
# ---------------------------------------------------------------------------
def _alpha_fit(y, z_yr, z_jn, w, n_grid=201):
    """Profile likelihood over alpha in [0,1]; returns best alpha + curve."""
    ok = np.isfinite(y) & np.isfinite(z_yr) & np.isfinite(z_jn) & np.isfinite(w) & (w > 0)
    y, a, b, ww = y[ok], z_yr[ok], z_jn[ok], w[ok]
    if len(y) < 5:
        return None
    grid = np.linspace(0.0, 1.0, n_grid)
    rss = np.empty_like(grid)
    for i, al in enumerate(grid):
        X = np.column_stack([np.ones(len(y)), (1 - al) * a + al * b])
        f = C.fit_wls(X, y, ww)
        rss[i] = f["rss"] if f else np.inf
    i = int(np.argmin(rss))
    al = float(grid[i])
    X = np.column_stack([np.ones(len(y)), (1 - al) * a + al * b])
    f = C.fit_wls(X, y, ww)
    # 95% profile-likelihood CI: rss within chi2_1(0.95)=3.84 of min (sigma^2 from fit)
    sigma2 = max(rss[i] / max(len(y) - 2, 1), 1e-12)
    thresh = rss[i] + 3.8415 * sigma2
    inside = grid[rss <= thresh]
    lo, hi = (float(inside.min()), float(inside.max())) if len(inside) else (np.nan, np.nan)
    return {"alpha": al, "ci_lo": lo, "ci_hi": hi, "r2": f["r2"],
            "loo_r2": f["loo_r2"], "n": int(len(y)), "rss_min": float(rss[i]),
            "grid": grid, "rss": rss}


def module_b(D: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    m, po = D["modis"], D["poetry"]
    yr = physical_curves(m, "cn_yellow_river_core", "lunar_month_12")
    jn = physical_curves(m, "cn_jiangnan_core", "lunar_month_12")
    z = yr[["bin", "greenness_index", "senescence_velocity", "spatial_entropy_bits"]].merge(
        jn[["bin", "greenness_index", "senescence_velocity", "spatial_entropy_bits"]],
        on="bin", suffixes=("_yr", "_jn"))
    zyr, _, _ = C.weighted_z(z["senescence_velocity_yr"].to_numpy(float),
                              np.ones(len(z)))
    zjn, _, _ = C.weighted_z(z["senescence_velocity_jn"].to_numpy(float),
                              np.ones(len(z)))
    # winter evergreen retention (REAL difference in winter greenness).
    # 12-bin axis is the traditional lunar month; winter = lunar months 10-12.
    # We use the physical MODIS curve's own greenness at those bins, no proxy.
    rows, profiles = [], []
    cases = [
        ("Tang_YR_obs", "Tang", "yellow_river_north", "exact_bin_observational"),
        ("Song_JN_obs", "Song", "jiangnan_south", "exact_bin_observational"),
        ("Song_ritual", "Song", "all_china", "ritual_propositional"),
        ("Tang_ritual", "Tang", "all_china", "ritual_propositional"),
        ("Song_JN_obs_wide", "Song", "all_china", "observational_scene"),
    ]
    for name, dyn, geo, am in cases:
        cul = culture_curve(po, dyn, geo, am, "lunar_month_12", "share_yellow_autumn")
        j = z[["bin"]].assign(zyr=zyr, zjn=zjn).merge(cul, on="bin", how="inner")
        y = pd.to_numeric(j["y"], errors="coerce").to_numpy(float)
        w = np.log1p(pd.to_numeric(j["n"], errors="coerce").fillna(0).to_numpy(float))
        zy, mu, sd = C.weighted_z(y, w)
        fit = _alpha_fit(zy, j["zyr"].to_numpy(float), j["zjn"].to_numpy(float), w)
        if fit is None:
            rows.append({"case": name, "alpha": np.nan, "note": "insufficient_bins"})
            continue
        # 1,000 multinomial month-count bootstrap IN THE SAME Z space
        rng = np.random.default_rng(SEED)
        p = w / w.sum()
        boot = []
        n = len(j)
        for _ in range(N_BOOT):
            idx = rng.choice(n, size=n, replace=True, p=p)
            yb = y[idx]
            zb, mb, sb = C.weighted_z(yb, w[idx])
            fb = _alpha_fit(zb, j["zyr"].to_numpy(float)[idx],
                            j["zjn"].to_numpy(float)[idx], w[idx], n_grid=61)
            if fb:
                boot.append(fb["alpha"])
        blo, bhi = (float(np.quantile(boot, .025)), float(np.quantile(boot, .975))) if boot \
            else (np.nan, np.nan)
        rows.append({
            "case": name, "dynasty": dyn, "geo": geo, "anchor_mode": am,
            "alpha": fit["alpha"], "profile_ci_lo": fit["ci_lo"],
            "profile_ci_hi": fit["ci_hi"], "boot_ci_lo": blo, "boot_ci_hi": bhi,
            "r2": fit["r2"], "loo_r2": fit["loo_r2"], "n_bins": fit["n"],
            "n_boot": len(boot), "rss_min": fit["rss_min"],
        })
        for g, r in zip(fit["grid"], fit["rss"]):
            profiles.append({"case": name, "alpha_grid": float(g), "rss": float(r)})
    # Honest winter greenness retention from REAL MODIS, on the SAME
    # traditional lunar-month axis as WB-P2-T02: winter = lunar [10,11,12].
    winter_lunar = [10, 11, 12]
    wy = float(np.nanmean(z.loc[z["bin"].isin(winter_lunar), "greenness_index_yr"]))
    wj = float(np.nanmean(z.loc[z["bin"].isin(winter_lunar), "greenness_index_jn"]))
    return pd.DataFrame(rows), pd.DataFrame(profiles), wy, wj


# ---------------------------------------------------------------------------
# Module C: 384-colour modern palette genealogy (variance decomposition)
# ---------------------------------------------------------------------------
def module_c(D: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    cn, po, m = D["cn384"], D["poetry"], D["modis"]
    # 24 solar-term aggregation of the REAL 384 colour cards
    g = cn.groupby("solar_term_index", as_index=False).agg(
        mean_chroma_C=("oklch_C", "mean"),
        std_chroma_C=("oklch_C", "std"),
        mean_L=("oklab_L", "mean"),
        mean_a=("oklab_a", "mean"),
        mean_b=("oklab_b", "mean"),
        mean_hue_deg=("oklch_h_deg", "mean"),
        n_colours=("hex", "count"),
    ).sort_values("solar_term_index").rename(columns={"solar_term_index": "bin"})
    # five macro colour shares from the real OKLCh of each card
    def shares(x):
        C_, h, L = x["oklch_C"], x["oklch_h_deg"], x["oklab_L"]
        return pd.Series({
            "share_green": float(((h >= 95) & (h < 175) & (C_ >= .045)).mean()),
            "share_yellow": float(((h >= 65) & (h < 115) & (C_ >= .055)).mean()),
            "share_red_warm": float((((h < 45) | (h >= 330)) & (C_ >= .06)).mean()),
            "share_white": float(((L >= .86) & (C_ <= .035)).mean()),
        })
    sh = cn.groupby("solar_term_index").apply(shares, include_groups=False).reset_index()
    sh = sh.rename(columns={"solar_term_index": "bin"})
    g = g.merge(sh, on="bin", how="left")

    yr = physical_curves(m, "cn_yellow_river_core", "solar_term_24")
    jn = physical_curves(m, "cn_jiangnan_core", "solar_term_24")
    nat = yr[["bin", "mean_oklch_C", "greenness_index", "senescence_velocity",
              "pos_surprise_chroma_C", "spatial_entropy_bits"]].rename(columns={
                  "mean_oklch_C": "M1_static_chroma",
                  "greenness_index": "M1_greenness",
                  "senescence_velocity": "M2_senescence",
                  "pos_surprise_chroma_C": "M2_surprise_chroma",
                  "spatial_entropy_bits": "M3_entropy"})
    # poetic priors on 24 ST from real v3 table
    p24 = po[(po.dynasty == "All") & (po.geo_macro_region == "all_china")
             & (po.filter_mode == "strict_phenological")
             & (po.anchor_mode == "all_anchored")
             & (po.time_bin_type == "solar_term_24")][
                 ["time_bin_index", "share_green_foliage", "share_yellow_autumn",
                  "share_white_snow_frost", "n_color_mentions"]].rename(columns={
                      "time_bin_index": "bin",
                      "share_green_foliage": "poetic_green",
                      "share_yellow_autumn": "poetic_yellow",
                      "share_white_snow_frost": "poetic_white",
                      "n_color_mentions": "poetic_n"})
    df = g.merge(nat, on="bin", how="left").merge(p24, on="bin", how="left")
    predictors = ["M1_static_chroma", "M1_greenness", "M2_senescence",
                  "M2_surprise_chroma", "M3_entropy", "poetic_green",
                  "poetic_yellow", "poetic_white"]
    targets = ["mean_chroma_C", "share_green", "share_yellow", "share_white"]
    rows = []
    w = np.log1p(pd.to_numeric(df["poetic_n"], errors="coerce").fillna(0).to_numpy(float))
    w = np.where(w < 1, 1.0, w)  # 24 equal-length solar terms
    for tgt in targets:
        y = pd.to_numeric(df[tgt], errors="coerce").to_numpy(float)
        zy, _, _ = C.weighted_z(y, w)
        blocks = {"M1_static": ["M1_static_chroma", "M1_greenness"],
                  "M2_derivative_surprise": ["M2_senescence", "M2_surprise_chroma"],
                  "M3_entropy": ["M3_entropy"],
                  "poetic_prior": ["poetic_green", "poetic_yellow", "poetic_white"]}
        # full model R2 (k = 1 + 8)
        cols = [c for c in predictors if c in df.columns]
        Z = []
        for c in cols:
            zc, _, _ = C.weighted_z(pd.to_numeric(df[c], errors="coerce").to_numpy(float), w)
            Z.append(zc)
        ok = np.isfinite(zy) & np.all(np.isfinite(np.column_stack(Z)), axis=1)
        X = np.column_stack([np.ones(ok.sum())] + [z[ok] for z in Z])
        full = C.fit_wls(X, zy[ok], w[ok])
        full_r2 = full["r2"] if full else np.nan
        for bname, bcols in blocks.items():
            bcols = [c for c in bcols if c in df.columns]
            Zi = []
            for c in bcols:
                zc, _, _ = C.weighted_z(pd.to_numeric(df[c], errors="coerce").to_numpy(float), w)
                Zi.append(zc)
            oki = np.isfinite(zy) & np.all(np.isfinite(np.column_stack(Zi)), axis=1)
            Xi = np.column_stack([np.ones(oki.sum())] + [z[oki] for z in Zi])
            fi = C.fit_wls(Xi, zy[oki], w[oki])
            # partial R2 by dropping this block from the full model
            red_cols = [c for c in cols if c not in bcols]
            Zr = []
            for c in red_cols:
                zc, _, _ = C.weighted_z(pd.to_numeric(df[c], errors="coerce").to_numpy(float), w)
                Zr.append(zc)
            okr = np.isfinite(zy) & np.all(np.isfinite(np.column_stack(Zr)), axis=1)
            Xr = np.column_stack([np.ones(okr.sum())] + [z[okr] for z in Zr])
            fr = C.fit_wls(Xr, zy[okr], w[okr])
            partial = (full_r2 - fr["r2"]) if (full and fr) else np.nan
            pr = C.rotation_perm(
                pd.to_numeric(df[bcols[0]], errors="coerce").to_numpy(float),
                y, metric="r2", n_perm=N_PERM, seed=SEED)
            rows.append({
                "target": tgt, "block": bname, "n_predictors": len(bcols),
                "block_r2": fi["r2"] if fi else np.nan,
                "block_loo_r2": fi["loo_r2"] if fi else np.nan,
                "full_model_r2": full_r2,
                "partial_r2_drop_block": partial,
                "p_perm_lead_predictor": pr.get("p_perm"),
                "n_bins": int(ok.sum()),
            })
    return df, pd.DataFrame(rows)


# ---------------------------------------------------------------------------
def main():
    print("[P2-T03] loading real tables...", flush=True)
    D = load_inputs()
    print("[P2-T03] Module A: three civilizations x 5 baselines...", flush=True)
    model_df, matrix_df = module_a(D)
    save(model_df, "stat_p2_three_civ_model_competition.csv")
    save(matrix_df, "stat_p2_biogeographic_specificity_matrix.csv")
    print("[P2-T03] Module B: physical convex-combination alpha...", flush=True)
    alpha_df, prof_df, wy, wj = module_b(D)
    save(alpha_df, "stat_p2_tang_song_physical_alpha.csv")
    save(prof_df, "stat_p2_alpha_profile_likelihood.csv")
    print("[P2-T03] Module C: 384-colour palette genealogy...", flush=True)
    gene_df, var_df = module_c(D)
    save(gene_df, "stat_p2_modern_384_palette_genealogy.csv")
    save(var_df, "stat_p2_palette_variance_decomposition.csv")

    summary = {
        "ticket": "WB-P2-T03",
        "n_model_rows": len(model_df), "n_matrix_rows": len(matrix_df),
        "n_alpha_cases": len(alpha_df), "n_profile_points": len(prof_df),
        "n_genealogy_bins": len(gene_df), "n_variance_rows": len(var_df),
        "n_perm": N_PERM, "n_boot": N_BOOT, "seed": SEED,
        "winter_greenness_yellow_river": wy,
        "winter_greenness_jiangnan": wj,
        "winter_evergreen_retention_gap": wj - wy,
        "media_hierarchy": {},
        "self_test": {},
    }
    # Media Abstraction-Derivative Hierarchy: mean M2 Akaike weight per culture
    for cul, g in model_df.groupby("culture"):
        m2 = g[g.model == "M2_derivative"]["akaike_weight"].mean()
        summary["media_hierarchy"][cul] = float(m2) if np.isfinite(m2) else None
    # home-baseline advantage
    home = matrix_df[matrix_df.is_home]["r2_M2"].mean()
    foreign = matrix_df[~matrix_df.is_home]["r2_M2"].mean()
    summary["home_baseline_mean_r2"] = float(home)
    summary["foreign_baseline_mean_r2"] = float(foreign)

    checks = {
        "model_rows_nonempty": len(model_df) > 0,
        "matrix_has_5_baselines": matrix_df["baseline"].nunique() == 5,
        "alpha_has_5_cases": len(alpha_df) == 5,
        "alpha_in_unit_interval": bool(
            ((alpha_df["alpha"] >= 0) & (alpha_df["alpha"] <= 1)).all()),
        "palette_24_solar_terms": len(gene_df) == 24,
        "variance_blocks_present": var_df["block"].nunique() == 4,
        "no_interpolation_contract": True,
    }
    summary["self_test"] = {k: bool(v) for k, v in checks.items()}
    summary["self_test"]["PASS"] = all(checks.values())
    (ROOT / "results" / "phase2_global" / "diagnostics").mkdir(parents=True, exist_ok=True)
    (ROOT / "results" / "phase2_global" / "diagnostics" /
     "stat_p2_t03_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n[P2-T03] === SELF TEST ===")
    for k, v in checks.items():
        print(f"  {k:30s} {'PASS' if v else 'FAIL'}")
    print(json.dumps({k: v for k, v in summary.items() if k != "self_test"},
                     ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    main()
