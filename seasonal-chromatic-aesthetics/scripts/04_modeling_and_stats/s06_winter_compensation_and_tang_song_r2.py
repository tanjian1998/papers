#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WB-R2-T04 | Task C: winter antiphase compensation (poetry + Kasane no Irome)
and Task D: Tang->Song southward-shift convex-combination weights.

Outputs (results/phase1_r2/tables/):
  r2_winter_compensation_tests.csv
  r2_tang_song_alpha_estimates.csv
  r2_tang_song_profiles.csv
  results/phase1_r2/diagnostics/r2_task_cd_summary.json

HONESTY CONTRACT
  * Zero imputation: bucket-level NaNs are NEVER filled.  Profile statistics
    use np.nanmean over the finite buckets actually present, and every row
    reports n_finite_bins.  A permutation test is only run when all 12 bins
    are finite; otherwise the row is explicitly marked 'insufficient_bins'.
  * The R1 forensic claim r(Kasane DeltaE, Kyoto G) = -0.506 was NOT reproduced
    by our independent recheck (+0.218), so Task C is RE-TESTED FROM SCRATCH
    here rather than assumed true.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s04_r2_common as C  # noqa: E402

SEED = C.SEED
N_PERM = C.N_PERM
N_BOOT = 1000

POETRY_SETTINGS = [
    {"label": "Tang_yellow_river", "dynasty": "Tang", "geo": "yellow_river_north",
     "anchor_mode": "all_anchored"},
    {"label": "Song_jiangnan", "dynasty": "Song", "geo": "jiangnan_south",
     "anchor_mode": "all_anchored"},
    {"label": "Tang_all_china", "dynasty": "Tang", "geo": "all_china",
     "anchor_mode": "all_anchored"},
    {"label": "Song_all_china", "dynasty": "Song", "geo": "all_china",
     "anchor_mode": "all_anchored"},
]
FILTER_MODE = "metaphor_removed_all"


def _poetry_series(T, s, bin_type, col):
    return C.poetry_bins(T["poetry"], s["dynasty"], s["geo"], FILTER_MODE,
                         s["anchor_mode"], bin_type, col)


def _winter_boost_metric(ind, val):
    """mean(winter buckets) - mean(non-winter buckets), NaN-safe."""
    w = ind > 0.5
    a = val[w]
    b = val[~w]
    a = a[np.isfinite(a)]
    b = b[np.isfinite(b)]
    if a.size < 2 or b.size < 2:
        return 0.0
    return float(np.mean(a) - np.mean(b))


def task_c_poetry(T):
    rows = []
    for s in POETRY_SETTINGS:
        for bin_type in ["lunar_month_12", "solar_term_24"]:
            bw, w, nw = _poetry_series(T, s, bin_type, "share_white_snow_frost")
            br, r, _ = _poetry_series(T, s, bin_type, "share_red_pink_floral")
            if not np.array_equal(bw, br):
                continue
            comp = w + r
            ind = C.winter_indicator(bw)
            ok = np.isfinite(comp)
            obs = _winter_boost_metric(ind, comp)
            rec = {
                "culture": s["label"], "bin_type": bin_type,
                "n_bins": len(comp), "n_finite_bins": int(ok.sum()),
                "winter_boost_observed": obs,
                "winter_mean": float(np.nanmean(comp[ind > 0.5])),
                "nonwinter_mean": float(np.nanmean(comp[ind < 0.5])),
                "n_color_mentions_total": float(np.nansum(nw)),
                "status": "tested" if ok.all() else "insufficient_bins_perm_skipped",
                "p_perm": np.nan, "p_two_sided": np.nan, "null_mean": np.nan,
                "null_q95": np.nan, "n_perm": 0,
            }
            if ok.all() and ok.sum() >= 8:
                res = C.circular_phase_shift_test(
                    ind, comp, metric_fn=_winter_boost_metric,
                    n_perm=N_PERM, seed=SEED, alternative="greater",
                    block_bootstrap=False, return_null=False)
                rec.update({
                    "p_perm": res.get("p_perm"),
                    "p_two_sided": res.get("p_two_sided"),
                    "null_mean": res.get("null_mean"),
                    "null_q95": res.get("null_q95"),
                    "n_perm": N_PERM,
                })
            rows.append(rec)
    return pd.DataFrame(rows)


def task_c_kasane(T):
    rows = []
    for bin_type in ["lunar_month_12", "solar_term_24"]:
        nat = C.modis_bins(T["modis"], "jp_kyoto_kansai", bin_type)
        for col, label in [("mean_pair_contrast_de", "pair_contrast_dE"),
                           ("share_green_layer", "green_layer_share"),
                           ("share_white_snow_layer", "white_snow_layer_share")]:
            b, y, n = C.kasane_bins(T["kasane"], bin_type, col)
            A = C.align(nat, b, y, n, bin_type)
            if len(A["bin"]) < 6:
                continue
            for key in ["greenness_index", "spatial_entropy_bits"]:
                if key not in A:
                    continue
                x = np.asarray(A[key], dtype=float)
                yy = np.asarray(A["y"], dtype=float)
                ok = np.isfinite(x) & np.isfinite(yy)
                if ok.sum() < 6:
                    continue
                r = C.corr_metric(x[ok], yy[ok])
                perm = C.rotation_perm(x[ok], yy[ok], "corr", N_PERM, SEED,
                                       alternative="two_sided")
                exp_neg = label in ("pair_contrast_dE", "white_snow_layer_share")
                rows.append({
                    "culture": "Kasane_kyoto", "bin_type": bin_type,
                    "cultural_metric": label, "natural_metric": key,
                    "n_bins": int(ok.sum()), "pearson_r": r,
                    "p_perm_two_sided": perm.get("p_two_sided"),
                    "p_perm": perm.get("p_perm"),
                    "null_mean": perm.get("null_mean"),
                    "n_perm": N_PERM,
                    "expected_sign_per_R1_audit": "negative" if exp_neg else "positive",
                    "sign_matches_R1_audit": bool((r < 0) if exp_neg else (r > 0)),
                })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Task D: 5-D seasonal colour fingerprint + convex-combination alpha
# ---------------------------------------------------------------------------
def _profile(bins, M):
    """M: (n_bins, 4) = [green, yellow, white, red] shares. NaN-safe, no fill."""
    bins = np.asarray(bins, dtype=float)
    g, y, w, r = M[:, 0], M[:, 1], M[:, 2], M[:, 3]
    spring = np.isin(bins, [1, 2, 3])
    summer = np.isin(bins, [4, 5, 6])
    autumn = np.isin(bins, [7, 8, 9])
    winter = np.isin(bins, [10, 11, 12])
    allb = np.ones_like(bins, dtype=bool)

    def nm(a, mask):
        v = a[mask]
        v = v[np.isfinite(v)]
        return float(np.mean(v)) if v.size else np.nan

    # 1. spring green-up phase: green-share-weighted mean lunar month
    gs = np.where(spring & np.isfinite(g), g, 0.0)
    p1 = float(np.nansum(gs * bins) / max(np.nansum(gs), 1e-9))
    # 2. summer-green / autumn-yellow ratio
    p2 = nm(g, summer) / (nm(y, autumn) + 1e-6)
    # 3. 9th-month yellow peak above annual mean
    p3 = nm(y, bins == 9) - nm(y, allb)
    # 4. winter green retention
    p4 = nm(g, winter)
    # 5. winter warm-white + red-plum boost
    p5 = nm(w + r, winter)
    return np.array([p1, p2, p3, p4, p5], dtype=float)


def _matrix(T, s, bin_type="lunar_month_12"):
    cols = ["share_green_foliage", "share_yellow_autumn",
            "share_white_snow_frost", "share_red_pink_floral"]
    parts, bins, n = [], None, None
    for c in cols:
        b, v, nn = _poetry_series(T, s, bin_type, c)
        parts.append(v)
        bins, n = b, nn
    return np.asarray(bins, dtype=float), np.column_stack(parts), np.asarray(n, dtype=float)


def _alpha(target, A, B):
    """Least-squares convex weight: target ~= a*B + (1-a)*A, clipped to [0,1]."""
    d = B - A
    den = float(np.dot(d, d))
    if den < 1e-12:
        return np.nan
    a = float(np.dot(target - A, d) / den)
    return float(np.clip(a, 0.0, 1.0))


def _bootstrap_alpha(M, ns, mu, sd, A, B, n_boot=N_BOOT):
    """Within-month multinomial count resampling in consistent Z-space."""
    rng = np.random.default_rng(SEED)
    n = M.shape[0]
    vals = []
    for _ in range(n_boot):
        Mb = np.full_like(M, np.nan, dtype=float)
        for m in range(n):
            cnt = int(round(float(ns[m]))) if np.isfinite(ns[m]) else 0
            if cnt <= 0 or not np.all(np.isfinite(M[m])):
                continue
            p4 = np.clip(M[m], 0.0, 1.0)
            rem = max(0.0, 1.0 - float(np.sum(p4)))
            probs = np.append(p4, rem)
            probs = probs / np.sum(probs)
            draws = rng.multinomial(cnt, probs)
            Mb[m] = draws[:4] / cnt
        p = _profile(np.arange(1, n + 1), Mb)
        z = (p - mu) / sd
        vals.append(_alpha(z, A, B))
    v = np.array([x for x in vals if np.isfinite(x)])
    return (float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5)),
            float(np.mean(v))) if v.size else (np.nan, np.nan, np.nan)


def _perm_alpha(M, mu, sd, A, B, obs):
    rng = np.random.default_rng(SEED + 1)
    n = M.shape[0]
    nulls = []
    for _ in range(N_PERM):
        k = int(rng.integers(1, n))
        p = _profile(np.arange(1, n + 1), np.roll(M, k, axis=0))
        z = (p - mu) / sd
        nulls.append(_alpha(z, A, B))
    v = np.array([x for x in nulls if np.isfinite(x)])
    if v.size == 0:
        return np.nan, np.nan
    return float((1 + np.sum(v >= obs)) / (1 + v.size)), float(np.mean(v))


def task_d(T):
    # Endpoint definition (NO circularity): both endpoints come from TANG poetry.
    north = {"label": "Tang_yellow_river", "dynasty": "Tang",
             "geo": "yellow_river_north", "anchor_mode": "all_anchored"}
    south = {"label": "Tang_jiangnan", "dynasty": "Tang",
             "geo": "jiangnan_south", "anchor_mode": "all_anchored"}
    south_song = {"label": "Song_jiangnan_all", "dynasty": "Song",
                  "geo": "jiangnan_south", "anchor_mode": "all_anchored"}
    _, Mn, nn = _matrix(T, north)
    _, Ms, ns = _matrix(T, south)
    _, Mss, nss = _matrix(T, south_song)
    Pn, Ps, Pss = _profile(np.arange(1, 13), Mn), _profile(np.arange(1, 13), Ms), _profile(np.arange(1, 13), Mss)

    targets = [
        ("Song_jiangnan_observational", {"dynasty": "Song", "geo": "jiangnan_south",
                                         "anchor_mode": "observational_scene"}),
        ("Song_allchina_ritual", {"dynasty": "Song", "geo": "all_china",
                                  "anchor_mode": "ritual_propositional"}),
        ("Song_allchina_observational", {"dynasty": "Song", "geo": "all_china",
                                         "anchor_mode": "observational_scene"}),
        ("Tang_allchina_all", {"dynasty": "Tang", "geo": "all_china",
                               "anchor_mode": "all_anchored"}),
    ]
    raw = [Pn, Ps, Pss]
    labels = ["EP_Tang_yellow_river", "EP_Tang_jiangnan", "EP_Song_jiangnan_all"]
    matrices = [Mn, Ms, Mss]
    counts_list = [nn, ns, nss]
    for name, s in targets:
        _, M, n = _matrix(T, s)
        raw.append(_profile(np.arange(1, 13), M))
        labels.append(name)
        matrices.append(M)
        counts_list.append(n)
    P = np.vstack(raw)
    mu = np.nanmean(P, axis=0)
    sd = np.nanstd(P, axis=0)
    sd = np.where(sd < 1e-12, 1.0, sd)
    Z = (P - mu) / sd
    A, B = Z[0], Z[1]
    B_song = Z[2]

    prof_rows = []
    for i, lab in enumerate(labels):
        prof_rows.append({"profile": lab, "n_finite_bins": int(np.isfinite(matrices[i]).all(axis=1).sum()),
                          **{f"raw_dim{j+1}": P[i, j] for j in range(5)},
                          **{f"z_dim{j+1}": Z[i, j] for j in range(5)}})
    profile_df = pd.DataFrame(prof_rows)

    alpha_rows = []
    for i in range(3, len(labels)):
        target = Z[i]
        M = matrices[i]
        ns_i = counts_list[i]
        for axis_name, BB in [("Tang_north_to_Tang_south", B),
                              ("Tang_north_to_Song_jiangnan", B_song)]:
            a = _alpha(target, A, BB)
            lo, hi, bmean = _bootstrap_alpha(M, ns_i, mu, sd, A, BB)
            p, nullmean = _perm_alpha(M, mu, sd, A, BB, a)
            alpha_rows.append({
                "target": labels[i], "axis": axis_name,
                "alpha": a, "bootstrap_ci95_low": lo, "bootstrap_ci95_high": hi,
                "bootstrap_mean": bmean, "n_boot": N_BOOT,
                "p_perm_greater": p, "perm_null_mean": nullmean, "n_perm": N_PERM,
                "n_finite_bins": int(np.isfinite(M).all(axis=1).sum()),
                "caveat": ("ritual_propositional is sparse after geo stratification; "
                           "all_china layer used (10/12 finite bins)"
                           if "ritual" in labels[i] else
                           "Tang-only endpoints avoid circularity; Song-axis is sensitivity"),
            })
    return profile_df, pd.DataFrame(alpha_rows)


def run(verbose=True):
    T = C.load_tables()
    cp = task_c_poetry(T)
    ck = task_c_kasane(T)
    winter = pd.concat([cp.assign(test_family="poetry_winter_boost"),
                        ck.assign(test_family="kasane_kyoto")], ignore_index=True)
    p1 = C.save_table(winter, "r2_winter_compensation_tests.csv")
    prof, alpha = task_d(T)
    p2 = C.save_table(prof, "r2_tang_song_profiles.csv")
    p3 = C.save_table(alpha, "r2_tang_song_alpha_estimates.csv")

    summary = {
        "ticket": "WB-R2-T04-C-D",
        "seed": SEED, "n_perm": N_PERM, "n_boot": N_BOOT,
        "zero_imputation": True,
        "n_winter_tests": len(winter),
        "poetry_winter_boosts": cp[["culture", "bin_type", "winter_boost_observed",
                                    "n_finite_bins", "p_perm", "status"]].to_dict("records"),
        "kasane_deltaE_vs_kyoto_G": ck[ck["cultural_metric"] == "pair_contrast_dE"][
            ["bin_type", "natural_metric", "pearson_r", "p_perm_two_sided",
             "sign_matches_R1_audit"]].to_dict("records"),
        "alpha_estimates": alpha[["target", "axis", "alpha", "bootstrap_ci95_low",
                                  "bootstrap_ci95_high", "p_perm_greater",
                                  "n_finite_bins"]].to_dict("records"),
        "outputs": [str(x.name) for x in (p1, p2, p3)],
        "honesty_note": "R1 audit claimed Kasane DeltaE anti-phase with Kyoto G "
                        "(r=-0.506); our independent v1 recheck gave +0.218. "
                        "Task C is re-tested here from v2 data without assuming "
                        "the audit's sign. No NaN bucket was filled; winter boost "
                        "permutation tests are skipped when bins are incomplete.",
    }
    (C.DIAGNOSTICS / "stat_p1_r2_task_cd_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, default=float), encoding="utf-8")

    assert len(winter) > 0 and len(alpha) > 0
    assert (cp["n_finite_bins"] <= cp["n_bins"]).all()
    if verbose:
        print(json.dumps(summary, ensure_ascii=False, indent=2, default=float))
    return summary


if __name__ == "__main__":
    print(json.dumps(run(verbose=True), ensure_ascii=False, indent=2, default=float))
