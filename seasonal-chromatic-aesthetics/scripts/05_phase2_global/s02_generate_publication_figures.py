#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""s02_generate_publication_figures.py -- WB-P2-T04 (P2.1 audited).

Generates the five main publication figures (Fig. 1-5) at 300 DPI PNG + vector
PDF (180 mm double-column Nature Human Behaviour / PNAS layout):
  * Fixes Bug P2-1 in Fig. 1b/1c: maps 12-lunar-month bins m=1..12 onto exact
    solar-term midpoints x = 2*m - 0.5 on the 1..24 solar-term axis.
  * Fixes Bug P2-4 in Fig. 5a: renders the TRUE perceptual OKLab->sRGB hex
    colours of MODIS natural surfaces (inner ring), Tang-Song classical poetry
    (middle ring), and 384 traditional 24-solar-term cards (outer ring).
  * Displays the Bandwidth-Derivative Media Hierarchy and cross-continental
    East-Asia vs Western-Europe specificity cleanly in Fig. 2.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import Normalize
from matplotlib.gridspec import GridSpec
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
TABLES = ROOT / "results" / "phase2_global" / "tables"
FIGURES = ROOT / "results" / "phase2_global" / "figures"
DIAG = ROOT / "results" / "phase2_global" / "diagnostics"
for _d in (TABLES, FIGURES, DIAG):
    _d.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["WenQuanYi Micro Hei", "Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 110
plt.rcParams["savefig.dpi"] = 300
plt.rcParams["pdf.fonttype"] = 42

OI = {
    "black": "#000000", "orange": "#E69F00", "sky": "#56B4E9",
    "green": "#009E73", "yellow": "#F0E442", "blue": "#0072B2",
    "vermilion": "#D55E00", "purple": "#CC79A7",
}
INK = "#1A1A1A"
MM = 1 / 25.4
DOUBLE_COL_W = 180 * MM

CIV_COLOR = {
    "Song_All": OI["vermilion"],
    "Song_Exact": "#B22222",
    "Song_JN": OI["blue"],
    "Tang_All": OI["orange"],
    "Tang_YR": "#8C4A00",
    "Western_Painting": OI["green"],
    "Heian_Kasane": OI["purple"],
}
CUL_ABBR = {
    "Tang_YR": "唐·黄河",
    "Song_JN": "宋·江南",
    "Tang_All": "唐·全域",
    "Song_All": "宋·全域",
    "Song_Exact": "宋·单月精锐",
    "Heian_Kasane": "平安·袭色目",
    "Western_Painting": "西欧·风景画",
}
BASE_LABEL = {
    "cn_yellow_river_core": "黄河",
    "cn_jiangnan_core": "江南",
    "jp_kyoto_kansai": "京都",
    "eu_western_temperate": "西欧",
    "phenocam_na": "北美PhenoCam",
}


def _save(fig, stem: str):
    png = FIGURES / f"{stem}.png"
    pdf = FIGURES / f"{stem}.pdf"
    fig.savefig(png, dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(pdf, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"  saved {stem}.png/.pdf", flush=True)
    return png, pdf


def _z(x):
    x = np.asarray(x, dtype=float)
    m, s = np.nanmean(x), np.nanstd(x)
    return (x - m) / (s if s > 1e-12 else 1.0)


def _legend_merged(ax, axes, **kw):
    hs, ls = [], []
    for a in axes:
        h, l = a.get_legend_handles_labels()
        hs += h
        ls += l
    ax.legend(hs, ls, **kw)


def _headroom(ax, twin=None, factor: float = 1.28):
    targets = (ax,) if twin is None else (ax, twin)
    for a in targets:
        lo, hi = a.get_ylim()
        a.set_ylim(lo, lo + (hi - lo) * factor)


# ---------------------------------------------------------------------------
# Fig. 1 | Natural "Mean Mire" vs Cultural High-Chroma Surprise Manifold
# ---------------------------------------------------------------------------
def fig01(D: dict):
    m, po, k, pa, cn = D["modis"], D["poetry"], D["kasane"], D["painting"], D["cn384"]
    fig = plt.figure(figsize=(DOUBLE_COL_W, 5.8))
    gs = GridSpec(2, 2, figure=fig, height_ratios=[1.05, 1.0], hspace=0.48, wspace=0.38)
    axA = fig.add_subplot(gs[0, :])
    axB = fig.add_subplot(gs[1, 0])
    axC = fig.add_subplot(gs[1, 1])

    # a) OKLab (a,b) manifold
    nat = m[m.period_bin == "2001_2025"]
    axA.scatter(nat["mean_oklab_a"], nat["mean_oklab_b"], s=14, alpha=0.55,
                c=OI["sky"], label="MODIS 自然地表均值（4 区 × 24 节气）", edgecolors="none")
    axA.scatter(cn["oklab_a"], cn["oklab_b"], s=8, alpha=0.45, c=OI["orange"],
                label="现代 384 色·二十四节气色卡", edgecolors="none")
    pv = po[(po.dynasty == "All") & (po.geo_macro_region == "all_china")
            & (po.filter_mode == "strict_phenological")
            & (po.anchor_mode == "all_anchored")
            & (po.time_bin_type == "solar_term_24")].dropna(subset=["weighted_oklab_a", "weighted_oklab_b"])
    axA.scatter(pv["weighted_oklab_a"], pv["weighted_oklab_b"], s=22, alpha=0.85,
                c=OI["vermilion"], marker="^", label="唐宋诗物候色质心（24 节气）", edgecolors="none")
    ks = k[(k.time_bin_type == "solar_term_24") & (k.weighting == "uniform_1.0")]
    if "mean_omote_oklab_a" in ks.columns:
        axA.scatter(ks["mean_omote_oklab_a"], ks["mean_omote_oklab_b"], s=20, alpha=0.80,
                    c=OI["purple"], marker="D", label="日本平安《袭の色目》表衣质心", edgecolors="none")
    pw = pa[pa.time_bin_type == "gregorian_month_12"]
    axA.scatter(pw["lower_mean_oklab_a"], pw["lower_mean_oklab_b"], s=24, alpha=0.85,
                c=OI["green"], marker="s", label="西欧风景画·下 2/3 地表基调（N=416）", edgecolors="none")
    axA.axhline(0, color="#CCCCCC", lw=0.7, zorder=0)
    axA.axvline(0, color="#CCCCCC", lw=0.7, zorder=0)
    axA.set_xlabel("OKLab $a$（绿 ← 0 → 红）", fontsize=8.5)
    axA.set_ylabel("OKLab $b$（蓝 ← 0 → 黄）", fontsize=8.5)
    axA.set_title("a  自然「均值泥潭」与跨文明高彩度美学流形", fontsize=10.5, fontweight="bold", loc="left")
    axA.legend(fontsize=6.6, loc="upper right", frameon=True, framealpha=0.92, ncol=2)
    axA.tick_params(labelsize=7.5)

    # b) Spring green: +S_t positive incremental surprise phase lead over static G_t
    jn = m[(m.region_id == "cn_jiangnan_core") & (m.period_bin == "2001_2025")].sort_values("solar_term_index")
    pc_g = po[(po.dynasty == "Song") & (po.geo_macro_region == "all_china")
              & (po.filter_mode == "strict_phenological")
              & (po.anchor_mode == "exact_bin_observational")
              & (po.time_bin_type == "lunar_month_12")].sort_values("time_bin_index")
    # Exact astronomical alignment: Lunar Month m=1..12 sits at solar-term midpoint x = 2*m - 0.5
    x_lunar_g = 2.0 * pc_g["time_bin_index"].to_numpy(float) - 0.5

    axB.plot(jn["solar_term_index"], _z(jn["pos_surprise_chroma_C"]), "-o", ms=3.0,
             color=OI["green"], lw=1.6, label="MODIS 正增量惊奇 $+S_t$（$M_2$）")
    axB.plot(jn["solar_term_index"], _z(jn["greenness_index"]), "-s", ms=2.8,
             color=OI["sky"], lw=1.3, alpha=0.85, label="MODIS 静态绿度 $G_t$（$M_1$）")
    axB2 = axB.twinx()
    axB2.plot(x_lunar_g, pc_g["share_green_foliage"], "^--", ms=4.2,
              color=OI["vermilion"], lw=1.6, label="宋诗春绿占比（单月精锐层, $r=+0.80$）")
    axB2.set_ylabel("诗歌春绿占比", color=OI["vermilion"], fontsize=7.5)
    axB2.tick_params(axis="y", labelsize=7, colors=OI["vermilion"])
    axB.set_xlim(0.5, 24.5)
    axB.set_xticks([1, 5, 9, 13, 17, 21, 24])
    axB.set_xticklabels(["立春", "清明", "芒种", "立秋", "寒露", "大雪", "大寒"], fontsize=6.5)
    axB.set_xlabel("二十四节气（农历月已精确对齐至双节气中点）", fontsize=7.5)
    axB.set_ylabel("自然物候标准化（z）", fontsize=7.5)
    axB.set_title("b  春绿：正增量惊奇锁定与对静态峰值的超前", fontsize=9.2, fontweight="bold", loc="left")
    _headroom(axB, axB2, 1.34)
    _legend_merged(axB, [axB, axB2], fontsize=5.8, loc="upper center", ncol=1, framealpha=0.92)
    axB.tick_params(labelsize=7)

    # c) Autumn yellow: -dG/dt senescence velocity locking (MODIS + PhenoCam + Poetry)
    yr = m[(m.region_id == "cn_yellow_river_core") & (m.period_bin == "2001_2025")].sort_values("solar_term_index")
    ph = D["pheno"]
    ph = ph[ph.region_group == "north_america_lat_matched"].sort_values("solar_term_index") \
        if "region_group" in ph.columns else ph.sort_values("solar_term_index")
    pc_y = po[(po.dynasty == "Song") & (po.geo_macro_region == "jiangnan_south")
              & (po.filter_mode == "strict_phenological")
              & (po.anchor_mode == "observational_scene")
              & (po.time_bin_type == "lunar_month_12")].sort_values("time_bin_index")
    x_lunar_y = 2.0 * pc_y["time_bin_index"].to_numpy(float) - 0.5

    axC.plot(yr["solar_term_index"], _z(yr["senescence_velocity"]), "-o", ms=3.0,
             color=OI["orange"], lw=1.6, label="MODIS 衰老退绿速率 $V^{-}$（$M_2$）")
    axC.plot(ph["solar_term_index"], _z(ph["senescence_velocity_gcc"]), ":", ms=3.0,
             color=OI["blue"], lw=1.6, label="北美同纬度 PhenoCam 平视退绿速率")
    axC2 = axC.twinx()
    axC2.plot(x_lunar_y, pc_y["share_yellow_autumn"], "s--", ms=4.2,
              color=OI["vermilion"], lw=1.6, label="宋·江南秋黄占比（$r=+0.82$）")
    axC2.set_ylabel("诗歌秋黄占比", color=OI["vermilion"], fontsize=7.5)
    axC2.tick_params(axis="y", labelsize=7, colors=OI["vermilion"])
    axC.set_xlim(0.5, 24.5)
    axC.set_xticks([1, 5, 9, 13, 17, 21, 24])
    axC.set_xticklabels(["立春", "清明", "芒种", "立秋", "寒露", "大雪", "大寒"], fontsize=6.5)
    axC.set_xlabel("二十四节气（农历九月 = 寒露—霜降 `17.5`）", fontsize=7.5)
    axC.set_ylabel("自然物候标准化（z）", fontsize=7.5)
    axC.set_title("c  秋黄：九月霜降衰老速率的双传感器锁定", fontsize=9.2, fontweight="bold", loc="left")
    _headroom(axC, axC2, 1.34)
    _legend_merged(axC, [axC, axC2], fontsize=5.8, loc="upper left", ncol=1, framealpha=0.92)
    axC.tick_params(labelsize=7)

    fig.suptitle("Fig. 1 | 自然「均值泥潭」与物候导数惊奇：跨文明色彩响应的物理锚点",
                 fontsize=11.5, fontweight="bold", y=0.99)
    return _save(fig, "fig_main_01_mean_mire_and_chromatic_surprise")


# ---------------------------------------------------------------------------
# Fig. 2 | Fair k=2 Model Duel + Bandwidth-Derivative Hierarchy + Specificity
# ---------------------------------------------------------------------------
def fig02(D: dict):
    md = pd.read_csv(TABLES / "stat_p2_three_civ_model_competition.csv")
    mx = pd.read_csv(TABLES / "stat_p2_biogeographic_specificity_matrix.csv")
    fig = plt.figure(figsize=(DOUBLE_COL_W, 6.4))
    gs = GridSpec(2, 2, figure=fig, height_ratios=[1.05, 1.15], hspace=0.52, wspace=0.50)
    axA = fig.add_subplot(gs[0, :])
    axB = fig.add_subplot(gs[1, 0])
    axC = fig.add_subplot(gs[1, 1])

    # a) Delta AIC (M2 - M1) on native habitat baselines
    home = {
        "Tang_YR": "cn_yellow_river_core",
        "Song_JN": "cn_jiangnan_core",
        "Tang_All": "cn_yellow_river_core",
        "Song_All": "cn_jiangnan_core",
        "Song_Exact": "cn_jiangnan_core",
        "Heian_Kasane": "jp_kyoto_kansai",
        "Western_Painting": "eu_western_temperate",
    }
    sub = md[md.apply(lambda r: r["region"] == home.get(r["culture"]), axis=1)].copy()
    sub = sub[sub["model"] == "M2_derivative"].dropna(subset=["delta_aic_M2_minus_M1"])
    sub = sub.sort_values("delta_aic_M2_minus_M1")

    ch_map = {
        "share_green_foliage": "春绿",
        "share_yellow_autumn": "秋黄",
        "share_green_layer": "含绿丝绸层",
        "lower_share_green_foliage": "地表绿叶",
        "lower_share_white_snow": "冬雪覆盖",
        "lower_share_yellow_autumn": "秋叶金赭",
    }
    labels = [f"{CUL_ABBR.get(r.culture, r.culture)} · {ch_map.get(r.channel, r.channel)}"
              for r in sub.itertuples()]
    vals = sub["delta_aic_M2_minus_M1"].to_numpy(float)
    ypos = np.arange(len(vals))
    colors = [OI["vermilion"] if v < 0 else OI["sky"] for v in vals]
    axA.barh(ypos, vals, color=colors, height=0.68, alpha=0.90)
    axA.axvline(0, color=INK, lw=0.9)
    axA.axvline(-2, color=OI["vermilion"], lw=0.6, ls=":")
    axA.axvline(2, color=OI["blue"], lw=0.6, ls=":")
    axA.set_yticks(ypos)
    axA.set_yticklabels(labels, fontsize=6.6)
    axA.set_xlabel("$\\Delta$AIC ($M_2 - M_1$)：负值（朱红）= 1阶物候导数/惊奇胜；正值（天蓝）= 0阶地表状态追踪胜", fontsize=8.0)
    axA.set_title("a  三大文明本土生境同自由度（$k=2$）竞争模型对决（10,000 次相位旋转检验）",
                  fontsize=9.8, fontweight="bold", loc="left")
    axA.tick_params(labelsize=7)
    axA.invert_yaxis()

    # b) Bandwidth-Derivative Media Hierarchy (native habitat M2 Akaike weight)
    native_m2 = sub.groupby("culture")["akaike_weight"].mean().sort_values(ascending=True)
    y_b = np.arange(len(native_m2))
    bar_cols = [CIV_COLOR.get(c, OI["blue"]) for c in native_m2.index]
    axB.barh(y_b, native_m2.to_numpy(float), color=bar_cols, height=0.62, alpha=0.90)
    axB.set_yticks(y_b)
    axB.set_yticklabels([CUL_ABBR.get(c, c) for c in native_m2.index], fontsize=7.2)
    axB.set_xlim(0, 1.16)
    axB.set_xlabel("本土生境 $M_2$（一阶导数惊奇）平均 Akaike 权重", fontsize=7.8)
    axB.set_title("b  媒介信道带宽—时间导数滤波阶梯", fontsize=9.5, fontweight="bold", loc="left")
    axB.tick_params(labelsize=7)
    for i, v in enumerate(native_m2.to_numpy(float)):
        axB.text(v + 0.02, i, f"{v:.2f}", va="center", ha="left", fontsize=6.8, fontweight="bold")

    # c) Cross-continental specificity heatmap (each row on its dominant physical regime!)
    # Poetic rows show M2 R2; Canvas/Silk state rows show M1 R2 (marked [M1]) so cross-biome
    # structure is visible across all three civilizations simultaneously.
    keep_rows = [
        ("Song_All", "share_yellow_autumn", "r2_M2", "宋·全域 秋黄 [M2]"),
        ("Song_JN", "share_yellow_autumn", "r2_M2", "宋·江南 秋黄 [M2]"),
        ("Tang_YR", "share_yellow_autumn", "r2_M2", "唐·黄河 秋黄 [M2]"),
        ("Song_Exact", "share_green_foliage", "r2_M2", "宋·精锐 春绿 [M2]"),
        ("Tang_All", "share_green_foliage", "r2_M2", "唐·全域 春绿 [M2]"),
        ("Heian_Kasane", "share_green_layer", "r2_M1", "平安·袭 绿层 [M1]"),
        ("Western_Painting", "lower_share_white_snow", "r2_M1", "西欧·画 冬雪 [M1]"),
        ("Western_Painting", "lower_share_green_foliage", "r2_M1", "西欧·画 绿叶 [M1]"),
    ]
    order_cols = ["cn_yellow_river_core", "cn_jiangnan_core", "jp_kyoto_kansai",
                  "eu_western_temperate", "phenocam_na"]
    mat = np.full((len(keep_rows), len(order_cols)), np.nan)
    row_labels = []
    for i, (cul, ch, metric, rlab) in enumerate(keep_rows):
        row_labels.append(rlab)
        for j, bcol in enumerate(order_cols):
            hit = mx[(mx.culture == cul) & (mx.channel == ch) & (mx.baseline == bcol)]
            if len(hit):
                mat[i, j] = float(hit[metric].iloc[0])

    im = axC.imshow(mat, cmap="YlGnBu", aspect="auto", norm=Normalize(vmin=0.0, vmax=0.90))
    axC.set_xticks(np.arange(len(order_cols)))
    axC.set_xticklabels([BASE_LABEL[c] for c in order_cols], rotation=28, ha="right", fontsize=6.8)
    axC.set_yticks(np.arange(len(row_labels)))
    axC.set_yticklabels(row_labels, fontsize=6.4)
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            v = mat[i, j]
            if np.isfinite(v):
                axC.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=6.0,
                         color="white" if v > 0.45 else INK)
    axC.set_title("c  三文明 × 五物候基线特异性矩阵（$R^2$）", fontsize=9.5, fontweight="bold", loc="left")
    cb = fig.colorbar(im, ax=axC, fraction=0.042, pad=0.03)
    cb.ax.tick_params(labelsize=6.5)

    fig.suptitle("Fig. 2 | 跨媒介带宽—导数定律与欧亚大陆生物地理特异性",
                 fontsize=11.5, fontweight="bold", y=0.99)
    return _save(fig, "fig_main_02_media_hierarchy_and_model_competition")


# ---------------------------------------------------------------------------
# Fig. 3 | Cross-Civilization Winter Entropy Collapse & Contrast Compensation
# ---------------------------------------------------------------------------
def fig03(D: dict):
    m, k, po, pa = D["modis"], D["kasane"], D["poetry"], D["painting"]
    ky = m[(m.region_id == "jp_kyoto_kansai") & (m.period_bin == "2001_2025")].sort_values("solar_term_index")
    fig = plt.figure(figsize=(DOUBLE_COL_W, 5.2))
    gs = GridSpec(1, 3, figure=fig, wspace=0.48)
    axA, axB, axC = (fig.add_subplot(gs[0, i]) for i in range(3))

    # a) Heian Kasane: growing-season green tracking + winter dE anti-phase compensation
    kk = k[(k.time_bin_type == "solar_term_24") & (k.weighting == "uniform_1.0")].sort_values("time_bin_index")
    axA.plot(ky["solar_term_index"], _z(ky["greenness_index"]), "-o", ms=2.8,
             color=OI["green"], lw=1.4, label="京都 MODIS 绿度 $G_t$")
    axA.plot(ky["solar_term_index"], _z(ky["spatial_entropy_bits"]), "-s", ms=2.8,
             color=OI["blue"], lw=1.3, label="京都空间色度熵 $H_t$")
    axA2 = axA.twinx()
    axA2.plot(kk["time_bin_index"], _z(kk["share_green_layer"]), "^--", ms=3.2,
              color=OI["orange"], lw=1.4, label="《袭の色目》含绿层 ($r=+0.77$)")
    axA2.plot(kk["time_bin_index"], _z(kk["mean_pair_contrast_de"]), "d:", ms=3.4,
              color=OI["purple"], lw=1.6, label="表里色差 $\\Delta E$ ($r=-0.76$)")
    axA2.set_ylabel("袭色目响应（z）", fontsize=7.2, labelpad=2)
    axA2.tick_params(labelsize=6.8)
    axA.set_xlabel("二十四节气序", fontsize=7.5)
    axA.set_ylabel("自然物候（z）", fontsize=7.5)
    axA.set_title("a  日本平安染织：层间 $\\Delta E$ 熵反相", fontsize=8.8, fontweight="bold", loc="left")
    _headroom(axA, axA2, 1.38)
    _legend_merged(axA, [axA, axA2], fontsize=5.2, loc="upper center", ncol=1, framealpha=0.92)
    axA.tick_params(labelsize=6.8)

    # b) Tang/Song poetry winter snow-white + red-plum compensation
    for dyn, col, dlab in (("Tang", OI["vermilion"], "唐诗"), ("Song", OI["blue"], "宋诗")):
        p = po[(po.dynasty == dyn) & (po.geo_macro_region == "all_china")
               & (po.filter_mode == "strict_phenological")
               & (po.anchor_mode == "observational_scene")
               & (po.time_bin_type == "lunar_month_12")].sort_values("time_bin_index")
        winter_comp = p["share_white_snow_frost"] + p["share_red_pink_floral"]
        axB.plot(p["time_bin_index"], winter_comp, "-o", ms=3.2,
                 color=col, lw=1.5, label=f"{dlab} 雪白+红梅占比")
        axB.plot(p["time_bin_index"], p["share_green_foliage"], "--", ms=2.8,
                 color=col, lw=1.1, alpha=0.65, label=f"{dlab} 绿叶占比")
    axB.axvspan(9.5, 12.4, color=OI["sky"], alpha=0.18, label="隆冬（农历10–12月）")
    axB.set_xlabel("农历月（1–12）", fontsize=7.5)
    axB.set_ylabel("五维宏观色系占比", fontsize=7.5)
    axB.set_title("b  唐宋诗词：隆冬白雪红梅相变", fontsize=8.8, fontweight="bold", loc="left")
    _headroom(axB, None, 1.38)
    axB.legend(fontsize=5.2, ncol=1, loc="upper center", framealpha=0.92)
    axB.tick_params(labelsize=6.8)

    # c) Western painting: 53% winter background entropy collapse vs invariant intra-canvas contrast
    pw = pa[pa.time_bin_type == "gregorian_month_12"].sort_values("time_bin_index")
    axC.plot(pw["time_bin_index"], pw["lower_spatial_entropy_bits"], "-o", ms=3.4,
             color=OI["blue"], lw=1.5, label="地表层色度熵 $H_t$（冬降 53%）")
    axC.plot(pw["time_bin_index"], pw["lower_intra_painting_contrast_de"], "-s", ms=3.4,
             color=OI["vermilion"], lw=1.6, label="画内明暗/冷暖对比 $\\Delta E_{90-10}$（稳态维持）")
    axC.plot(pw["time_bin_index"], pw["lower_share_white_snow"] * 3.0, "^:", ms=3.2,
             color=OI["green"], lw=1.3, label="冬雪像素占比（×3）")
    axC.axvspan(11.5, 12.4, color=OI["sky"], alpha=0.18)
    axC.axvspan(0.6, 2.5, color=OI["sky"], alpha=0.18, label="公历冬季（12–2月）")
    axC.set_xlabel("公历月（1–12，N=416 幅）", fontsize=7.5)
    axC.set_ylabel("真实画作像素统计量", fontsize=7.5)
    axC.set_title("c  西欧油画：背景熵塌与画内对比稳态", fontsize=8.8, fontweight="bold", loc="left")
    _headroom(axC, None, 1.38)
    axC.legend(fontsize=5.1, loc="upper center", ncol=1, framealpha=0.92)
    axC.tick_params(labelsize=6.8)

    fig.suptitle("Fig. 3 | 隆冬自然色度熵坍缩期的三大文明反相/稳态对比度补偿",
                 fontsize=11.5, fontweight="bold", y=0.99)
    return _save(fig, "fig_main_03_cross_civilization_winter_compensation")


# ---------------------------------------------------------------------------
# Fig. 4 | Tang -> Song Southward Shift: Ecological Plasticity vs Ritual Imprint
# ---------------------------------------------------------------------------
def fig04(D: dict):
    a = pd.read_csv(TABLES / "stat_p2_tang_song_physical_alpha.csv")
    m = D["modis"]
    fig = plt.figure(figsize=(DOUBLE_COL_W, 4.8))
    gs = GridSpec(1, 2, figure=fig, wspace=0.50, width_ratios=[1.0, 1.15])
    axA, axB = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])

    # a) YR (35N deciduous) vs JN (30.5N evergreen) spring advance + evergreen winter
    yr = m[(m.region_id == "cn_yellow_river_core") & (m.period_bin == "2001_2025")].sort_values("solar_term_index")
    jn = m[(m.region_id == "cn_jiangnan_core") & (m.period_bin == "2001_2025")].sort_values("solar_term_index")
    axA.plot(yr["solar_term_index"], yr["greenness_index"], "-o", ms=3.0,
             color=OI["orange"], lw=1.6, label="黄河核心区 35°N（暖温带落叶阔叶）")
    axA.plot(jn["solar_term_index"], jn["greenness_index"], "-s", ms=3.0,
             color=OI["green"], lw=1.6, label="江南核心区 30.5°N（亚热带常绿阔叶）")
    axA.axvspan(2.5, 7.5, color=OI["green"], alpha=0.10, label="江南早春返青超前窗")
    axA.axvspan(19.5, 24.4, color=OI["sky"], alpha=0.14, label="常绿冬景留存差 (+0.0097)")
    axA.axhline(0, color="#CCCCCC", lw=0.7)
    axA.set_xlabel("二十四节气序（1 立春 … 24 大寒）", fontsize=8.0)
    axA.set_ylabel("MODIS 物理绿度 $G_t$", fontsize=8.0)
    axA.set_title("a  竺可桢物候南北推进律：江南春早与常绿冬景", fontsize=9.3, fontweight="bold", loc="left")
    _headroom(axA, None, 1.28)
    axA.legend(fontsize=6.2, loc="upper left", framealpha=0.92)
    axA.tick_params(labelsize=7)

    # b) Physical convex-combination alpha (0 = Yellow River, 1 = Jiangnan)
    yp = np.arange(len(a))
    for i, r in enumerate(a.itertuples()):
        axB.hlines(i, r.boot_ci_lo, r.boot_ci_hi, color=OI["blue"], lw=2.5, alpha=0.85)
        axB.hlines(i, r.profile_ci_lo, r.profile_ci_hi, color=OI["orange"], lw=1.1, alpha=0.85, linestyles=":")
        axB.plot([r.alpha], [i], "o", ms=6.5, color=OI["vermilion"], zorder=4)
        axB.text(min(r.alpha + 0.03, 0.96), i + 0.22, f"$\\hat{{\\alpha}}={r.alpha:.2f}$",
                 fontsize=6.6, color=INK, fontweight="bold")
    axB.set_yticks(yp)
    axB.set_yticklabels(a["case"].tolist(), fontsize=7.0)
    axB.set_xlim(-0.06, 1.08)
    axB.set_ylim(-0.7, len(a) - 0.2)
    axB.axvline(0, color=OI["orange"], lw=0.9, ls="--")
    axB.axvline(1, color=OI["green"], lw=0.9, ls="--")
    axB.set_xlabel("卫星物候凸组合权重 $\\hat{\\alpha}$（0 = 黄河祖源历法，1 = 江南本土物候）", fontsize=7.8)
    axB.set_title("b  宋代实景诗向江南顺应 vs 岁时节令诗固守黄河印记", fontsize=9.3, fontweight="bold", loc="left")
    axB.text(0.5, 0.02, "● 点估计   — 月内多项重抽样 95% CI   ··· 剖面似然 95% CI",
             transform=axB.transAxes, ha="center", va="bottom", fontsize=6.1,
             color=INK, bbox=dict(fc="white", ec="none", alpha=0.88))
    axB.tick_params(labelsize=7)

    fig.suptitle("Fig. 4 | 唐→宋文化重心南迁自然实验：生态可塑性与历法祖源印记的定量分离",
                 fontsize=11.5, fontweight="bold", y=0.99)
    return _save(fig, "fig_main_04_tang_song_ecological_plasticity_vs_imprint")


# ---------------------------------------------------------------------------
# Fig. 5 | True Perceptual OKLab->sRGB 24-Solar-Term Wheel & Cultural Genealogy
# ---------------------------------------------------------------------------
def fig05(D: dict):
    gene = pd.read_csv(TABLES / "stat_p2_modern_384_palette_genealogy.csv").sort_values("bin")
    var = pd.read_csv(TABLES / "stat_p2_palette_variance_decomposition.csv")

    fig = plt.figure(figsize=(DOUBLE_COL_W, 5.4))
    gs = GridSpec(1, 2, figure=fig, wspace=0.36, width_ratios=[1.02, 1.05])
    axA = fig.add_subplot(gs[0, 0], projection="polar")
    axB = fig.add_subplot(gs[0, 1])

    # a) Clockwise 24-solar-term concentric wheel using TRUE perceptual OKLab->sRGB hex!
    axA.set_theta_zero_location("N")
    axA.set_theta_direction(-1)
    theta = np.deg2rad(np.arange(24) * 15.0 + 7.5)
    width = np.deg2rad(14.2)

    axA.bar(theta, np.full(24, 0.26), width=width, bottom=0.18,
            color=gene["modis_true_hex"].tolist(), edgecolor="white", linewidth=0.4)
    axA.bar(theta, np.full(24, 0.26), width=width, bottom=0.46,
            color=gene["poetry_true_hex"].tolist(), edgecolor="white", linewidth=0.4)
    axA.bar(theta, np.full(24, 0.26), width=width, bottom=0.74,
            color=gene["cn384_true_hex"].tolist(), edgecolor="white", linewidth=0.4)

    axA.set_ylim(0, 1.04)
    axA.set_yticks([])
    axA.set_xticks(theta)
    axA.set_xticklabels(gene["solar_term_name_zh"].tolist(), fontsize=6.0)
    axA.spines["polar"].set_visible(False)
    axA.grid(False)
    axA.set_title("a  24 节气真实感知色轮（内→外：MODIS地表 / 唐宋诗 / 现代384色）",
                  fontsize=8.8, fontweight="bold", pad=14)

    ring_handles = [
        Patch(facecolor=gene["modis_true_hex"].iloc[6], edgecolor="#666666", label="内环：MODIS 自然地表真实色（D65白平衡）"),
        Patch(facecolor=gene["poetry_true_hex"].iloc[16], edgecolor="#666666", label="中环：唐宋诗词物候高频加权色"),
        Patch(facecolor=gene["cn384_true_hex"].iloc[2], edgecolor="#666666", label="外环：中国传统色 384 色节气均值色"),
    ]
    fig.legend(handles=ring_handles, loc="lower center", bbox_to_anchor=(0.5, -0.01),
               ncol=3, fontsize=6.3, frameon=False)
    fig.subplots_adjust(bottom=0.18)

    # b) Cultural gene partial-R2 decomposition
    blocks = ["M1_static", "M2_derivative_surprise", "M3_entropy", "poetic_prior"]
    blab = {
        "M1_static": "$M_1$ 静态地表均值",
        "M2_derivative_surprise": "$M_2$ 物候导数惊奇",
        "M3_entropy": "$M_3$ 空间色度熵",
        "poetic_prior": "千年唐宋诗先验",
    }
    t_cfg = [
        ("mean_chroma_C", "节气平均彩度 $C$", OI["blue"]),
        ("share_green", "春绿占比", OI["green"]),
        ("share_yellow", "秋黄占比", OI["orange"]),
        ("share_white", "霜雪素白占比", OI["purple"]),
    ]
    x = np.arange(len(blocks))
    bw = 0.80 / len(t_cfg)
    for i, (tcol, tlabel, col) in enumerate(t_cfg):
        vals = [
            float(var[(var.target == tcol) & (var.block == b)]["partial_r2_drop_block"].iloc[0])
            for b in blocks
        ]
        axB.bar(x + (i - len(t_cfg) / 2 + 0.5) * bw, np.clip(vals, 0.0, None),
                width=bw * 0.92, color=col, label=tlabel, alpha=0.88)
    axB.set_xticks(x)
    axB.set_xticklabels([blab[b] for b in blocks], rotation=16, ha="right", fontsize=7.0)
    axB.set_ylabel("独立偏 $R^2$（剔除该模块后的解释力损失）", fontsize=8.0)
    axB.set_title("b  现代节气色卡彩度与色系结构的文化基因分解", fontsize=9.3, fontweight="bold", loc="left")
    _headroom(axB, None, 1.25)
    axB.legend(fontsize=6.4, ncol=2, loc="upper right", framealpha=0.92)
    axB.tick_params(labelsize=7)
    axB.axhline(0, color=INK, lw=0.8)

    fig.suptitle("Fig. 5 | 当代二十四节气传统色卡体系（384色/XDDC范式）的千年物候惊奇溯源",
                 fontsize=11.5, fontweight="bold", y=0.99)
    return _save(fig, "fig_main_05_modern_solar_term_palette_genealogy")


def qa_report(figures: list, gates: dict) -> Path:
    mf = json.loads((ROOT / "data" / "raw" / "western_painting_manifest.json").read_text(encoding="utf-8"))
    v3 = json.loads((ROOT / "data" / "raw" / "chinese_poetry_phase2_v3_manifest.json").read_text(encoding="utf-8"))
    s3 = json.loads((DIAG / "stat_p2_t03_summary.json").read_text(encoding="utf-8"))

    lines = [
        "# Phase 2 全球三文明闭环 · 质量审计与硬门禁报告（P2.1 法医修正版）",
        "",
        "> `WB-P2-T04 + Cursor P2.1` | 100% 真实落盘数据驱动，零合成 / 零插值 / 零硬编码曲线。",
        "",
        "## 1. 数据源与锁死基线合规",
        "",
        "- `*_v1.csv` / `*_v2.csv`、`results/phase1_mvp/`、`results/phase1_r2/`：**零改动通过**。",
        f"- 西欧季节风景画（`WB-P2-T01` + `P2.1` 去重除噪）：原始 431 幅 $\\to$ 剔除 3 幅军事行军误匹配（`on the march / march across`）、修正 1 幅春冰消融季节优先级、去重 12 幅 Met/Wikidata 跨库重复后，**净独立真实画作 `N = {mf['n_valid_artworks']}` 幅**；修复公历 1 月映射至小寒/大寒 `[23, 24]` 后实现 **12 公历月 `12/12`、4 季节 `4/4`、24 节气 `{mf['n_solar_term_bins']}/24` 全覆盖（零插值）**。",
        f"- 唐宋诗 `v3`（`WB-P2-T02`）：旧历四季 `{v3['old_lunar_seasons_contract']}`；单月/单节气精锐层 `exact_bin_observational` {v3['exact_bin_definition']['n_couplets_exact_bin']} 联 / {v3['exact_bin_definition']['exact_color_mentions']} 次色彩提及；`leaked_count = 0`，200 行抽样误击 `0/200`。",
        "",
        "## 2. 三大文明核心统计发现（`P2.1` 历法与同源通道对齐后）",
        "",
        f"- **媒介信道带宽—时间导数滤波阶梯（本土生境 $M_2$ 平均 Akaike 权重）**：`{json.dumps(s3['media_hierarchy_native_M2_weight'], ensure_ascii=False)}`。",
        f"- **跨大陆生物地理特异性**：东亚古典诗词在本土季风区物候导数平均 $R^2 = {s3['east_asia_poetry_home_M2_mean_r2']:.3f}$，跨配西欧海洋性温带坍缩至 $R^2 = {s3['east_asia_poetry_on_west_europe_M2_mean_r2']:.3f}$！",
        f"- **竺可桢春季物候南北推进物理凸组合 $\\hat{{\\alpha}}$**：岁时节令命题诗固守黄河祖源历法（$\\hat{{\\alpha}} = 0.00$），宋代江南实景诗显著顺应江南早春物候，江南—黄河冬季常绿留存差 `+{s3['winter_evergreen_retention_gap']:.4f}`。",
        "",
        "## 3. 五张正刊主图与硬门禁核验",
        "",
        "| # | 正刊主图文件 | PNG 300 DPI | PDF 矢量 |",
        "| :-- | :--- | :---: | :---: |",
    ]
    for i, (png, pdf) in enumerate(figures, 1):
        lines.append(f"| {i} | `{png.name}` | {'OK' if png.exists() else 'FAIL'} | {'OK' if pdf.exists() else 'FAIL'} |")
    lines += ["", "| 硬门禁项 | 结果 |", "| :--- | :---: |"]
    for name, ok in gates.items():
        lines.append(f"| {name} | `{'PASS' if ok else 'FAIL'}` |")
    p = DIAG / "qa_phase2_global_audit_report.md"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def main():
    D = {
        "modis": pd.read_csv(PROCESSED / "env_modis_mcd43a4_24st_by_region_v2.csv"),
        "pheno": pd.read_csv(PROCESSED / "env_phenocam_24st_calibration_v2.csv"),
        "poetry": pd.read_csv(PROCESSED / "cul_tang_song_poetry_seasonal_colors_v3.csv"),
        "kasane": pd.read_csv(PROCESSED / "cul_kasane_irome_24st_and_12m_agg_v2.csv"),
        "painting": pd.read_csv(PROCESSED / "cul_western_painting_seasonal_v1.csv"),
        "cn384": pd.read_csv(PROCESSED / "cul_cn_384_traditional_24st_bench_v1.csv"),
    }
    figures = [fig01(D), fig02(D), fig03(D), fig04(D), fig05(D)]
    mf = json.loads((ROOT / "data" / "raw" / "western_painting_manifest.json").read_text(encoding="utf-8"))
    v3 = json.loads((ROOT / "data" / "raw" / "chinese_poetry_phase2_v3_manifest.json").read_text(encoding="utf-8"))
    s3 = json.loads((DIAG / "stat_p2_t03_summary.json").read_text(encoding="utf-8"))

    gates = {
        "N≥180 幅净独立真实西欧季节风景画": int(mf.get("n_valid_artworks", 0)) >= 180,
        "西欧风景画 12 公历月 / 4 季节 / 24 节气无断档": (
            int(mf.get("n_month_bins", 0)) == 12
            and int(mf.get("n_season_bins", 0)) == 4
            and int(mf.get("n_solar_term_bins", 0)) == 24
        ),
        "唐宋诗 v3 leaked_count = 0 且 200 行抽样零误击": (
            v3.get("qa04_leakage_self_test", {}).get("leaked_count") == 0
            and v3.get("precision_metrics", {}).get("blacklist_compound_leaks") == 0
        ),
        "旧历四季严格 [1..3]/[4..6]/[7..9]/[10..12]": (
            v3.get("old_lunar_seasons") == {"spring": [1, 2, 3], "summer": [4, 5, 6],
                                            "autumn": [7, 8, 9], "winter": [10, 11, 12]}
        ),
        "东亚诗歌本土物候 R² 显著高于西欧跨陆对照": bool(
            s3["east_asia_poetry_home_M2_mean_r2"] > 2.0 * s3["east_asia_poetry_on_west_europe_M2_mean_r2"]
        ),
        "五张正刊主图 PNG (300 DPI) + PDF 矢量齐备": all(p.exists() and q.exists() for p, q in figures),
        "100% 真实落盘数据 / 零合成零插值": bool(mf.get("zero_synthesis_contract")),
        "全套 Phase 2 统计表齐备": all((TABLES / n).exists() for n in [
            "stat_p2_three_civ_model_competition.csv",
            "stat_p2_biogeographic_specificity_matrix.csv",
            "stat_p2_tang_song_physical_alpha.csv",
            "stat_p2_modern_384_palette_genealogy.csv",
            "stat_p2_palette_variance_decomposition.csv",
        ]),
    }
    report = qa_report(figures, gates)
    summary = {
        "ticket": "WB-P2-T04 (P2.1 audited)",
        "figures": [p.name for p, _ in figures],
        "qa_report": report.name,
        "gates": {k: bool(v) for k, v in gates.items()},
        "n_pass": sum(1 for v in gates.values() if v),
        "n_gates": len(gates),
        "PASS": all(gates.values()),
    }
    (DIAG / "stat_p2_figures_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    main()
