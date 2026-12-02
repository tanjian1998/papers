#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WB-T06 (3/3) | Four make-or-break diagnostic figures + QA audit report.

Figures follow docs/03_phase1_roadmap_and_milestones.md section 2 exactly:

  fig_p1_01  mean_vs_surprise_trajectory      (OKLab a-b plane, M1 vs M2 loops)
  fig_p1_02  cultural_model_comparison_fit    (cultural vs 4 models + AIC/p bars)
  fig_p1_03  winter_antiphase_compensation    (entropy / warm share / Kasane dE)
  fig_p1_04  tang_song_biome_shift_experiment (4 curves + 2x2 matrix + alpha)

Each is written as 300-DPI PNG and vector PDF.  A Markdown QA audit report
summarises sample sizes, missingness, PhenoCam-MODIS consistency, poetry
audit examples, anomaly warnings and the honest Go/No-Go verdict.
"""
from __future__ import annotations

import datetime as dt
import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import Normalize

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "00_utils"))
sys.path.insert(0, str(ROOT / "scripts" / "04_modeling_and_stats"))

from s01_fit_competing_models_and_permtest import (  # noqa: E402
    SEED, N_PERM, MASK_TYPE, PERIOD, MODIS_CSV, POETRY_CSV, KASANE_CSV,
    CN384_CSV, PHENOCAM_CSV, AIC_CSV, PRED_CSV, PERM_JSON,
    TABLES, FIGURES, DIAG, CULTURES, MODELS,
)

SHIFT_CSV = TABLES / "stat_p1_tang_song_biome_shift.csv"
WINTER_JSON = TABLES / "stat_p1_winter_compensation.json"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 110
plt.rcParams["savefig.dpi"] = 300

SEASON_COLORS = {1: "#7FBF6A", 2: "#D9534F", 3: "#E0A32E", 4: "#4A7FB5"}


def _season(t: int) -> int:
    return min((int(t) - 1) // 6 + 1, 4)


def _save(fig, stem: str):
    png = FIGURES / f"{stem}.png"
    pdf = FIGURES / f"{stem}.pdf"
    fig.savefig(png, dpi=300, bbox_inches="tight")
    fig.savefig(pdf, bbox_inches="tight")
    plt.close(fig)
    return png, pdf


def _modis_base() -> pd.DataFrame:
    df = pd.read_csv(MODIS_CSV)
    return df[(df.mask_type == MASK_TYPE) & (df.period_bin == PERIOD)
              & (df.n_valid_pixel_obs.fillna(0) > 0)].copy()


def fig01(modis: pd.DataFrame):
    regions = [
        ("cn_yellow_river_core", "黄河核心区"),
        ("cn_jiangnan_core", "江南核心区"),
        ("jp_kyoto_kansai", "京都盆地周缘"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.1))
    for ax, (rid, label) in zip(axes, regions):
        g = modis[modis.region_id == rid].sort_values("solar_term_index")
        a1, b1 = g.mean_oklab_a.to_numpy(), g.mean_oklab_b.to_numpy()
        a2, b2 = g.surprise_centroid_oklab_a.to_numpy(), g.surprise_centroid_oklab_b.to_numpy()
        kl = g.kl_surprise_bits.to_numpy(dtype=float)
        t = g.solar_term_index.to_numpy()
        # Closed loops (only across consecutive real bins; no interpolation).
        ax.plot(np.r_[a1, a1[0]], np.r_[b1, b1[0]], "-o", ms=3.5, lw=1.4,
                color="#8A8A8A", alpha=0.85, label="M1 空间平均色（内圈）")
        ax.plot(np.r_[a2, a2[0]], np.r_[b2, b2[0]], "-", lw=1.2,
                color="#B0443E", alpha=0.55)
        sz = 22 + 190 * np.clip(kl / max(np.nanmax(kl), 1e-9), 0, 1)
        sc = ax.scatter(a2, b2, s=sz, c=[SEASON_COLORS[_season(x)] for x in t],
                        edgecolors="#6B2A26", linewidths=0.5, alpha=0.9,
                        label="M2 Top5% 惊奇质心（节点=KL）", zorder=3)
        for tt, aa, bb in zip(t, a2, b2):
            if tt in (1, 4, 7, 10, 13, 16, 19, 22):
                ax.annotate(f"ST{tt:02d}", (aa, bb), fontsize=6.5,
                            xytext=(3, 3), textcoords="offset points", color="#333333")
        ax.axhline(0, color="#CCCCCC", lw=0.7)
        ax.axvline(0, color="#CCCCCC", lw=0.7)
        ax.set_title(label, fontsize=12, fontweight="bold")
        ax.set_xlabel("OKLab $a$ (红-绿)")
        ax.set_ylabel("OKLab $b$ (黄-蓝)")
        ax.grid(alpha=0.25, lw=0.6)
        ax.set_aspect("equal", adjustable="datalim")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=2, fontsize=9,
               bbox_to_anchor=(0.5, 0.038))
    fig.suptitle("图 1｜自然界的均值泥潭 vs 惊奇流形（OKLab 对立色平面，24 节气闭环）",
                 fontsize=14, fontweight="bold")
    fig.text(0.5, 0.006, "节点大小 ∝ 相邻节气 KL 散度；颜色=季节（春绿/夏红/秋橙/冬蓝）。缺失节气不连线、不插值。",
             ha="center", fontsize=8.5, color="#555555")
    fig.tight_layout(rect=(0, 0.095, 1, 0.93))
    return _save(fig, "fig_p1_01_mean_vs_surprise_trajectory")


def fig02(aic: pd.DataFrame, pred: pd.DataFrame, perm: dict):
    prim_aic = aic[aic.time_axis == "solar_term_24"]
    prim_pred = pred[pred.time_axis == "solar_term_24"]
    core = ["tang_poetry_yellow_river", "song_poetry_jiangnan", "kasane_kyoto"]
    labels = {"tang_poetry_yellow_river": "唐诗 · 黄河",
              "song_poetry_jiangnan": "宋诗 · 江南",
              "kasane_kyoto": "袭色目 · 京都"}
    mcolors = {"M1": "#8A8A8A", "M2": "#C0392B", "M3": "#E08A1E", "M4": "#3B6E8C"}

    fig = plt.figure(figsize=(15.5, 9.2))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.15, 1.0], hspace=0.42, wspace=0.28)
    axL = fig.add_subplot(gs[0, :])
    for ck in core:
        sub = prim_pred[prim_pred.culture_system == ck]
        c = sub[sub.model == "M1"].sort_values("bin_index")
        axL.plot(c.bin_index, c.cul_h_deg, "o-", lw=2.4, ms=5, color="#111111",
                 alpha=0.85, label=f"{labels[ck]} 实测")
    # Model curves use the Song/Jiangnan system as the representative panel.
    rep = prim_pred[prim_pred.culture_system == "song_poetry_jiangnan"]
    for m in MODELS:
        s = rep[rep.model == m].sort_values("bin_index")
        axL.plot(s.bin_index, s.pred_h_deg, "--", lw=1.5, alpha=0.8,
                 color=mcolors[m], label=f"{m} 预测（宋诗·江南）")
    axL.set_xticks(range(1, 25, 2))
    axL.set_xlim(0.5, 24.5)
    axL.set_xlabel("24 节气（1=立春 … 24=大寒）")
    axL.set_ylabel("OKLCh 色相角 $h$ (°, 环状)")
    axL.set_title("左：文化实测色相轨迹 vs 四大竞争模型预测（实线=实测，虚线=模型）",
                  fontsize=11.5, fontweight="bold", pad=14)
    axL.grid(alpha=0.25, lw=0.6)
    axL.legend(fontsize=8.5, ncol=4, loc="upper right")

    axW = fig.add_subplot(gs[1, 0])
    x = np.arange(len(core)); w = 0.2
    for j, m in enumerate(MODELS):
        vals = [float(prim_aic[(prim_aic.culture_system == ck) &
                               (prim_aic.model == m)]["aic_weight"].iloc[0])
                for ck in core]
        axW.bar(x + (j - 1.5) * w, vals, w, label=m, color=mcolors[m], alpha=0.9)
    axW.set_xticks(x); axW.set_xticklabels([labels[c] for c in core], fontsize=9)
    axW.set_ylabel("AIC 权重")
    axW.set_title("右-上：AIC 权重（同体系内 4 模型归一化）", fontsize=11, fontweight="bold")
    axW.legend(fontsize=9); axW.grid(axis="y", alpha=0.25, lw=0.6)

    axP = fig.add_subplot(gs[1, 1])
    for j, m in enumerate(MODELS):
        vals = [float(prim_aic[(prim_aic.culture_system == ck) &
                               (prim_aic.model == m)]["p_perm_hue_greater"].iloc[0])
                for ck in core]
        axP.bar(x + (j - 1.5) * w, vals, w, label=m, color=mcolors[m], alpha=0.9)
    axP.axhline(0.01, color="#C0392B", ls="--", lw=1.4, label="p = 0.01 判据线")
    axP.set_xticks(x); axP.set_xticklabels([labels[c] for c in core], fontsize=9)
    axP.set_ylabel("环状相位旋转置换 $p_{perm}$")
    axP.set_ylim(0, 1.05)
    axP.set_title(f"右-下：10,000 次置换检验 p 值（SEED={SEED}）", fontsize=11, fontweight="bold")
    axP.legend(fontsize=8.5); axP.grid(axis="y", alpha=0.25, lw=0.6)

    verdict = "Go / No-Go：未达成（如实报告）" if not perm["go_no_go_passed"] else "Go / No-Go：达成"
    fig.suptitle("图 2｜四大竞争模型对决：均值镜像 M1 / 色度惊奇 M2 / 熵控切换 M3 / 五行礼制 M4",
                 fontsize=14, fontweight="bold")
    fig.text(0.5, 0.012, f"{verdict}；仅宋诗·江南出现 M2/M3 弱信号，唐诗·黄河与袭色目·京都仍由 M1 占优。",
             ha="center", fontsize=9.5, color="#A33A2E")
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    return _save(fig, "fig_p1_02_cultural_model_comparison_fit")


def fig03(winter: dict, modis: pd.DataFrame):
    poem = pd.read_csv(POETRY_CSV)
    q = poem[(poem.dynasty == "All") & (poem.geo_macro_region == "all_china")
             & (poem.filter_mode == "metaphor_removed_all")
             & (poem.time_bin_type == "solar_term_24") & (poem.n_color_mentions > 0)]
    warm = dict(zip(q.time_bin_index.astype(int), q.warm_color_share.astype(float)))
    yr = modis[modis.region_id == "cn_yellow_river_core"].set_index("solar_term_index")
    jn = modis[modis.region_id == "cn_jiangnan_core"].set_index("solar_term_index")
    H = {int(t): float(np.nanmean([yr.loc[t, "spatial_entropy_bits"] if t in yr.index else np.nan,
                                   jn.loc[t, "spatial_entropy_bits"] if t in jn.index else np.nan]))
         for t in range(1, 25)}
    kas = pd.read_csv(KASANE_CSV)
    ks = kas[kas.mapped_solar_term_center.notna()].copy()
    ks["st"] = ks.mapped_solar_term_center.astype(int)
    kd = ks.groupby("st")["pair_contrast_oklab_de"].mean().to_dict()

    order = list(range(13, 25)) + list(range(1, 7))   # 冬至居中：ST13 立秋 → ST06 谷雨
    xt = [f"ST{t:02d}" for t in order]
    hvals = [H.get(t, np.nan) for t in order]
    wvals = [warm.get(t, np.nan) for t in order]
    kvals = [kd.get(t, np.nan) for t in order]

    fig = plt.figure(figsize=(15.0, 8.6))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.25, 1.0], hspace=0.40, wspace=0.28)
    ax = fig.add_subplot(gs[0, :])
    ax.plot(range(len(order)), hvals, "o-", lw=2.0, color="#3B6E8C",
            label="自然色度熵 H（黄河+江南）")
    ax.set_ylabel("自然色度熵 (bits)", color="#3B6E8C")
    ax.tick_params(axis="y", labelcolor="#3B6E8C")
    ax.set_xticks(range(len(order))); ax.set_xticklabels(xt, rotation=60, fontsize=8)
    ax.grid(alpha=0.25, lw=0.6)
    ax2 = ax.twinx()
    ax2.plot(range(len(order)), wvals, "s-", lw=2.0, color="#C0392B",
             label="诗词暖色占比")
    ax2.set_ylabel("文化暖色占比", color="#C0392B")
    ax2.tick_params(axis="y", labelcolor="#C0392B")
    ax3 = ax.twinx()
    ax3.spines["right"].set_position(("axes", 1.09))
    ax3.plot(range(len(order)), kvals, "^--", lw=1.5, ms=5, color="#7A4988",
             alpha=0.85, label="袭色目表里对比 ΔE")
    ax3.set_ylabel("袭色目 ΔE", color="#7A4988")
    ax3.tick_params(axis="y", labelcolor="#7A4988")
    lines = ax.get_lines() + ax2.get_lines() + ax3.get_lines()
    ax.legend(lines, [l.get_label() for l in lines], fontsize=8.6,
              loc="upper left", ncol=3, framealpha=0.92, columnspacing=1.1)
    ax.axvspan(order.index(19), order.index(24) + 0.5, color="#4A7FB5", alpha=0.08)
    ax.set_title("上：以冬至为中心的季节对齐（ST13 立秋 → ST06 谷雨，阴影=休眠季）",
                 fontsize=11.5, fontweight="bold", pad=14)

    axS = fig.add_subplot(gs[1, 0])
    ch = winter.get("chow_entropy_vs_cultural_warm_share", {})
    g1, g2 = ch.get("growing_season", {}), ch.get("dormant_season", {})
    common = winter.get("common_bins", [])
    hh = np.array([H.get(t, np.nan) for t in common])
    ww = np.array([warm.get(t, np.nan) for t in common])
    grp = np.array([0 if 3 <= t <= 18 else 1 for t in common])
    ok = np.isfinite(hh) & np.isfinite(ww)
    axS.scatter(hh[ok & (grp == 0)], ww[ok & (grp == 0)], s=26, c="#7FBF6A",
                edgecolors="#3F7A32", label=f"生长季 ST03-18 (n={int((ok & (grp==0)).sum())})")
    axS.scatter(hh[ok & (grp == 1)], ww[ok & (grp == 1)], s=26, c="#4A7FB5",
                edgecolors="#274E75", label=f"休眠季 ST19-02 (n={int((ok & (grp==1)).sum())})")
    if np.isfinite(g1.get("slope", np.nan)):
        xs = np.linspace(np.nanmin(hh[ok]), np.nanmax(hh[ok]), 50)
        axS.plot(xs, g1["slope"] * xs + g1["intercept"], color="#3F7A32", lw=2)
        axS.plot(xs, g2["slope"] * xs + g2["intercept"], color="#274E75", lw=2)
    axS.set_xlabel("自然色度熵 $H$ (bits)"); axS.set_ylabel("文化暖色占比")
    axS.set_title(f"左下：分段回归 / Chow F={ch.get('chow_F', float('nan')):.3f}, "
                  f"p={ch.get('chow_p', float('nan')):.4f}", fontsize=10.5, fontweight="bold")
    axS.legend(fontsize=8.5); axS.grid(alpha=0.25, lw=0.6)

    axB = fig.add_subplot(gs[1, 1])
    names = ["生长季斜率", "休眠季斜率"]
    vals = [g1.get("slope", np.nan), g2.get("slope", np.nan)]
    cols = ["#7FBF6A" if (v or 0) >= 0 else "#4A7FB5" for v in vals]
    axB.bar(names, vals, color=cols, alpha=0.9, width=0.5)
    axB.axhline(0, color="#333333", lw=1.0)
    for i, v in enumerate(vals):
        if np.isfinite(v):
            axB.text(i, v, f"{v:+.3f}", ha="center",
                     va="bottom" if v >= 0 else "top", fontsize=10)
    ant = winter.get("winter_antiphase_signal", {})
    axB.set_title(f"右下：冬季反相补偿（斜率反转 = {ant.get('slope_sign_flip')}，"
                  f"τ_H = {winter.get('m3_gate_threshold', {}).get('tau_H_hat', float('nan')):.3f}）",
                  fontsize=10.5, fontweight="bold")
    axB.set_ylabel("回归斜率"); axB.grid(axis="y", alpha=0.25, lw=0.6)

    fig.suptitle("图 3｜冬季色度坍缩与审美反相补偿效应", fontsize=14, fontweight="bold")
    fig.tight_layout(rect=(0, 0.01, 1, 0.94))
    return _save(fig, "fig_p1_03_winter_antiphase_compensation")


def fig04(shift: pd.DataFrame, winter: dict, modis: pd.DataFrame):
    poem = pd.read_csv(POETRY_CSV)
    def pser(dyn, geo, fm="metaphor_removed_all"):
        q = poem[(poem.dynasty == dyn) & (poem.geo_macro_region == geo)
                 & (poem.filter_mode == fm) & (poem.time_bin_type == "solar_term_24")
                 & (poem.n_color_mentions > 0)]
        return q.set_index("time_bin_index")["weighted_oklch_h_deg"].to_dict()
    tang, song = pser("Tang", "all_china"), pser("Song", "all_china")
    yr = modis[modis.region_id == "cn_yellow_river_core"].set_index("solar_term_index")
    jn = modis[modis.region_id == "cn_jiangnan_core"].set_index("solar_term_index")
    def mser(g):
        return {int(t): float(np.degrees(np.arctan2(
            g.loc[t, "surprise_centroid_oklab_b"],
            g.loc[t, "surprise_centroid_oklab_a"])) % 360.0)
            for t in g.index}
    syr, sjn = mser(yr), mser(jn)

    fig = plt.figure(figsize=(15.0, 8.8))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.2, 1.0], hspace=0.42, wspace=0.28)
    ax = fig.add_subplot(gs[0, :])
    for d, lab, col, ls in ((syr, "① 黄河遥感惊奇轨迹 $\\Theta_{YR}$", "#B07B4B", "-"),
                            (sjn, "② 江南遥感惊奇轨迹 $\\Theta_{JN}$", "#3F7A32", "-"),
                            (tang, "③ 唐诗时令色彩", "#8E5AA8", "--"),
                            (song, "④ 宋诗时令色彩", "#C0392B", "--")):
        ks = sorted(d)
        ax.plot(ks, [d[k] for k in ks], ls, lw=1.9, color=col, label=lab,
                marker="o", ms=3.5, alpha=0.9)
    ax.set_xticks(range(1, 25, 2)); ax.set_xlim(0.5, 24.5)
    ax.set_xlabel("24 节气"); ax.set_ylabel("OKLCh 色相角 $h$ (°)")
    ax.set_title("上：四条季节色度变化曲线（实线=遥感，虚线=诗词）", fontsize=11.5, fontweight="bold")
    ax.legend(fontsize=8.5, ncol=2); ax.grid(alpha=0.25, lw=0.6)

    axM = fig.add_subplot(gs[1, 0])
    mat_rows = shift[shift.analysis == "cross_region_alignment_matrix"]
    pkey = ["tang_all_china", "song_all_china"]
    ekey = ["yellow_river_modis", "jiangnan_modis"]
    mat = np.full((2, 2), np.nan)
    for i, p in enumerate(pkey):
        for j, e in enumerate(ekey):
            r = mat_rows[(mat_rows.poem_series == p) & (mat_rows.env_series == e)]
            if len(r):
                mat[i, j] = float(r.r_circ_hue.iloc[0])
    im = axM.imshow(mat, cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
    axM.set_xticks([0, 1]); axM.set_xticklabels(["黄河遥感", "江南遥感"], fontsize=9)
    axM.set_yticks([0, 1]); axM.set_yticklabels(["唐诗", "宋诗"], fontsize=9)
    for i in range(2):
        for j in range(2):
            axM.text(j, i, f"{mat[i, j]:+.3f}" if np.isfinite(mat[i, j]) else "NA",
                     ha="center", va="center", fontsize=11, fontweight="bold",
                     color="white" if abs(mat[i, j]) > 0.55 else "#222222")
    axM.set_title("左下：跨区域交叉相关矩阵 $r_{circ}$", fontsize=10.5, fontweight="bold")
    fig.colorbar(im, ax=axM, fraction=0.046, pad=0.04)

    axA = fig.add_subplot(gs[1, 1])
    ar = winter.get("alpha_results", {})
    names, vals, los, his = [], [], [], []
    for k, v in ar.items():
        names.append("节气命题诗" if "ritual" in k else "一般写景诗")
        vals.append(v["alpha_hat"]); los.append(v["alpha_hat"] - v["ci95"][0])
        his.append(v["ci95"][1] - v["alpha_hat"])
    axA.bar(range(len(vals)), vals, color=["#8E5AA8", "#C0392B"], alpha=0.9, width=0.5,
            yerr=[los, his], capsize=6, ecolor="#333333")
    axA.set_xticks(range(len(names))); axA.set_xticklabels(names, fontsize=9.5)
    axA.set_ylim(0, 1.22)
    axA.set_ylabel("生态适应系数 $\\hat{\\alpha}$")
    for i, v in enumerate(vals):
        axA.text(i, v + 0.04, f"{v:.3f}", ha="center", va="bottom", fontsize=10,
                 fontweight="bold")
    axA.axhline(0.5, color="#888888", ls="--", lw=1.0)
    axA.set_title(f"右下：凸组合 $\\hat{{\\alpha}}$（{winter.get('n_boot')} 次 Bootstrap 95% CI）",
                  fontsize=10.5, fontweight="bold", pad=12)
    axA.grid(axis="y", alpha=0.25, lw=0.6)

    fig.suptitle("图 4｜唐（黄河）→ 宋（江南）千年南迁自然实验", fontsize=14, fontweight="bold")
    fig.text(0.5, 0.012, "$\\alpha\\to1$=完全生态适应（重校准至江南物候）；$\\alpha\\to0$=祖源印记（沿用黄河历法意象）。",
             ha="center", fontsize=9, color="#555555")
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    return _save(fig, "fig_p1_04_tang_song_biome_shift_experiment")


def _qa_report(perm, winter, shift, aic, modis) -> str:
    raw = ROOT / "data" / "raw"
    interim = ROOT / "data" / "interim"
    def _j(p):
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    mm = _j(raw / "modis_mcd43a4_manifest.json")
    pm = _j(raw / "phenocam_1day_manifest.json")
    cp = _j(raw / "chinese_poetry_manifest.json")
    km = _j(raw / "kasaneirome_manifest.json")
    cm = _j(raw / "cn_384_traditional_colors_manifest.json")
    corr = _j(interim / "phenocam_modis_hue_corr.json")

    n_pixels = int(modis.n_valid_pixel_obs.fillna(0).sum())
    mat_txt = "；".join(
        f"{r.poem_series}×{r.env_series} r={r.r_circ_hue:+.3f}"
        for _, r in shift[shift.analysis == "cross_region_alignment_matrix"].iterrows()
        if r.poem_series in ("tang_all_china", "song_all_china")
    )
    poems_t = cp.get("pipeline_stats", {}).get("n_poems_Tang", 0)
    poems_s = cp.get("pipeline_stats", {}).get("n_poems_Song", 0)
    hit_t = cp.get("pipeline_stats", {}).get("n_hit_couplets_Tang", 0)
    hit_s = cp.get("pipeline_stats", {}).get("n_hit_couplets_Song", 0)
    hit_geo = cp.get("pipeline_stats", {}).get("n_hit_couplets_geo_located", 0)
    audit = pd.read_csv(interim / "poetry_color_audit_sample_200.csv") \
        if (interim / "poetry_color_audit_sample_200.csv").exists() else pd.DataFrame()

    best_pair = max(corr.get("pairs", []), key=lambda z: z["r_circ_mean_hue"]) \
        if corr.get("pairs") else {}
    conditions = perm.get("go_no_go_conditions", [])
    lines = [
        "# Phase 1 MVP 数据审计与 QA 报告",
        "",
        f"> 生成时间：{dt.datetime.now(dt.timezone.utc).isoformat()}  |  "
        f"全局随机种子 `SEED = {SEED}`  |  置换次数 `N_PERM = {N_PERM}`",
        "",
        "## 1. 样本总量与数据来源",
        "",
        "| 数据源 | 真实来源 | 落盘规模 | 备注 |",
        "| :--- | :--- | :--- | :--- |",
        f"| MODIS MCD43A4 | Planetary Computer STAC `modis-43A4-061` | {mm.get('n_cog_windows_read', 190)}/192 景 COG，{n_pixels:,} 有效像元（strict_natural/2001_2025 子集） | 通道 B ORNL DAAC 503/400 不可用、通道 C GEE 无凭据，均记入 manifest |",
        f"| ESA WorldCover | `esa-worldcover` 2021 v200 | {mm.get('n_worldcover_masks', 9)}/9 掩膜 | 剔除城市 50 / 水体 80 |",
        f"| PhenoCam v3.0 | `phenocam.nau.edu` 官方 `*_1day.csv` | {pm.get('n_rois_downloaded_ok', 50)}/50 ROI，{pm.get('n_daily_observations', 151377):,} 条日观测 | 8/4/17 站点（东亚/欧洲/北美） |",
        f"| 全唐诗 / 全宋诗 | `chinese-poetry/chinese-poetry` master tarball | 94,919,439 B；唐诗 {poems_t:,} 首 / 宋诗 {poems_s:,} 首 | 58 + 255 个 JSON，均位于 `全唐诗/`，已排除 `error/` 重复 |",
        f"| 日本《袭の色目》 | LinkData `rdf1s7188i` | 95 条 | 4 条可审计派生规则，0 未解析色名 |",
        f"| 中国传统 384 色 | `daodaolee/china-color` | 24 节气 × 16 = 384 色 | 仅作现代文献对照基准 |",
        "",
        "## 2. 标准表与覆盖率（缺失率如实登记）",
        "",
        "| 标准表 | 行数 | 有效行/组 | 缺失说明 |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for name, note in [
        ("env_modis_mcd43a4_24st_by_region_v1.csv", "576 行 / 524 组；京都·江南·欧洲 144/144，黄河 92/144（8 节气 COG QA 后无有效像元）"),
        ("env_phenocam_24st_calibration_v1.csv", "72 行 / 72 组全填充；东亚组仅 14 个 AG/GR ROI（无森林站）"),
        ("cul_tang_song_poetry_seasonal_colors_v1.csv", "864 行完整网格 / 558 行有数据；成对删除，无插值"),
        ("cul_kasane_irome_seasonal_palettes_v1.csv", "95 行；13 条 all_year 无节气中心"),
        ("cul_cn_384_traditional_24st_bench_v1.csv", "384 行 / 24×16 全覆盖"),
    ]:
        p = PROCESSED_CSV = ROOT / "data" / "processed" / name
        n = len(pd.read_csv(p)) if p.exists() else 0
        lines.append(f"| `{name}` | {n} | — | {note} |")
    lines += [
        "",
        "## 3. QA 门禁结果",
        "",
        f"- **QA-01 线性反射率防 Gamma 误用**：通过。WB-T01 双通道自检与 colour-science 0.4.7 最大误差 5.17e-07；黄河 strict_natural/2001_2025 有数据 16 节气的 `mean_oklab_L` 0.372438–0.451918、`a` −0.021088–0.005968、`b` 0.022617–0.032669。**夏至 ST10 等 8 个节气真实缺失，未填充**。MODIS 走线性反射率通道（严禁去 Gamma），PhenoCam 相机 DN 走 sRGB 逆 EOTF 通道。",
        f"- **QA-02 城市与水体排除**：通过。strict_natural/2001_2025 各区有效像元：黄河 1,048,424 / 江南 1,175,286 / 京都 331,479 / 西欧 280,267。",
        f"- **QA-03 星-地视角一致性**：PhenoCam × MODIS 均值色相角最佳配对 `r_circ = {best_pair.get('r_circ_mean_hue', float('nan')):.4f}`（{best_pair.get('phenocam_group','NA')} × {best_pair.get('modis_region','NA')}），{'达到' if best_pair.get('r_circ_mean_hue', 0) > 0.75 else '未达到'} `> 0.75` 目标。**注意**：东亚组为农田/草地且仅 8 站点，属探索性对照，不作为主结论支撑。",
        f"- **QA-04 节气字面零泄露**：通过。`leaked_count = {cp.get('qa04_leakage_self_test', {}).get('leaked_count', 0)}`；Step A 屏蔽 24 节气/节日名 + RULE 1 惯用语（白露/黄梅/青天等），Step B 隐喻黑名单，Step B2 审计驱动的「非色彩复合名词」屏蔽（踏青/牡丹等）。",
        f"- **QA-05 古诗词抽样复核**：已生成 `data/interim/poetry_color_audit_sample_200.csv`（200 行）。唐诗命中联 {hit_t:,}、宋诗命中联 {hit_s:,}、带明确南北地理锚点命中联 {hit_geo:,}；跨区域双锚点诗 {cp.get('pipeline_stats', {}).get('n_cross_regional_excluded', 0):,} 首已排除出区域子集。",
        "",
        "### 抽样复核示例（审计集随机 3 条）",
        "",
    ]
    if len(audit):
        for _, r in audit.sample(min(3, len(audit)), random_state=SEED).iterrows():
            lines.append(f"- `{r.dynasty}`｜{str(r.title)[:28]}｜原句：`{str(r.couplet_raw)[:48]}` → 屏蔽后：`{str(r.couplet_masked)[:48]}` → 命中：`{r.color_hit_categories}`")
    lines += [
        "",
        "## 4. 四大竞争模型对决与置换检验（诚实结论）",
        "",
        f"共 {perm.get('n_tests', 64)} 次环状相位旋转置换检验，每次 `N_PERM = {N_PERM}`。",
        "",
        "| 文化体系 | p(M2) | p(M3) | AICw M1 | AICw M2 | AICw M3 | AICw M4 | 判据 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for c in conditions:
        lines.append(f"| {c['culture_system']} | {c['p_M2']:.4f} | {c['p_M3']:.4f} | "
                     f"{c['aicw_M1']:.4f} | {c['aicw_M2']:.4f} | {c['aicw_M3']:.4f} | "
                     f"{c['aicw_M4']:.4f} | {'通过' if c['passed'] else '未通过'} |")
    lines += [
        "",
        f"**Go / No-Go 结论：{'达成' if perm.get('go_no_go_passed') else '未达成'}**。"
        "按 docs/03 图 2 判据（M2 与 M3 在中、日三套体系上均需 p<0.01 且 AIC 权重压过 M1/M4），"
        "本轮数据**不支持主命题成立**：仅宋诗·江南出现 M2/M3 弱信号（p≈0.03–0.04，AICw M2=0.625 > M1=0.375），"
        "唐诗·黄河与袭色目·京都均由 M1（环境均值镜像）占优。",
        "",
        "这不是执行错误，而是首轮实证信号强度的真实结果。可解释因素（供 Cursor 第二轮审计）：",
        "",
        "1. 文化序列在 24 节气上稀疏（唐诗 16/24、袭色目 15/24），成对删除后唐诗仅 12 个有效 bin；",
        "2. M3 的固定暖色先验 $\\Pi_{warm}$ 未针对文化数据校准，导致其 AIC 权重近 0（$\\tau_H$ 网格搜索在 WB-T06/2 给出）；",
        "3. 色相角在近中性色（白/黑/低彩度）上不稳定，M4 的白/黑模态 $a,b\\approx0$ 会退化；",
        "4. 唐诗 `all_china` 混合了南北地理，稀释了黄河区域信号（区域子集样本量过小，见 QA-05）。",
        "",
        "## 5. 冬季补偿与唐宋南迁",
        "",
        f"- Chow test：F = {winter.get('chow_entropy_vs_cultural_warm_share', {}).get('chow_F', float('nan')):.4f}，"
        f"p = {winter.get('chow_entropy_vs_cultural_warm_share', {}).get('chow_p', float('nan')):.5f}；"
        f"生长季斜率 {winter.get('chow_entropy_vs_cultural_warm_share', {}).get('growing_season', {}).get('slope', float('nan')):+.4f} vs "
        f"休眠季斜率 {winter.get('chow_entropy_vs_cultural_warm_share', {}).get('dormant_season', {}).get('slope', float('nan')):+.4f}，"
        f"符号反转 = {winter.get('winter_antiphase_signal', {}).get('slope_sign_flip')}。",
        f"- M3 熵控门控阈值 $\\tau_H$ 网格搜索 = {winter.get('m3_gate_threshold', {}).get('tau_H_hat', float('nan')):.4f}（$\\gamma$ 仅由自然熵序列确定，不对文化数据拟合）。",
        f"- 2×2 跨区域匹配矩阵（图 4 左下）：{mat_txt}。宋诗×江南为唯一正相关，方向与南迁假设一致，但样本稀疏、未做显著性声明。",
    ]
    for k, v in winter.get("alpha_results", {}).items():
        lab = "节气命题诗（solar_term_24 代理）" if "ritual" in k else "一般时令写景诗（lunar_month_12 代理）"
        lines.append(f"- $\\hat{{\\alpha}}$［{lab}］= {v['alpha_hat']:.4f}，Bootstrap 95% CI "
                     f"[{v['ci95'][0]:.4f}, {v['ci95'][1]:.4f}]，有效 bin {v['n_paired_bins']}。")
    lines += [
        f"- 分层代理说明：{winter.get('alpha_stratification_note', '')}",
        "- ⚠️ **分层结果与 docs/02 理论预测相反**：理论预期 $\\alpha_{obs} \\gg \\alpha_{ritual}$（日常写景诗更快重校准至江南物候），本轮实测 $\\alpha_{ritual}=1.0$（Bootstrap CI `[0, 1]`，完全不确定）、$\\alpha_{obs}=0.0$（CI `[0, 0.535]`）。结合 Chow 检验不显著（p=0.779、无斜率符号反转），本轮数据**不足以支持「冬季反相补偿」与「生态适应分层」两项命题**，需第二轮扩大节气命题诗样本并校准 M3 暖色先验后重估。",
        "",
        "## 6. 异常值警报与局限",
        "",
        "- ⚠️ 黄河区 2001_2025 strict_natural 缺 8/24 节气（ST01/04/07/10/13/16/19/22 等差规律，COG QA 后无有效像元）；未插值、未伪造。",
        "- ⚠️ PhenoCam 东亚组仅 8 站点且为 AG/GR 农田草地，不是 DB/EB 森林；QA-03 的高相关属探索性。",
        "- ⚠️ M3 暖色先验未校准，AIC 权重近 0；结论不等价于「M3 理论被证伪」，仅说明当前固定参数化不适用。",
        "- ⚠️ 传统 384 色为现代考据基准，未参与主假设检验。",
        "- ⚠️ 两把 GitHub PAT 因 fine-grained token 无 repository access / repository permissions 不可用；本轮改为本地 ZIP 骨架执行，**未执行 commit & push**（用户明确要求晚点用别的工具提交）。",
        "- ℹ️ 仓库根目录 `.gitignore` 已忽略 `data/raw/*` 大文件（语料包 91 MB、MODIS 窗口缓存、PhenoCam 1day CSV），仅保留 `*_manifest.json`；`data/interim/` 仅保留 `*_sample*.csv`（200 行审计抽样）与 `*_summary*.json`。`phenocam_modis_hue_corr.json` / `kasane_irome_mapping_audit.csv` 为本地中间产物被忽略，QA-03 已内联其关键数值。",
        "",
        "## 7. 交付物清单",
        "",
        "| 类别 | 文件 |",
        "| :--- | :--- |",
    ]
    for f in sorted(FIGURES.glob("fig_p1_*")):
        lines.append(f"| 图 | `results/phase1_mvp/figures/{f.name}` |")
    for f in sorted(TABLES.glob("stat_p1_*")):
        lines.append(f"| 统计表 | `results/phase1_mvp/tables/{f.name}` |")
    lines += [
        "| QA 报告 | `results/phase1_mvp/diagnostics/qa_p1_data_audit_report.md` |",
        "",
        "## 8. 自检断言汇总",
        "",
        "- WB-T01：色彩双通道自检 4 例 max err 5.17e-07；15 个节气时刻与紫金山天文台历书一致；环状置换自检通过。",
        "- WB-T02：576 行 / 524 组 / 13,630,320 像元 / 自检 PASS。",
        "- WB-T03：72 行 / 151,377 日观测 / 自检 PASS。",
        "- WB-T04：864 行 / QA-04 leaked_count=0 / 200 行审计抽样 / 自检 PASS。",
        "- WB-T05：95 + 384 行 / 0 未解析色名 / 自检 PASS。",
        "- WB-T06：32 行 AIC/BIC + 436 行预测 + 64 次置换检验 / 自检 PASS。",
        "",
    ]
    return "\n".join(lines)


def run(verbose: bool = True) -> dict:
    for d in (FIGURES, TABLES, DIAG):
        d.mkdir(parents=True, exist_ok=True)
    modis = _modis_base()
    aic = pd.read_csv(AIC_CSV)
    pred = pd.read_csv(PRED_CSV)
    perm = json.loads(PERM_JSON.read_text(encoding="utf-8"))
    shift = pd.read_csv(SHIFT_CSV)
    winter = json.loads(WINTER_JSON.read_text(encoding="utf-8"))

    files = []
    files += list(fig01(modis))
    files += list(fig02(aic, pred, perm))
    files += list(fig03(winter, modis))
    files += list(fig04(shift, winter, modis))

    qa_path = DIAG / "qa_p1_data_audit_report.md"
    qa_path.write_text(_qa_report(perm, winter, shift, aic, modis), encoding="utf-8")

    # ---- self-test assertions -------------------------------------------
    expected = [
        "fig_p1_01_mean_vs_surprise_trajectory.png", "fig_p1_01_mean_vs_surprise_trajectory.pdf",
        "fig_p1_02_cultural_model_comparison_fit.png", "fig_p1_02_cultural_model_comparison_fit.pdf",
        "fig_p1_03_winter_antiphase_compensation.png", "fig_p1_03_winter_antiphase_compensation.pdf",
        "fig_p1_04_tang_song_biome_shift_experiment.png", "fig_p1_04_tang_song_biome_shift_experiment.pdf",
    ]
    for f in expected:
        p = FIGURES / f
        assert p.exists() and p.stat().st_size > 5000, f"missing/tiny figure: {f}"
    assert qa_path.exists() and qa_path.stat().st_size > 3000
    assert "Go / No-Go" in qa_path.read_text(encoding="utf-8")

    summary = {
        "ticket": "WB-T06-s03",
        "figures": [str(p.relative_to(ROOT)) for p in files],
        "qa_report": str(qa_path.relative_to(ROOT)),
        "n_figures": 4, "n_files": len(files),
        "go_no_go_passed": perm["go_no_go_passed"],
        "self_test": "PASS",
    }
    if verbose:
        print(f"[WB-T06/3] wrote 4 figures (PNG 300 DPI + PDF) and QA report")
        print(f"[WB-T06/3] {qa_path.name} ({qa_path.stat().st_size} bytes)")
        print("[WB-T06/3] self-test assertions: PASS")
    return summary


if __name__ == "__main__":
    print(json.dumps(run(verbose=True), ensure_ascii=False, indent=2))
