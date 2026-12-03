#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WB-R2-T04 | Task A: centered, equal-df competing models (M0/M1/M2/M3),
multivariate compositional fit, 10,000-rotation phase-shift permutation tests.
Task B: culture x biogeographic-region specificity matrix.

Outputs (all under results/phase1_r2/tables/):
  r2_model_comparison_aic_bic.csv
  r2_phase_rotation_permtest.csv
  r2_multivariate_joint_fit.csv
  r2_biogeographic_specificity_matrix.csv
  r2_model_fit_summary.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s04_r2_common as C  # noqa: E402

CULTURE_SETTINGS = [
    {"name": "Tang_yellow_river", "dynasty": "Tang", "geo": "yellow_river_north",
     "filter_mode": "strict_phenological", "anchor_mode": "all_anchored",
     "natural_region": "cn_yellow_river_core"},
    {"name": "Song_jiangnan", "dynasty": "Song", "geo": "jiangnan_south",
     "filter_mode": "strict_phenological", "anchor_mode": "all_anchored",
     "natural_region": "cn_jiangnan_core"},
    {"name": "Tang_all_china", "dynasty": "Tang", "geo": "all_china",
     "filter_mode": "strict_phenological", "anchor_mode": "all_anchored",
     "natural_region": "cn_yellow_river_core"},
    {"name": "Song_all_china", "dynasty": "Song", "geo": "all_china",
     "filter_mode": "strict_phenological", "anchor_mode": "all_anchored",
     "natural_region": "cn_jiangnan_core"},
]
BIN_TYPES = ["lunar_month_12", "solar_term_24"]
CHANNELS = [
    ("green_share", "share_green_foliage"),
    ("yellow_share", "share_yellow_autumn"),
]


def _zw(A, key, wkey, sign=1.0):
    if key not in A:
        return None
    x = sign * np.asarray(A[key], dtype=float)
    w = np.log1p(np.maximum(np.asarray(A[wkey], dtype=float), 0.0))
    z, _, _ = C.weighted_z(x, w)
    return z


def _yw(A):
    w = np.log1p(np.maximum(np.asarray(A["n_cul"], dtype=float), 0.0))
    z, _, _ = C.weighted_z(A["y"], w)
    return z, w


def _specs(A, channel):
    """Return [(model_name, [predictor arrays], primary_predictor_or_None)]."""
    Iw = C.winter_indicator(A["bin"])
    G = _zw(A, "greenness_index", "n_nat")
    Vp = _zw(A, "greenup_velocity", "n_nat")
    Vm = _zw(A, "senescence_velocity", "n_nat")
    dG = _zw(A, "d_greenness_dt", "n_nat")
    PS = _zw(A, "pos_surprise_chroma_C", "n_nat")
    PSb = _zw(A, "pos_surprise_oklab_b", "n_nat")
    if channel == "green_share":
        return [
            ("M0_uniform_phase", [], None),
            ("M1_static_G", [G], G),
            ("M2_greenup_velocity", [Vp], Vp),
            ("M2b_dG_dt", [dG], dG),
            ("M2c_pos_surprise", [PS], PS),
            ("M3_winter_gated", [Vp, Vm, Iw], None),
        ]
    return [
        ("M0_uniform_phase", [], None),
        ("M1_static_minusG", [_zw(A, "greenness_index", "n_nat", -1.0)],
         _zw(A, "greenness_index", "n_nat", -1.0)),
        ("M2_senescence_velocity", [Vm], Vm),
        ("M2b_minus_dG_dt", [_zw(A, "d_greenness_dt", "n_nat", -1.0)],
         _zw(A, "d_greenness_dt", "n_nat", -1.0)),
        ("M2c_pos_surprise_b", [PSb], PSb),
        ("M3_winter_gated", [Vp, Vm, Iw], None),
    ]


def _fit_one(X, y, w, name):
    f = C.fit_wls(X, y, w)
    if f is None:
        return None
    f["model"] = name
    return f


def task_a(T):
    model_rows, perm_rows, diag_rows = [], [], []
    for s in CULTURE_SETTINGS:
        for bin_type in BIN_TYPES:
            nat = C.modis_bins(T["modis"], s["natural_region"], bin_type)
            for channel, ycol in CHANNELS:
                b, y, n = C.poetry_bins(T["poetry"], s["dynasty"], s["geo"],
                                        s["filter_mode"], s["anchor_mode"],
                                        bin_type, ycol)
                A = C.align(nat, b, y, n, bin_type)
                if len(A["bin"]) < 6:
                    diag_rows.append({"culture": s["name"], "bin_type": bin_type,
                                      "channel": channel, "n_aligned": len(A["bin"]),
                                      "note": "insufficient aligned bins; skipped"})
                    continue
                yz, w = _yw(A)
                specs = _specs(A, channel)
                fits = []
                for name, cols, primary in specs:
                    if any(c is None for c in cols):
                        continue
                    X = np.column_stack([np.ones(len(yz))] + list(cols))
                    f = _fit_one(X, yz, w, name)
                    if f is None:
                        continue
                    f["primary"] = primary
                    fits.append(f)
                if not fits:
                    continue
                base_aic = min(f["aic"] for f in fits)
                base_bic = min(f["bic"] for f in fits)
                exp_aic = np.array([np.exp(-0.5 * (f["aic"] - base_aic)) for f in fits])
                weights = exp_aic / exp_aic.sum()
                # fair k=2 subset weight (M1 vs M2 family only)
                k2 = [i for i, f in enumerate(fits) if f["k"] == 2]
                w2 = np.zeros(len(fits))
                if k2:
                    a2 = np.array([fits[i]["aic"] for i in k2])
                    e2 = np.exp(-0.5 * (a2 - a2.min()))
                    for i, v in zip(k2, e2 / e2.sum()):
                        w2[i] = v
                for i, f in enumerate(fits):
                    p = {"p_perm": np.nan, "p_two_sided": np.nan,
                         "perm_true_r2": np.nan, "perm_n_null": 0}
                    if f["primary"] is not None and f["k"] == 2:
                        r = C.rotation_perm(f["primary"], yz, "r2",
                                            n_perm=C.N_PERM, seed=C.SEED)
                        p.update({"p_perm": r.get("p_perm"),
                                  "p_two_sided": r.get("p_two_sided"),
                                  "perm_true_r2": r.get("true_effect"),
                                  "perm_n_null": r.get("n_null")})
                        perm_rows.append({
                            "culture": s["name"], "natural_region": s["natural_region"],
                            "bin_type": bin_type, "channel": channel,
                            "model": f["model"], "n_perm": C.N_PERM,
                            **{k: v for k, v in r.items()},
                        })
                    model_rows.append({
                        "culture": s["name"], "natural_region": s["natural_region"],
                        "bin_type": bin_type, "channel": channel,
                        "model": f["model"], "k": f["k"], "n": f["n"],
                        "r2": f["r2"], "loo_r2": f["loo_r2"],
                        "aic": f["aic"], "bic": f["bic"],
                        "delta_aic": f["aic"] - base_aic,
                        "delta_bic": f["bic"] - base_bic,
                        "aic_weight": float(weights[i]),
                        "aic_weight_fair_k2": float(w2[i]),
                        "loglik": f["loglik"], "rss": f["rss"],
                        "p_perm": p["p_perm"], "p_two_sided": p["p_two_sided"],
                        "perm_true_r2": p["perm_true_r2"],
                    })
    return pd.DataFrame(model_rows), pd.DataFrame(perm_rows), pd.DataFrame(diag_rows)


def _culture_matrix(T, s, bin_type):
    cols = C.SHARE5
    out = []
    for c in cols:
        b, v, n = C.poetry_bins(T["poetry"], s["dynasty"], s["geo"],
                                s["filter_mode"], s["anchor_mode"], bin_type, c)
        out.append((b, v, n))
    return out


def task_a_multivariate(T):
    rows = []
    for s in CULTURE_SETTINGS:
        for bin_type in BIN_TYPES:
            nat = C.modis_bins(T["modis"], s["natural_region"], bin_type)
            mats = _culture_matrix(T, s, bin_type)
            # aligned bin axis from the first share column
            A0 = C.align(nat, mats[0][0], mats[0][1], mats[0][2], bin_type)
            bins = A0["bin"]
            n_cul = A0["n_cul"]
            w = np.log1p(np.maximum(n_cul, 0.0))
            nat_i = nat.set_index("bin").loc[bins]
            w_nat = np.log1p(np.maximum(nat_i["n"].to_numpy(float), 0.0))

            def pz(key, sign=1.0):
                if key not in nat_i.columns:
                    return None
                z, _, _ = C.weighted_z(sign * nat_i[key].to_numpy(float), w_nat)
                return z

            G, Vp, Vm = pz("greenness_index"), pz("greenup_velocity"), pz("senescence_velocity")
            Yb = pz("mean_oklab_b")
            H = nat_i["spatial_entropy_bits"].to_numpy(float) if "spatial_entropy_bits" in nat_i else None
            I_H = ((H < np.nanmedian(H)).astype(float)
                   if H is not None and np.isfinite(H).any() else C.winter_indicator(bins))
            Xsets = {
                "M1_static_2d": [G, Yb],
                "M2_velocity_2d": [Vp, Vm],
                "M3_winter_gated_3d": [Vp, Vm, I_H],
            }
            for mname, cols in Xsets.items():
                if any(c is None for c in cols):
                    continue
                X = np.column_stack([np.ones(len(bins))] + list(cols))
                ll = aic = bic = 0.0
                loo, r2s, ns, ks = [], [], [], []
                for j, (b, v, n) in enumerate(mats):
                    idx = {int(bb): i for i, bb in enumerate(b)}
                    y = np.array([v[idx[int(bb)]] for bb in bins], dtype=float)
                    z, _, _ = C.weighted_z(y, w)
                    f = C.fit_wls(X, z, w)
                    if f is None:
                        continue
                    ll += f["loglik"]
                    aic += f["aic"]
                    bic += f["bic"]
                    loo.append(f["loo_r2"])
                    r2s.append(f["r2"])
                    ns.append(f["n"])
                    ks.append(f["k"])
                if not loo:
                    continue
                rows.append({
                    "culture": s["name"], "natural_region": s["natural_region"],
                    "bin_type": bin_type, "model": mname,
                    "n_responses": len(loo), "n_bins": int(np.nanmedian(ns)),
                    "k_per_response": int(np.nanmedian(ks)),
                    "total_loglik": ll, "total_aic": aic, "total_bic": bic,
                    "mean_loo_r2": float(np.nanmean(loo)),
                    "mean_r2": float(np.nanmean(r2s)),
                })
    df = pd.DataFrame(rows)
    if len(df):
        for key in ("total_aic", "total_bic"):
            df[f"delta_{key}"] = df.groupby(["culture", "bin_type"])[key].transform(
                lambda v: v - v.min())
    return df


def task_b(T, bin_type="lunar_month_12"):
    cultures = [
        ("Tang_YR_autumn_yellow", "poetry",
         dict(dynasty="Tang", geo="yellow_river_north",
              filter_mode="strict_phenological", anchor_mode="all_anchored"),
         "share_yellow_autumn", "M2_senescence_velocity"),
        ("Tang_All_autumn_yellow", "poetry",
         dict(dynasty="Tang", geo="all_china",
              filter_mode="strict_phenological", anchor_mode="all_anchored"),
         "share_yellow_autumn", "M2_senescence_velocity"),
        ("Song_JN_autumn_yellow", "poetry",
         dict(dynasty="Song", geo="jiangnan_south",
              filter_mode="strict_phenological", anchor_mode="all_anchored"),
         "share_yellow_autumn", "M2_senescence_velocity"),
        ("Song_JN_spring_green", "poetry",
         dict(dynasty="Song", geo="jiangnan_south",
              filter_mode="strict_phenological", anchor_mode="all_anchored"),
         "share_green_foliage", "M2c_pos_surprise"),
        ("Kasane_kyoto_green", "kasane", {}, "share_green_layer", "M1_static_G"),
    ]
    naturals = [(r, "modis") for r in C.REGIONS] + [("north_america_lat_matched", "pheno")]
    pred_specs = [
        ("M1_static_G", "greenness_index", 1.0),
        ("M2_greenup_velocity", "greenup_velocity", 1.0),
        ("M2_senescence_velocity", "senescence_velocity", 1.0),
        ("M2c_pos_surprise", "pos_surprise_chroma_C", 1.0),
    ]
    rows = []
    for cname, ckind, cargs, ycol, primary_model in cultures:
        if ckind == "poetry":
            b, y, n = C.poetry_bins(T["poetry"], cargs["dynasty"], cargs["geo"],
                                    cargs["filter_mode"], cargs["anchor_mode"],
                                    bin_type, ycol)
        else:
            b, y, n = C.kasane_bins(T["kasane"], bin_type, ycol)
        for nname, nkind in naturals:
            nat = (C.modis_bins(T["modis"], nname, bin_type) if nkind == "modis"
                   else C.pheno_bins(T["pheno"], nname, bin_type))
            A = C.align(nat, b, y, n, bin_type)
            if len(A["bin"]) < 6:
                continue
            yz, w = _yw(A)
            for mname, key, sgn in pred_specs:
                x = _zw(A, key, "n_nat", sgn)
                if x is None or not np.isfinite(x).any():
                    continue
                X = np.column_stack([np.ones(len(yz)), x])
                f = C.fit_wls(X, yz, w)
                if f is None:
                    continue
                rows.append({"culture": cname, "natural_region": nname,
                             "bin_type": bin_type, "model": mname,
                             "is_matched_mechanism": bool(mname == primary_model),
                             "r2": f["r2"], "loo_r2": f["loo_r2"],
                             "aic": f["aic"], "n": f["n"], "k": f["k"]})
    df = pd.DataFrame(rows)
    wide = (df[df["is_matched_mechanism"]].pivot_table(
                index="culture", columns="natural_region", values="r2")
            if len(df) else pd.DataFrame())
    return df, wide


def run(verbose=True):
    T = C.load_tables()
    model_df, perm_df, diag_df = task_a(T)
    multi_df = task_a_multivariate(T)
    spec_long, spec_wide = task_b(T)

    p1 = C.save_table(model_df, "r2_model_comparison_aic_bic.csv")
    p2 = C.save_table(perm_df, "r2_phase_rotation_permtest.csv")
    p3 = C.save_table(multi_df, "r2_multivariate_joint_fit.csv")
    p4 = C.save_table(spec_long, "r2_biogeographic_specificity_matrix.csv")
    spec_wide.to_csv(C.TABLES / "stat_p1_r2_biogeographic_specificity_matrix_wide.csv",
                     float_format="%.8f")
    if len(diag_df):
        C.save_table(diag_df, "r2_alignment_diagnostics.csv")

    # headline: strictly fair k=2 M1 vs best M2 on the 12-month axis
    fair = model_df[(model_df["k"] == 2) & (model_df["bin_type"] == "lunar_month_12")]
    headline = []
    for (cul, ch), g in fair.groupby(["culture", "channel"]):
        m1 = g[g["model"].str.startswith("M1")]
        m2 = g[g["model"].str.startswith("M2")].sort_values("aic")
        if len(m1) and len(m2):
            a, b = m1.iloc[0], m2.iloc[0]
            headline.append({
                "culture": cul, "channel": ch,
                "M1_model": a["model"], "M1_r2": a["r2"], "M1_loo_r2": a["loo_r2"],
                "M2_model": b["model"], "M2_r2": b["r2"], "M2_loo_r2": b["loo_r2"],
                "delta_aic_M2_minus_M1": b["aic"] - a["aic"],
                "M2_p_perm": b["p_perm"],
                "winner_by_aic": "M2" if b["aic"] < a["aic"] else "M1",
            })
    summary = {
        "ticket": "WB-R2-T04-A-B",
        "seed": C.SEED, "n_perm": C.N_PERM,
        "weighting": "w_t = log(1 + n_t); weighted Z-score centering/scaling; "
                     "WLS with sqrt(w); 24-term axis drops buckets with n < 5",
        "bin_types": BIN_TYPES,
        "n_model_rows": len(model_df), "n_perm_tests": len(perm_df),
        "n_multivariate_rows": len(multi_df),
        "n_specificity_rows": len(spec_long),
        "headline_fair_k2_12month": headline,
        "outputs": [str(p.name) for p in (p1, p2, p3, p4)],
        "honesty_note": "All numbers are recomputed from *_v2.csv with zero data "
                        "editing. M3 has k=4 (extra winter gate) and is compared "
                        "via AIC/BIC penalties, NOT via the strict k=2 fair duel; "
                        "the M1-vs-M2 k=2 comparison is the primary inferential claim.",
    }
    (C.DIAGNOSTICS / "stat_p1_r2_model_fit_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=float), encoding="utf-8")

    assert len(model_df) > 0, "no model fits produced"
    assert len(perm_df) > 0, "no permutation tests produced"
    assert (model_df["k"] >= 1).all()
    if verbose:
        print(json.dumps(summary, ensure_ascii=False, indent=2, default=float))
    return summary


if __name__ == "__main__":
    print(json.dumps(run(verbose=True), ensure_ascii=False, indent=2, default=float))
