#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""s03_extended_robustness_suite.py -- Codex-Calibrated Extended Data Robustness Suite.

Computes five Extended Data / Supplementary statistical suites purely from
audited on-disk datasets (zero synthetic data, zero imputation, zero block-bootstrap
inflation):
  0. stat_ext_00_round2_codex_recalibration.csv
     - Exact full-grid masked calendar-shift ranks (1..12 and 1..24) + pre-specified
       weighted model-difference tests on Round 2's 8 groups (v2 all_anchored),
       preserving Round 2 data & fits verbatim while replacing block-bootstrap p-values.
  1. stat_ext_01_fdr_and_24st_sensitivity.csv
     - All 14 Phase-2 native-habitat duels with exact full-grid shift ranks,
       within-bin count/canvas bootstrap 95% CIs on Delta R^2_w = R^2_w(M2) - R^2_w(M1),
       paired weighted loss HAC/Wilcoxon tests, BH-FDR q-values, and T=24 solar-term duels.
  2. stat_ext_02_painting_strata_robustness.csv
     - Western European painting strata: Pre-1860 Studio (n=122) vs 1860-1923 Plein-Air (n=261),
       Explicit single-month titles (n=104), and Full-canvas vs Lower-ground layers.
  3. stat_ext_03_artwork_level_winter_homeostasis.csv
     - Individual artwork-level (N=416 canvases) Winter vs Summer & 4-season tests.
  4. stat_ext_04_climate_epoch_invariance.csv
     - Multi-decadal MODIS climate-warming robustness (2001_2008, 2009_2016, 2017_2025).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "00_utils"))
sys.path.insert(0, str(ROOT / "scripts" / "04_modeling_and_stats"))
sys.path.insert(0, str(ROOT / "scripts" / "05_phase2_global"))
import s04_r2_common as C  # noqa: E402
import s01_three_civilizations_and_modern_trace as S01  # noqa: E402

INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
TABLES = ROOT / "results" / "phase2_global" / "tables"
DIAG = ROOT / "results" / "phase2_global" / "diagnostics"

MONTH_MAP = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}
SEASON_MONTHS = {
    "spring": [3, 4, 5],
    "summer": [6, 7, 8],
    "autumn": [9, 10, 11],
    "winter": [12, 1, 2],
}


def bh_fdr(pvals: np.ndarray) -> np.ndarray:
    p = np.asarray(pvals, dtype=float)
    ok = np.isfinite(p)
    out = np.full_like(p, np.nan)
    if not ok.any():
        return out
    pv = p[ok]
    n = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    q = ranked * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    tmp = np.empty_like(q)
    tmp[order] = q
    out[ok] = tmp
    return out


def _w_m2(d0: dict, d1: dict) -> float:
    daic = float(d1["aic"] - d0["aic"])
    return float(1.0 / (1.0 + np.exp(np.clip(0.5 * daic, -50.0, 50.0))))


def parse_artwork_months(row) -> list[int]:
    ms = str(row.get("matched_months", "") or row.get("anchor_months", "")).strip()
    out = []
    for tok in ms.replace("[", "").replace("]", "").split(","):
        tok = tok.strip()
        if tok.isdigit():
            v = int(tok)
            if 1 <= v <= 12:
                out.append(v)
    if out:
        return out
    tok = str(row.get("anchor_token", "")).strip().lower()
    if tok in MONTH_MAP:
        return [MONTH_MAP[tok]]
    if tok in SEASON_MONTHS:
        return SEASON_MONTHS[tok]
    return []


def suite_00_round2_codex_recalibration() -> pd.DataFrame:
    """Exact full-grid masked shift recalibration of Round 2's 8 groups (v2 table)."""
    T_v2 = C.load_tables()
    settings = [
        ("Tang_yellow_river", "Tang", "yellow_river_north", "cn_yellow_river_core"),
        ("Song_jiangnan", "Song", "jiangnan_south", "cn_jiangnan_core"),
        ("Tang_all_china", "Tang", "all_china", "cn_yellow_river_core"),
        ("Song_all_china", "Song", "all_china", "cn_jiangnan_core"),
    ]
    rows = []
    for btype, Tgrid, min_n in [("lunar_month_12", 12, 1), ("solar_term_24", 24, 5)]:
        for name, dyn, geo, rid in settings:
            nat = C.modis_bins(T_v2["modis"], rid, btype)
            for ch, ycol, m1col, m1sign, m2col in [
                ("green_share_surprise", "share_green_foliage", "greenness_index", 1.0, "pos_surprise_chroma_C"),
                ("yellow_share_senescence", "share_yellow_autumn", "greenness_index", -1.0, "senescence_velocity"),
            ]:
                b, y, n = C.poetry_bins(T_v2["poetry"], dyn, geo, "strict_phenological", "all_anchored", btype, ycol)
                grid = pd.DataFrame({"bin": np.arange(1, Tgrid + 1)})
                ng = grid.merge(nat, on="bin", how="left").sort_values("bin")
                cg = grid.merge(pd.DataFrame({"bin": b, "y": y, "n": n}), on="bin", how="left").sort_values("bin")
                yv = cg["y"].to_numpy(float)
                nv = cg["n"].fillna(0.0).to_numpy(float)
                mask = np.isfinite(yv) & (nv >= min_n)
                if int(mask.sum()) < 6:
                    rows.append({
                        "round2_group": name, "dynasty": dyn, "geo": geo, "anchor_mode": "all_anchored",
                        "bin_type": btype, "grid_T": Tgrid, "channel": ch, "n_aligned": int(mask.sum()),
                        "wR2_M1": np.nan, "wR2_M2": np.nan, "unweighted_R2_M2": np.nan,
                        "delta_wR2_M2_minus_M1": np.nan, "delta_AIC_M2_minus_M1": np.nan,
                        "shift_rank_wR2_M2": np.nan, "p_shift_exact_M2": np.nan,
                        "shift_rank_diff_wR2": np.nan, "p_shift_diff_exact": np.nan,
                        "p_diff_hac": np.nan, "note": "insufficient_bins_lt_6",
                    })
                    continue

                wv = np.where(mask, np.log1p(nv), 0.0)
                wn = np.log1p(np.maximum(ng["n"].fillna(0.0).to_numpy(float), 0.0))
                x1_raw = m1sign * ng[m1col].to_numpy(float)
                x2_raw = ng[m2col].to_numpy(float)
                zy, _, _ = C.weighted_z(yv, wv)

                def eval_s(xraw, s):
                    xs = np.roll(xraw, s)
                    wns = np.roll(wn, s)
                    zx, _, _ = C.weighted_z(xs[mask], wns[mask])
                    X = np.column_stack([np.ones(int(mask.sum())), zx])
                    f = C.fit_wls(X, zy[mask], wv[mask])
                    yhat = X @ np.asarray(f["beta"], dtype=float)
                    err2 = wv[mask] * (zy[mask] - yhat) ** 2
                    r2_unw = C.r2_metric(xs[mask], zy[mask])
                    return f["r2"], r2_unw, f["aic"], err2

                s1 = [eval_s(x1_raw, s) for s in range(Tgrid)]
                s2 = [eval_s(x2_raw, s) for s in range(Tgrid)]
                w1, _, aic1, e1 = s1[0]
                w2, u2, aic2, e2 = s2[0]
                rk_w2 = int(sum(1 for v in s2 if v[0] >= w2 - 1e-12))
                rk_diff = int(sum(1 for s in range(Tgrid) if (s2[s][0] - s1[s][0]) >= (w2 - w1) - 1e-12))
                dt = e1 - e2
                dbar = float(np.mean(dt))
                dc = dt - dbar
                g0 = float(np.mean(dc * dc))
                g1 = float(np.mean(dc[1:] * dc[:-1])) if len(dt) > 2 else 0.0
                lrv = max(g0 + g1, 0.25 * g0, 1e-15)
                p_hac = float(2.0 * stats.norm.sf(abs(dbar / np.sqrt(lrv / len(dt)))))

                rows.append({
                    "round2_group": name, "dynasty": dyn, "geo": geo, "anchor_mode": "all_anchored",
                    "bin_type": btype, "grid_T": Tgrid, "channel": ch, "n_aligned": int(mask.sum()),
                    "wR2_M1": w1, "wR2_M2": w2, "unweighted_R2_M2": u2,
                    "delta_wR2_M2_minus_M1": w2 - w1, "delta_AIC_M2_minus_M1": aic2 - aic1,
                    "shift_rank_wR2_M2": rk_w2, "p_shift_exact_M2": float(rk_w2 / Tgrid),
                    "shift_rank_diff_wR2": rk_diff, "p_shift_diff_exact": float(rk_diff / Tgrid),
                    "p_diff_hac": p_hac, "note": "",
                })
    out = pd.DataFrame(rows)
    out.to_csv(TABLES / "stat_ext_00_round2_codex_recalibration.csv", index=False)
    return out


def _bootstrap_delta_r2_poetry(nat_full, cul_df, m1_col, m2_col, n_boot=2000, seed=20261203):
    grid = pd.DataFrame({"bin": np.arange(1, 13)})
    ng = grid.merge(nat_full[["bin", m1_col, m2_col]], on="bin", how="left").sort_values("bin")
    cg = grid.merge(cul_df[["bin", "y", "n"]], on="bin", how="left").sort_values("bin")
    x1 = pd.to_numeric(ng[m1_col], errors="coerce").to_numpy(float)
    x2 = pd.to_numeric(ng[m2_col], errors="coerce").to_numpy(float)
    y = pd.to_numeric(cg["y"], errors="coerce").to_numpy(float)
    nc = pd.to_numeric(cg["n"], errors="coerce").fillna(0.0).to_numpy(float)
    mask = np.isfinite(y) & (nc > 0) & np.isfinite(x1) & np.isfinite(x2)
    w = np.where(mask, np.log1p(nc), 0.0)
    zx1, _, _ = C.weighted_z(x1, w)
    zx2, _, _ = C.weighted_z(x2, w)
    X1 = np.column_stack([np.ones(int(mask.sum())), zx1[mask]])
    X2 = np.column_stack([np.ones(int(mask.sum())), zx2[mask]])
    rng = np.random.default_rng(seed)
    p_clip = np.clip(np.nan_to_num(y, nan=0.0), 0.0, 1.0)
    n_int = np.maximum(nc.astype(int), 1)
    boots = []
    for _ in range(n_boot):
        yb = np.where(mask, rng.binomial(n_int, p_clip) / n_int, np.nan)
        zyb, _, _ = C.weighted_z(yb, w)
        f1 = C.fit_wls(X1, zyb[mask], w[mask])
        f2 = C.fit_wls(X2, zyb[mask], w[mask])
        if f1 and f2:
            boots.append(f2["r2"] - f1["r2"])
    return (float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))) if boots else (np.nan, np.nan)


def suite_01_fdr_and_24st(D: dict) -> pd.DataFrame:
    md = pd.read_csv(TABLES / "stat_p2_three_civ_model_competition.csv")
    home = {
        "Tang_YR": "cn_yellow_river_core",
        "Song_JN": "cn_jiangnan_core",
        "Tang_All": "cn_yellow_river_core",
        "Song_All": "cn_jiangnan_core",
        "Song_Exact": "cn_jiangnan_core",
        "Heian_Kasane": "jp_kyoto_kansai",
        "Western_Painting": "eu_western_temperate",
    }
    sub12 = md[md.apply(lambda r: r["region"] == home.get(r["culture"]), axis=1)].copy()
    rows = []
    grouped = list(sub12.groupby(["culture", "channel"], sort=False))
    diff_p = []
    duel_records = []

    poetry_meta = {
        "Tang_YR": ("Tang", "yellow_river_north", "observational_scene"),
        "Song_JN": ("Song", "jiangnan_south", "observational_scene"),
        "Tang_All": ("Tang", "all_china", "observational_scene"),
        "Song_All": ("Song", "all_china", "observational_scene"),
        "Song_Exact": ("Song", "all_china", "exact_bin_observational"),
    }

    for (cul, ch), grp in grouped:
        m1 = grp[grp["model"] == "M1_static"].iloc[0]
        m2 = grp[grp["model"] == "M2_derivative"].iloc[0]
        win = m2 if m2["aic"] < m1["aic"] else m1
        diff_p.append(float(win["p_diff_hac"]))
        ci_lo, ci_hi = np.nan, np.nan
        if cul in poetry_meta:
            dyn, geo, am = poetry_meta[cul]
            role = "spring_green" if "green" in ch else "autumn_yellow"
            nat = S01.physical_curves(D["modis"], win["region"], "lunar_month_12")
            cdf = S01.culture_curve(D["poetry"], dyn, geo, am, "lunar_month_12", ch)
            m1c, m2c = S01._homologous_predictors(role, win["region"], pure_velocity=False)
            ci_lo, ci_hi = _bootstrap_delta_r2_poetry(nat, cdf, m1c, m2c)
        duel_records.append((cul, ch, m1, m2, win, ci_lo, ci_hi))

    qvals = bh_fdr(np.array(diff_p))
    for (cul, ch, m1, m2, win, ci_lo, ci_hi), qv in zip(duel_records, qvals):
        rows.append({
            "resolution": "12_bins_primary",
            "culture": cul,
            "region": win["region"],
            "channel": ch,
            "n_bins": int(win["n"]),
            "r2_M1": float(m1["r2"]),
            "loo_r2_M1": float(m1["loo_r2"]),
            "r2_M2": float(m2["r2"]),
            "loo_r2_M2": float(m2["loo_r2"]),
            "delta_wR2_M2_minus_M1": float(m2["delta_wR2_M2_minus_M1"]),
            "delta_wR2_boot_ci_lo": ci_lo,
            "delta_wR2_boot_ci_hi": ci_hi,
            "delta_aic_M2_minus_M1": float(m2["delta_aic_M2_minus_M1"]),
            "w_M2": float(m2["akaike_weight"]),
            "winning_model": str(win["model"]),
            "shift_rank_winner": int(win["shift_rank_wR2"]),
            "n_shifts": int(win["n_shifts"]),
            "p_shift_exact_winner": float(win["p_shift_exact"]),
            "shift_rank_diff_wR2": int(win["shift_rank_diff_wR2"]),
            "p_shift_diff_exact": float(win["p_shift_diff_exact"]),
            "p_diff_hac": float(win["p_diff_hac"]),
            "p_diff_wilcoxon": float(win["p_diff_wilcoxon"]),
            "q_fdr_bh_diff_hac": float(qv),
        })

    # T = 24 solar-term resolution duels
    m, po, k, pa = D["modis"], D["poetry"], D["kasane"], D["painting"]
    st24_specs = [
        ("Tang_All_anchored", "Tang", "all_china", "all_anchored", "cn_yellow_river_core", "share_yellow_autumn", "autumn_yellow", False),
        ("Song_All_anchored", "Song", "all_china", "all_anchored", "cn_jiangnan_core", "share_green_foliage", "spring_green", False),
        ("Song_All_anchored", "Song", "all_china", "all_anchored", "cn_jiangnan_core", "share_yellow_autumn", "autumn_yellow", False),
        ("Song_All_obs", "Song", "all_china", "observational_scene", "cn_jiangnan_core", "share_green_foliage", "spring_green", False),
        ("Song_All_obs", "Song", "all_china", "observational_scene", "cn_jiangnan_core", "share_yellow_autumn", "autumn_yellow", False),
        ("Song_Exact", "Song", "all_china", "exact_bin_observational", "cn_jiangnan_core", "share_green_foliage", "spring_green", False),
        ("Song_Exact", "Song", "all_china", "exact_bin_observational", "cn_jiangnan_core", "share_yellow_autumn", "autumn_yellow", False),
    ]
    st_duels = []
    for cname, dyn, geo, am, rid, col, role, pv in st24_specs:
        nat = S01.physical_curves(m, rid, "solar_term_24")
        cul = S01.culture_curve(po, dyn, geo, am, "solar_term_24", col)
        m1n, m2n = S01._homologous_predictors(role, rid, pure_velocity=pv)
        du = S01.duel(nat, cul, m1n, m2n, col, cname, rid, "solar_term_24")
        if len(du) == 2 and np.isfinite(du[0]["r2"]):
            st_duels.append((cname, col, rid, du[0], du[1]))

    nat_ky = S01.physical_curves(m, "jp_kyoto_kansai", "solar_term_24")
    kul24 = S01.kasane_curve(k, "solar_term_24", "share_green_layer")
    m1n, m2n = S01._homologous_predictors("spring_green", "jp_kyoto_kansai", pure_velocity=True)
    du_k = S01.duel(nat_ky, kul24, m1n, m2n, "share_green_layer", "Heian_Kasane", "jp_kyoto_kansai", "solar_term_24")
    st_duels.append(("Heian_Kasane", "share_green_layer", "jp_kyoto_kansai", du_k[0], du_k[1]))

    nat_eu = S01.physical_curves(m, "eu_western_temperate", "solar_term_24")
    for col, role in [("lower_share_green_foliage", "spring_green"), ("lower_share_white_snow", "winter_snow")]:
        pul24 = S01.painting_curve(pa, "solar_term_24", col)
        m1n, m2n = S01._homologous_predictors(role, "eu_western_temperate", pure_velocity=True)
        du_p = S01.duel(nat_eu, pul24, m1n, m2n, col, "Western_Painting", "eu_western_temperate", "solar_term_24")
        st_duels.append(("Western_Painting", col, "eu_western_temperate", du_p[0], du_p[1]))

    p24 = [float(d1["p_diff_hac"]) for _, _, _, d0, d1 in st_duels]
    q24 = bh_fdr(np.array(p24))
    for (cname, col, rid, d0, d1), qv in zip(st_duels, q24):
        win = d1 if d1["aic"] < d0["aic"] else d0
        rows.append({
            "resolution": "24_solar_terms",
            "culture": cname,
            "region": rid,
            "channel": col,
            "n_bins": int(win["n"]),
            "r2_M1": float(d0["r2"]),
            "loo_r2_M1": float(d0["loo_r2"]),
            "r2_M2": float(d1["r2"]),
            "loo_r2_M2": float(d1["loo_r2"]),
            "delta_wR2_M2_minus_M1": float(d1["delta_wR2_M2_minus_M1"]),
            "delta_wR2_boot_ci_lo": np.nan,
            "delta_wR2_boot_ci_hi": np.nan,
            "delta_aic_M2_minus_M1": float(d1["aic"] - d0["aic"]),
            "w_M2": _w_m2(d0, d1),
            "winning_model": str(win["model"]),
            "shift_rank_winner": int(win["shift_rank_wR2"]),
            "n_shifts": int(win["n_shifts"]),
            "p_shift_exact_winner": float(win["p_shift_exact"]),
            "shift_rank_diff_wR2": int(win["shift_rank_diff_wR2"]),
            "p_shift_diff_exact": float(win["p_shift_diff_exact"]),
            "p_diff_hac": float(win["p_diff_hac"]),
            "p_diff_wilcoxon": float(win["p_diff_wilcoxon"]),
            "q_fdr_bh_diff_hac": float(qv),
        })

    out = pd.DataFrame(rows)
    out.to_csv(TABLES / "stat_ext_01_fdr_and_24st_sensitivity.csv", index=False)
    return out


def _agg_painting_subset(df_sub: pd.DataFrame, col: str) -> pd.DataFrame:
    bucket = {m: [] for m in range(1, 13)}
    for _, row in df_sub.iterrows():
        ms = parse_artwork_months(row)
        val = pd.to_numeric(row.get(col, np.nan), errors="coerce")
        px = pd.to_numeric(row.get("n_valid_pixels", 1.0), errors="coerce")
        if not ms or not np.isfinite(val):
            continue
        w = float(max(px, 1.0))
        for m_idx in ms:
            bucket[m_idx].append((float(val), w))
    rows = []
    for m_idx in range(1, 13):
        items = bucket[m_idx]
        if not items:
            rows.append({"bin": m_idx, "y": np.nan, "n": 0.0})
        else:
            vals = np.array([x[0] for x in items])
            ws = np.array([x[1] for x in items])
            rows.append({"bin": m_idx, "y": float(np.sum(vals * ws) / np.sum(ws)), "n": float(len(items))})
    return pd.DataFrame(rows)


def suite_02_painting_strata(D: dict) -> pd.DataFrame:
    raw = pd.read_csv(INTERIM / "western_painting_artwork_level_v1.csv")
    ok = raw[raw["status"] == "OK"].copy()
    ok["yr"] = pd.to_numeric(ok["year"], errors="coerce")
    nat_eu = S01.physical_curves(D["modis"], "eu_western_temperate", "gregorian_month_12")

    strata = [
        ("All_Clean_Paintings (N=416)", ok),
        ("Pre1860_Studio_Academic (1520-1859, n=122)", ok[ok["yr"] < 1860]),
        ("Post1860_PleinAir_Impressionist (1860-1923, n=261)", ok[ok["yr"] >= 1860]),
        ("Explicit_Single_Month_Only (n=104)", ok[ok["anchor_precision"] == "explicit_month"]),
    ]
    channels = [
        ("lower_share_white_snow", "winter_snow", "Lower ground winter snow"),
        ("lower_share_green_foliage", "spring_green", "Lower ground green foliage"),
        ("full_share_white_snow", "winter_snow", "Full canvas winter snow"),
        ("full_share_green_foliage", "spring_green", "Full canvas green foliage"),
    ]
    rows = []
    for sname, sdf in strata:
        for col, role, clab in channels:
            if col.startswith("full_") and "All_Clean" not in sname:
                continue
            pul = _agg_painting_subset(sdf, col)
            m1n, m2n = S01._homologous_predictors(role, "eu_western_temperate", pure_velocity=True)
            du = S01.duel(nat_eu, pul, m1n, m2n, col, sname, "eu_western_temperate", "gregorian_month_12")
            if len(du) == 2:
                d0, d1 = du[0], du[1]
                rows.append({
                    "stratum": sname,
                    "n_artworks": int(len(sdf)),
                    "channel": col,
                    "channel_label": clab,
                    "n_months_filled": int(d0["n"]),
                    "r2_M1_state": float(d0["r2"]),
                    "loo_r2_M1_state": float(d0["loo_r2"]),
                    "r2_M2_velocity": float(d1["r2"]),
                    "loo_r2_M2_velocity": float(d1["loo_r2"]),
                    "delta_aic_M2_minus_M1": float(d1["aic"] - d0["aic"]),
                    "w_M1_state": 1.0 - _w_m2(d0, d1),
                    "w_M2_velocity": _w_m2(d0, d1),
                    "shift_rank_M1": int(d0["shift_rank_wR2"]),
                    "p_shift_exact_M1": float(d0["p_shift_exact"]),
                    "p_diff_hac": float(d0["p_diff_hac"]),
                })
    out = pd.DataFrame(rows)
    out.to_csv(TABLES / "stat_ext_02_painting_strata_robustness.csv", index=False)
    return out


def suite_03_artwork_winter_homeostasis() -> pd.DataFrame:
    raw = pd.read_csv(INTERIM / "western_painting_artwork_level_v1.csv")
    ok = raw[raw["status"] == "OK"].copy()

    def assign_primary_season(row) -> str:
        ms = parse_artwork_months(row)
        if not ms:
            return "unknown"
        s_counts = {s: sum(1 for m in ms if m in mlist) for s, mlist in SEASON_MONTHS.items()}
        best_s, best_c = max(s_counts.items(), key=lambda kv: kv[1])
        return best_s if best_c > 0 else "unknown"

    ok["season_4"] = ok.apply(assign_primary_season, axis=1)
    ok["yr"] = pd.to_numeric(ok["year"], errors="coerce")

    metrics = [
        ("lower_spatial_entropy_bits", "Ground-layer chromatic entropy H_t (bits)"),
        ("full_intra_painting_contrast_de", "Whole-canvas contrast dE_90-10 (OKLab)"),
        ("lower_intra_painting_contrast_de", "Ground-layer contrast dE_90-10 (OKLab)"),
        ("lower_share_white_snow", "Ground-layer snow pixel share"),
        ("lower_share_green_foliage", "Ground-layer green foliage share"),
    ]
    subsets = [
        ("All_Clean (N=416)", ok),
        ("Pre1860_Studio (n=122)", ok[ok["yr"] < 1860]),
        ("Post1860_PleinAir (n=261)", ok[ok["yr"] >= 1860]),
        ("Explicit_Month_Only (n=104)", ok[ok["anchor_precision"] == "explicit_month"]),
    ]

    rng = np.random.default_rng(20261203)
    rows = []
    for sub_name, sdf in subsets:
        win = sdf[sdf["season_4"] == "winter"]
        sumr = sdf[sdf["season_4"] == "summer"]
        for col, mlab in metrics:
            if sub_name != "All_Clean (N=416)" and col not in ("lower_spatial_entropy_bits", "full_intra_painting_contrast_de", "lower_intra_painting_contrast_de"):
                continue
            vw = pd.to_numeric(win[col], errors="coerce").dropna().to_numpy(float)
            vs = pd.to_numeric(sumr[col], errors="coerce").dropna().to_numpy(float)
            groups4 = [
                pd.to_numeric(sdf[sdf["season_4"] == s][col], errors="coerce").dropna().to_numpy(float)
                for s in ("spring", "summer", "autumn", "winter")
            ]
            groups4 = [g for g in groups4 if len(g) >= 2]
            _, kw_p = stats.kruskal(*groups4) if len(groups4) >= 2 else (np.nan, np.nan)
            _, mw_p = stats.mannwhitneyu(vw, vs, alternative="two-sided") if (len(vw) >= 3 and len(vs) >= 3) else (np.nan, np.nan)
            _, welch_p = stats.ttest_ind(vw, vs, equal_var=False) if (len(vw) >= 3 and len(vs) >= 3) else (np.nan, np.nan)

            mw_mean, ms_mean = float(np.mean(vw)), float(np.mean(vs))
            pct_change = (mw_mean - ms_mean) / max(abs(ms_mean), 1e-12) * 100.0
            pooled_sd = np.sqrt((np.var(vw, ddof=1) + np.var(vs, ddof=1)) / 2.0) if (len(vw) > 1 and len(vs) > 1) else np.nan
            cohen_d = float((mw_mean - ms_mean) / pooled_sd) if (pooled_sd and pooled_sd > 1e-12) else np.nan

            boots = []
            for _ in range(2000):
                bw = rng.choice(vw, size=len(vw), replace=True).mean()
                bs = rng.choice(vs, size=len(vs), replace=True).mean()
                boots.append((bw - bs) / max(abs(bs), 1e-12) * 100.0)
            ci_lo, ci_hi = float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))

            rows.append({
                "stratum": sub_name, "metric": col, "metric_label": mlab,
                "n_winter": int(len(vw)), "n_summer": int(len(vs)),
                "summer_mean": ms_mean, "summer_sd": float(np.std(vs, ddof=1)),
                "winter_mean": mw_mean, "winter_sd": float(np.std(vw, ddof=1)),
                "winter_vs_summer_pct": pct_change,
                "pct_boot_ci_lo": ci_lo, "pct_boot_ci_hi": ci_hi,
                "cohen_d": cohen_d, "mannwhitney_p": float(mw_p),
                "welch_p": float(welch_p), "kruskal_4season_p": float(kw_p),
            })
    out = pd.DataFrame(rows)
    out.to_csv(TABLES / "stat_ext_03_artwork_level_winter_homeostasis.csv", index=False)
    return out


def suite_04_climate_epochs(D: dict) -> pd.DataFrame:
    m_all, po, pa = D["modis"], D["poetry"], D["painting"]
    epochs = ["2001_2008", "2009_2016", "2017_2025", "2001_2025"]
    rows = []
    ref_jn = m_all[(m_all.region_id == "cn_jiangnan_core") & (m_all.period_bin == "2001_2025")].sort_values("solar_term_index")
    ref_yr = m_all[(m_all.region_id == "cn_yellow_river_core") & (m_all.period_bin == "2001_2025")].sort_values("solar_term_index")

    for ep in epochs:
        m_ep = m_all[m_all["period_bin"] == ep].copy()
        m_ep_compat = m_ep.copy()
        m_ep_compat["period_bin"] = "2001_2025"

        jn_ep = m_ep[m_ep.region_id == "cn_jiangnan_core"].sort_values("solar_term_index")
        yr_ep = m_ep[m_ep.region_id == "cn_yellow_river_core"].sort_values("solar_term_index")
        r_jn_g = float(np.corrcoef(jn_ep["greenness_index"], ref_jn["greenness_index"])[0, 1])
        r_yr_s = float(np.corrcoef(yr_ep["senescence_velocity"], ref_yr["senescence_velocity"])[0, 1])

        nat_jn = S01.physical_curves(m_ep_compat, "cn_jiangnan_core", "lunar_month_12")
        cg = S01.culture_curve(po, "Song", "all_china", "exact_bin_observational", "lunar_month_12", "share_green_foliage")
        cy = S01.culture_curve(po, "Song", "all_china", "exact_bin_observational", "lunar_month_12", "share_yellow_autumn")
        du_g = S01.duel(nat_jn, cg, "greenness_index", "pos_surprise_chroma_C", "share_green_foliage", "Song_Exact", "cn_jiangnan_core", "lunar_month_12")
        du_y = S01.duel(nat_jn, cy, "minus_greenness_index", "senescence_velocity", "share_yellow_autumn", "Song_Exact", "cn_jiangnan_core", "lunar_month_12")

        nat_eu = S01.physical_curves(m_ep_compat, "eu_western_temperate", "gregorian_month_12")
        pw = S01.painting_curve(pa, "gregorian_month_12", "lower_share_white_snow")
        du_w = S01.duel(nat_eu, pw, "snow_white_pixel_share", "greenup_velocity", "lower_share_white_snow", "Western_Painting", "eu_western_temperate", "gregorian_month_12")

        D_ep = dict(D)
        D_ep["modis"] = m_ep_compat
        old_boot = S01.N_BOOT
        S01.N_BOOT = 200
        alpha_df, _, wy, wj = S01.module_b(D_ep)
        S01.N_BOOT = old_boot

        a_rit = float(alpha_df.loc[alpha_df["anchor_mode"] == "ritual_propositional", "alpha"].iloc[0])
        a_tang = float(alpha_df.loc[alpha_df["dynasty"] == "Tang", "alpha"].iloc[0])
        a_song_jn = float(alpha_df.loc[(alpha_df["dynasty"] == "Song") & (alpha_df["geo"] == "jiangnan_south") & (alpha_df["anchor_mode"] == "observational_scene"), "alpha"].iloc[0])
        a_song_all = float(alpha_df.loc[(alpha_df["dynasty"] == "Song") & (alpha_df["geo"] == "all_china") & (alpha_df["anchor_mode"] == "observational_scene"), "alpha"].iloc[0])

        rows.append({
            "modis_epoch": ep,
            "r_with_full_period_JN_G": r_jn_g,
            "r_with_full_period_YR_Vminus": r_yr_s,
            "song_exact_green_w_M2": _w_m2(du_g[0], du_g[1]),
            "song_exact_green_r2_M2": float(du_g[1]["r2"]),
            "song_exact_yellow_w_M2": _w_m2(du_y[0], du_y[1]),
            "song_exact_yellow_r2_M2": float(du_y[1]["r2"]),
            "western_snow_w_M1": 1.0 - _w_m2(du_w[0], du_w[1]),
            "western_snow_r2_M1": float(du_w[0]["r2"]),
            "alpha_song_ritual": a_rit,
            "alpha_tang_obs": a_tang,
            "alpha_song_jn_obs": a_song_jn,
            "alpha_song_all_obs": a_song_all,
            "winter_evergreen_gap_JN_minus_YR": float(wj - wy),
        })

    out = pd.DataFrame(rows)
    out.to_csv(TABLES / "stat_ext_04_climate_epoch_invariance.csv", index=False)
    return out


def main():
    D = S01.load_inputs()
    print("[EXT-0] Running Round-2 Codex 8-group exact full-grid shift recalibration...")
    t0 = suite_00_round2_codex_recalibration()
    print(f"  -> stat_ext_00_round2_codex_recalibration.csv ({len(t0)} rows)")

    print("[EXT-1] Running Phase-2 exact shifts + paired weighted loss tests + T=24...")
    t1 = suite_01_fdr_and_24st(D)
    print(f"  -> stat_ext_01_fdr_and_24st_sensitivity.csv ({len(t1)} rows)")

    print("[EXT-2] Running Western painting era/precision/layer robustness...")
    t2 = suite_02_painting_strata(D)
    print(f"  -> stat_ext_02_painting_strata_robustness.csv ({len(t2)} rows)")

    print("[EXT-3] Running artwork-level (N=416) winter homeostasis tests...")
    t3 = suite_03_artwork_winter_homeostasis()
    print(f"  -> stat_ext_03_artwork_level_winter_homeostasis.csv ({len(t3)} rows)")

    print("[EXT-4] Running multi-decadal MODIS climate epoch invariance...")
    t4 = suite_04_climate_epochs(D)
    print(f"  -> stat_ext_04_climate_epoch_invariance.csv ({len(t4)} rows)")

    sub12 = t1[t1["resolution"] == "12_bins_primary"]
    summary = {
        "n_round2_recal_rows": len(t0),
        "n_fdr_24st_rows": len(t1),
        "n_primary_poetic_top2_diff_shift_rank": int(((sub12["winning_model"] == "M2_derivative") & (sub12["shift_rank_diff_wR2"] <= 2)).sum()),
        "n_primary_duels_hac_p_lt_0_05": int((sub12["p_diff_hac"] < 0.05).sum()),
        "n_painting_strata_rows": len(t2),
        "n_artwork_homeostasis_rows": len(t3),
        "n_climate_epochs": len(t4),
    }
    (DIAG / "stat_ext_robustness_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
