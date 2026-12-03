#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WB-T06 (1/3) | Four competing models, AIC/BIC and circular permutation tests.

Strictly implements docs/02_theoretical_framework_and_models.md:

  M1 Environmental Mean Mirror   -> MODIS mean OKLab (a,b)
  M2 Bayesian Chromatic Surprise-> MODIS top-5% surprise centroid (a,b)
  M3 Entropy-Gated Switch       -> g(H)*M2 + (1-g(H))*Pi_warm,
                                   g = sigmoid(gamma*(H - tau_H)) with
                                   gamma/tau derived from the NATURAL entropy
                                   series only (no cultural fitting -> k=0)
  M4 Five-Elements Symbolic     -> fixed seasonal canonical colours,
                                   no remote-sensing input at all

Two time axes are analysed: the primary 24-solar-term axis and a 12-lunar-month
sensitivity axis (MODIS solar terms are aggregated by (t-1)//2+1).

HONESTY RULES (no fabrication):
  * Bins are paired by intersection of cultural and remote-sensing availability;
    missing bins are NEVER interpolated or imputed.
  *黄河 strict_natural 2001_2025 has only 16/24 populated terms (recorded in QA).
  * n_eff, RMSE and p-values are computed on the paired bins only.
  * All permutation tests use N_PERM = 10000 with the global SEED = 20261202.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "00_utils"))

from s01_color_space_transforms import srgb_hex_to_oklab_cielab  # noqa: E402
from s03_circular_and_permutation_stats import (  # noqa: E402
    SEED, N_PERM, circular_corr, circular_phase_shift_test,
)

PROCESSED = ROOT / "data" / "processed"
TABLES = ROOT / "results" / "phase1_mvp" / "tables"
FIGURES = ROOT / "results" / "phase1_mvp" / "figures"
DIAG = ROOT / "results" / "phase1_mvp" / "diagnostics"

MODIS_CSV = PROCESSED / "env_modis_mcd43a4_24st_by_region_v1.csv"
POETRY_CSV = PROCESSED / "cul_tang_song_poetry_seasonal_colors_v1.csv"
KASANE_CSV = PROCESSED / "cul_kasane_irome_seasonal_palettes_v1.csv"
CN384_CSV = PROCESSED / "cul_cn_384_traditional_24st_bench_v1.csv"
PHENOCAM_CSV = PROCESSED / "env_phenocam_24st_calibration_v1.csv"

AIC_CSV = TABLES / "stat_p1_competing_models_aic_bic.csv"
PRED_CSV = TABLES / "stat_p1_model_predictions.csv"
PERM_JSON = TABLES / "stat_p1_permutation_pvalues_summary.json"

MASK_TYPE = "strict_natural"
PERIOD = "2001_2025"
FILTER_MODE = "metaphor_removed_all"   # primary; strict_phenological in sensitivity
EPS = 1e-12

M4_SEASON_HEX = {
    "spring": "#3B6E8C",   # 青
    "summer": "#C83C23",   # 赤
    "autumn": "#F2F2F0",   # 白
    "winter": "#2B2B2B",   # 黑/玄
}
WARM_HEX = "#C83C23"       # high-chroma warm quadrant prior for M3

CULTURES = [
    {"key": "tang_poetry_yellow_river", "label_zh": "唐诗·黄河", "kind": "poetry",
     "dynasty": "Tang", "geo": "all_china", "region": "cn_yellow_river_core"},
    {"key": "song_poetry_jiangnan", "label_zh": "宋诗·江南", "kind": "poetry",
     "dynasty": "Song", "geo": "all_china", "region": "cn_jiangnan_core"},
    {"key": "kasane_kyoto", "label_zh": "袭色目·京都", "kind": "kasane",
     "region": "jp_kyoto_kansai"},
    {"key": "cn384_bench", "label_zh": "传统384色·对照", "kind": "cn384",
     "region": "cn_yellow_river_core"},
]
MODELS = ["M1", "M2", "M3", "M4"]
AXES = [("solar_term_24", 24), ("lunar_month_12", 12)]


# ---------------------------------------------------------------------------
# Robust metrics
# ---------------------------------------------------------------------------
def safe_hue_corr(x, y) -> float:
    """Fisher-Lee circular corr with a unit-phasor fallback for degenerate sets."""
    r = circular_corr(x, y)
    if np.isfinite(r):
        return float(r)
    ax, ay = np.deg2rad(np.asarray(x, float)), np.deg2rad(np.asarray(y, float))
    X = np.concatenate([np.cos(ax), np.sin(ax)])
    Y = np.concatenate([np.cos(ay), np.sin(ay)])
    X, Y = X - X.mean(), Y - Y.mean()
    den = float(np.linalg.norm(X) * np.linalg.norm(Y))
    return float(X @ Y / den) if den > 0 else 0.0


def hue_rmse_metric(x, y) -> float:
    """Circularly-wrapped RMSE on hue angles (lower = better fit)."""
    d = np.abs((np.asarray(x, float) - np.asarray(y, float) + 180.0) % 360.0 - 180.0)
    return float(np.sqrt(np.mean(d ** 2)))


def js_divergence(p, q) -> float:
    p = np.asarray(p, float) + EPS
    q = np.asarray(q, float) + EPS
    p, q = p / p.sum(), q / q.sum()
    m = 0.5 * (p + q)
    return float(0.5 * (np.sum(p * np.log2(p / m)) + np.sum(q * np.log2(q / m))))


def hue_histogram(angles, bins=12):
    h, _ = np.histogram(np.asarray(angles, float) % 360.0, bins=bins, range=(0, 360))
    return h.astype(float)


# ---------------------------------------------------------------------------
# Data -> per-axis series
# ---------------------------------------------------------------------------
def _term_to_month(t: int) -> int:
    return (int(t) - 1) // 2 + 1


def load_modis_axis(region: str, axis_bins: int) -> dict:
    df = pd.read_csv(MODIS_CSV)
    q = df[(df.region_id == region) & (df.mask_type == MASK_TYPE)
           & (df.period_bin == PERIOD) & (df.n_valid_pixel_obs.fillna(0) > 0)].copy()
    q["bin"] = q.solar_term_index if axis_bins == 24 else q.solar_term_index.map(_term_to_month)
    agg = q.groupby("bin").agg(
        a=("mean_oklab_a", "mean"), b=("mean_oklab_b", "mean"),
        sa=("surprise_centroid_oklab_a", "mean"),
        sb=("surprise_centroid_oklab_b", "mean"),
        H=("spatial_entropy_bits", "mean"), kl=("kl_surprise_bits", "mean"),
        snow=("snow_fraction", "mean"),
        n_pixels=("n_valid_pixel_obs", "sum"),
    )
    return {int(i): {k: (float(v) if pd.notna(v) else np.nan) for k, v in row.items()}
            for i, row in agg.iterrows()}


def load_culture_axis(culture: dict, axis_bins: int, filter_mode: str) -> dict:
    kind = culture["kind"]
    if kind == "poetry":
        df = pd.read_csv(POETRY_CSV)
        tbt = "solar_term_24" if axis_bins == 24 else "lunar_month_12"
        q = df[(df.dynasty == culture["dynasty"])
               & (df.geo_macro_region == culture["geo"])
               & (df.filter_mode == filter_mode)
               & (df.time_bin_type == tbt)
               & (df.n_color_mentions > 0)]
        out = {}
        for _, r in q.iterrows():
            out[int(r.time_bin_index)] = {
                "a": float(r.weighted_oklab_a), "b": float(r.weighted_oklab_b),
                "h": float(r.weighted_oklch_h_deg),
                "warm": float(r.warm_color_share),
                "n": int(r.n_color_mentions),
            }
        return out
    if kind == "kasane":
        df = pd.read_csv(KASANE_CSV)
        q = df[df.mapped_solar_term_center.notna()].copy()
        q["bin"] = (q.mapped_solar_term_center.astype(int) if axis_bins == 24
                    else q.mapped_solar_term_center.astype(int).map(_term_to_month))
        out = {}
        for b, g in q.groupby("bin"):
            a, bb = float(g.blended_oklab_a.mean()), float(g.blended_oklab_b.mean())
            out[int(b)] = {"a": a, "b": bb,
                           "h": math.degrees(math.atan2(bb, a)) % 360.0,
                           "warm": np.nan, "n": int(len(g)),
                           "contrast": float(g.pair_contrast_oklab_de.mean())}
        return out
    if kind == "cn384":
        df = pd.read_csv(CN384_CSV)
        q = df.copy()
        q["bin"] = (q.solar_term_index if axis_bins == 24
                    else q.solar_term_index.map(_term_to_month))
        out = {}
        for b, g in q.groupby("bin"):
            a, bb = float(g.oklab_a.mean()), float(g.oklab_b.mean())
            out[int(b)] = {"a": a, "b": bb,
                           "h": math.degrees(math.atan2(bb, a)) % 360.0,
                           "warm": np.nan, "n": int(len(g))}
        return out
    raise ValueError(kind)


def build_models(modis: dict, axis_bins: int) -> dict:
    """Return {model: {bin: (a,b)}} using only natural + fixed symbolic inputs."""
    warm = srgb_hex_to_oklab_cielab(WARM_HEX)
    warm_ab = (float(warm["oklab_a"]), float(warm["oklab_b"]))
    m4 = {s: (float(srgb_hex_to_oklab_cielab(h)["oklab_a"]),
              float(srgb_hex_to_oklab_cielab(h)["oklab_b"]))
          for s, h in M4_SEASON_HEX.items()}
    H = np.array([modis[b]["H"] for b in sorted(modis) if np.isfinite(modis[b]["H"])])
    tau = float(np.median(H)) if H.size else 0.0
    std = float(np.std(H)) if H.size else 1.0
    gamma = 6.0 / max(std, 1e-6)

    def season_of(bin_idx: int) -> str:
        if axis_bins == 24:
            s = (bin_idx - 1) // 6
        else:
            s = (bin_idx - 1) // 3
        return ["spring", "summer", "autumn", "winter"][min(s, 3)]

    out = {m: {} for m in MODELS}
    for b, d in modis.items():
        out["M1"][b] = (d["a"], d["b"])
        out["M2"][b] = (d["sa"], d["sb"])
        h = d["H"] if np.isfinite(d["H"]) else tau
        g = 1.0 / (1.0 + math.exp(-gamma * (h - tau)))
        out["M3"][b] = (g * d["sa"] + (1 - g) * warm_ab[0],
                        g * d["sb"] + (1 - g) * warm_ab[1])
        out["M4"][b] = m4[season_of(b)]
    return out, {"tau_H": tau, "gamma": gamma, "warm_prior_ab": warm_ab,
                 "H_std": std, "n_H_bins": int(H.size)}


# ---------------------------------------------------------------------------
# Fit + permutation tests
# ---------------------------------------------------------------------------
def evaluate(culture, axis, modis, cul, models, model_meta, filter_mode):
    key, region = culture["key"], culture["region"]
    bins = sorted(set(modis) & set(cul))
    bins = [b for b in bins
            if np.isfinite(modis[b]["a"]) and np.isfinite(modis[b]["b"])
            and np.isfinite(cul[b]["a"]) and np.isfinite(cul[b]["b"])]
    rows, pred_rows, tests = [], [], []
    if len(bins) < 3:
        return rows, pred_rows, tests, {"status": "insufficient_paired_bins", "n_eff": len(bins)}

    ca = np.array([cul[b]["a"] for b in bins])
    cb = np.array([cul[b]["b"] for b in bins])
    ch = np.array([cul[b]["h"] if np.isfinite(cul[b]["h"])
                   else math.degrees(math.atan2(cul[b]["b"], cul[b]["a"])) % 360.0
                   for b in bins])
    aic_by_model = {}
    for m in MODELS:
        pa = np.array([models[m][b][0] for b in bins])
        pb = np.array([models[m][b][1] for b in bins])
        ph = np.degrees(np.arctan2(pb, pa)) % 360.0
        resid2 = (pa - ca) ** 2 + (pb - cb) ** 2
        rss = float(np.sum(resid2))
        n_obs = 2 * len(bins)
        k = 0  # all four models are parameter-free on the cultural data (M3 gate is natural-only)
        sigma2 = max(rss / max(n_obs, 1), EPS)
        aic = n_obs * math.log(sigma2) + 2 * k
        bic = n_obs * math.log(sigma2) + k * math.log(max(n_obs, 1))
        rmse = float(np.sqrt(np.mean(resid2)))
        r_circ = safe_hue_corr(ph, ch)
        dot = pa * ca + pb * cb
        nrm = np.hypot(pa, pb) * np.hypot(ca, cb)
        cos_corr = float(np.mean(dot / np.maximum(nrm, EPS)))
        jsd = js_divergence(hue_histogram(ph), hue_histogram(ch))

        hue_test = circular_phase_shift_test(
            ph, ch, metric_fn=safe_hue_corr, n_perm=N_PERM, seed=SEED,
            alternative="greater")
        rmse_test = circular_phase_shift_test(
            ph, ch, metric_fn=hue_rmse_metric, n_perm=N_PERM, seed=SEED + 1,
            alternative="less")
        aic_by_model[m] = aic
        rows.append({
            "culture_system": key, "culture_label_zh": culture["label_zh"],
            "region_id": region, "model": m, "time_axis": axis,
            "filter_mode": filter_mode, "n_eff_bins": len(bins), "n_obs": n_obs,
            "n_params": k, "rmse_ab": rmse, "r_circ_hue": r_circ,
            "cosine_chroma_corr": cos_corr, "jsd_hue_bits": jsd, "rss": rss,
            "aic": aic, "bic": bic,
            "p_perm_hue_greater": hue_test["p_perm"],
            "p_perm_hue_rmse_less": rmse_test["p_perm"],
            "null_mean": hue_test["null_mean"], "null_q95": hue_test["null_q95"],
            "n_null": hue_test["n_null"], "seed": SEED, "n_perm": N_PERM,
        })
        tests.append({
            "culture_system": key, "region_id": region, "model": m, "time_axis": axis,
            "test": "hue_circular_corr_greater", **{k2: hue_test[k2] for k2 in
             ("true_effect", "p_perm", "p_two_sided", "n_null", "null_mean",
              "null_std", "null_q05", "null_q50", "null_q95", "n_period_bins")},
        })
        tests.append({
            "culture_system": key, "region_id": region, "model": m, "time_axis": axis,
            "test": "hue_rmse_less", **{k2: rmse_test[k2] for k2 in
             ("true_effect", "p_perm", "p_two_sided", "n_null", "null_mean",
              "null_std", "null_q05", "null_q50", "null_q95", "n_period_bins")},
        })
        for i, b in enumerate(bins):
            pred_rows.append({
                "culture_system": key, "region_id": region, "model": m,
                "time_axis": axis, "bin_index": b,
                "pred_oklab_a": float(pa[i]), "pred_oklab_b": float(pb[i]),
                "pred_h_deg": float(ph[i]),
                "cul_oklab_a": float(ca[i]), "cul_oklab_b": float(cb[i]),
                "cul_h_deg": float(ch[i]),
                "entropy_bits": modis[b]["H"], "kl_surprise_bits": modis[b]["kl"],
                "snow_fraction": modis[b]["snow"],
                "n_cultural_mentions": cul[b].get("n", 0),
            })

    amin = min(aic_by_model.values())
    weights = {m: math.exp(-0.5 * (a - amin)) for m, a in aic_by_model.items()}
    tot = sum(weights.values())
    for r in rows:
        r["aic_weight"] = weights[r["model"]] / tot
    return rows, pred_rows, tests, {"status": "ok", "n_eff": len(bins),
                                    "m3_gate": model_meta}


def run(verbose: bool = True) -> dict:
    for d in (TABLES, FIGURES, DIAG):
        d.mkdir(parents=True, exist_ok=True)

    all_rows, all_pred, all_tests = [], [], []
    meta = {}
    for axis, nbins in AXES:
        fm = FILTER_MODE if nbins == 24 else "strict_phenological"
        for culture in CULTURES:
            modis = load_modis_axis(culture["region"], nbins)
            cul = load_culture_axis(culture, nbins, fm)
            models, mmeta = build_models(modis, nbins)
            rows, preds, tests, info = evaluate(
                culture, axis, modis, cul, models, mmeta, fm)
            all_rows += rows
            all_pred += preds
            all_tests += tests
            meta[f"{culture['key']}|{axis}"] = {
                "n_modis_bins": len(modis), "n_culture_bins": len(cul),
                "n_eff": info["n_eff"], "status": info["status"],
                "filter_mode": fm,
            }
            if verbose:
                print(f"[WB-T06/1] {axis:16s} {culture['key']:26s} "
                      f"MODIS {len(modis):2d} | cult {len(cul):2d} | paired {info['n_eff']:2d}")

    aic = pd.DataFrame(all_rows)
    aic.to_csv(AIC_CSV, index=False, float_format="%.8f")
    pred = pd.DataFrame(all_pred)
    pred.to_csv(PRED_CSV, index=False, float_format="%.8f")

    # ---- Go / No-Go verdict (docs/03 fig 2 criterion) --------------------
    primary = aic[aic.time_axis == "solar_term_24"]
    core_keys = ["tang_poetry_yellow_river", "song_poetry_jiangnan", "kasane_kyoto"]
    conditions = []
    for ck in core_keys:
        sub = primary[primary.culture_system == ck].set_index("model")
        if not {"M1", "M2", "M3", "M4"}.issubset(set(sub.index)):
            conditions.append({"culture_system": ck, "passed": False,
                               "reason": "missing model rows"})
            continue
        ok = (sub.loc["M2", "p_perm_hue_greater"] < 0.01
              and sub.loc["M3", "p_perm_hue_greater"] < 0.01
              and sub.loc["M2", "aic_weight"] > sub.loc["M1", "aic_weight"]
              and sub.loc["M2", "aic_weight"] > sub.loc["M4", "aic_weight"])
        conditions.append({
            "culture_system": ck, "passed": bool(ok),
            "p_M2": float(sub.loc["M2", "p_perm_hue_greater"]),
            "p_M3": float(sub.loc["M3", "p_perm_hue_greater"]),
            "aicw_M1": round(float(sub.loc["M1", "aic_weight"]), 6),
            "aicw_M2": round(float(sub.loc["M2", "aic_weight"]), 6),
            "aicw_M3": round(float(sub.loc["M3", "aic_weight"]), 6),
            "aicw_M4": round(float(sub.loc["M4", "aic_weight"]), 6),
        })
    go = bool(all(c["passed"] for c in conditions))

    perm_summary = {
        "ticket": "WB-T06-s01",
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "seed": SEED, "n_perm": N_PERM,
        "filter_mode_primary": FILTER_MODE,
        "filter_mode_12month_sensitivity": "strict_phenological",
        "pairing_rule": "intersection of culturally populated bins and MODIS QA-valid bins; NO interpolation",
        "coverage": meta,
        "model_definitions": {
            "M1": "MODIS mean OKLab (a,b) [environmental mean mirror]",
            "M2": "MODIS top-5% surprise centroid (a,b) [Bayesian chromatic surprise]",
            "M3": "g(H)*M2 + (1-g(H))*Pi_warm; g=sigmoid(gamma*(H-tau_H)), gamma/tau from natural entropy only (k=0)",
            "M4": "fixed five-elements seasonal canonical colours, no remote sensing",
        },
        "go_no_go_criterion": "M2 & M3 p_perm<0.01 and AIC weight > M1 & M4 on all three independent cultural systems",
        "go_no_go_conditions": conditions,
        "go_no_go_passed": go,
        "n_tests": len(all_tests),
        "tests": all_tests,
    }
    PERM_JSON.write_text(json.dumps(perm_summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- self-test assertions -------------------------------------------
    assert len(aic) == 4 * 4 * 2, f"expected 32 model rows, got {len(aic)}"
    assert aic["n_eff_bins"].min() >= 3, "some paired bin set has <3 points"
    assert (aic["n_perm"] == N_PERM).all() and (aic["seed"] == SEED).all()
    assert aic["p_perm_hue_greater"].between(0, 1).all()
    assert aic["aic_weight"].between(0, 1).all()
    assert np.isfinite(aic["rmse_ab"]).all()
    assert abs(aic.groupby(["culture_system", "time_axis"])["aic_weight"].sum().max() - 1.0) < 1e-6

    summary = {
        "ticket": "WB-T06-s01",
        "aic_bic_csv": str(AIC_CSV.relative_to(ROOT)),
        "predictions_csv": str(PRED_CSV.relative_to(ROOT)),
        "perm_json": str(PERM_JSON.relative_to(ROOT)),
        "n_model_rows": int(len(aic)),
        "n_prediction_rows": int(len(pred)),
        "n_permutation_tests": len(all_tests),
        "n_perm_each": N_PERM,
        "go_no_go_passed": go,
        "conditions": conditions,
        "self_test": "PASS",
    }
    if verbose:
        print(f"[WB-T06/1] wrote {AIC_CSV.name} ({len(aic)} rows), "
              f"{PRED_CSV.name} ({len(pred)} rows), {PERM_JSON.name}")
        print(f"[WB-T06/1] Go/No-Go: {'PASS' if go else 'NOT MET (reported honestly)'}")
        print("[WB-T06/1] self-test assertions: PASS")
    return summary


if __name__ == "__main__":
    print(json.dumps(run(verbose=True), ensure_ascii=False, indent=2))
