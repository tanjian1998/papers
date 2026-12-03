#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""s04_generate_nhb_english_figures.py -- Nature Human Behaviour English Figure Suite.

Generates 100% English, Nature-style publication figures (180 mm double-column,
300 DPI PNG + vector PDF with editable Type-42 TrueType outlines, Okabe-Ito
colorblind-safe palette, bold lowercase panel labels a/b/c):
  Main Figures (manuscript/figures/):
    - Fig1.{pdf,png}: Environmental "Mean Mire" & first-order chromatic surprise
    - Fig2.{pdf,png}: Cross-media Bandwidth-Derivative Law & biogeographic specificity
    - Fig3.{pdf,png}: Tri-civilizational winter contrast compensation
    - Fig4.{pdf,png}: Tang-to-Song southward migration natural experiment
    - Fig5.{pdf,png}: Millennial poetic genealogy of modern 384-color Solar Term canon
  Extended Data Figures (manuscript/figures/):
    - Extended_Data_Fig1.{pdf,png}: Artwork-level (N=416) winter contrast homeostasis
      & 1860 Plein-Air optical transition (Pre-1860 Studio vs Post-1860 Plein-Air)
    - Extended_Data_Fig2.{pdf,png}: 24-solar-term (T=24) high-resolution model competition
      & BH-FDR q-value calibration
    - Extended_Data_Fig3.{pdf,png}: Multi-decadal MODIS climate-epoch invariance
      (2001-2008, 2009-2016, 2017-2025) & alpha profile-likelihood curves
"""
from __future__ import annotations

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
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
TABLES = ROOT / "results" / "phase2_global" / "tables"
OUT = ROOT / "manuscript" / "figures"
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.family"] = "sans-serif"
plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial", "Helvetica"]
plt.rcParams["axes.unicode_minus"] = True
plt.rcParams["figure.dpi"] = 120
plt.rcParams["savefig.dpi"] = 350
plt.rcParams["pdf.fonttype"] = 42
plt.rcParams["ps.fonttype"] = 42
plt.rcParams["axes.spines.top"] = False
plt.rcParams["axes.spines.right"] = False

OI = {
    "black": "#1A1A1A", "orange": "#E69F00", "sky": "#56B4E9",
    "green": "#009E73", "yellow": "#F0E442", "blue": "#0072B2",
    "vermilion": "#D55E00", "purple": "#CC79A7", "crimson": "#B22222",
    "brown": "#8C4A00", "slate": "#556270",
}
INK = "#1A1A1A"
MM = 1.0 / 25.4
DOUBLE_W = 180.0 * MM

ST_EN = [
    "Lichun", "Yushui", "Jingzhe", "Chunfen", "Qingming", "Guyu",
    "Lixia", "Xiaoman", "Mangzhong", "Xiazhi", "Xiaoshu", "Dashu",
    "Liqiu", "Chushu", "Bailu", "Qiufen", "Hanlu", "Shuangjiang",
    "Lidong", "Xiaoxue", "Daxue", "Dongzhi", "Xiaohan", "Dahan",
]

CUL_EN = {
    "Tang_YR": "Tang Poetry (Yellow River)",
    "Song_JN": "Song Poetry (Jiangnan)",
    "Tang_All": "Tang Poetry (All China)",
    "Song_All": "Song Poetry (All China)",
    "Song_Exact": "Song Poetry (Exact 1-bin)",
    "Heian_Kasane": "Heian Silk (Kasane)",
    "Western_Painting": "European Painting (N=416)",
}
CIV_COLOR = {
    "Song_All": OI["vermilion"],
    "Song_Exact": OI["crimson"],
    "Song_JN": OI["blue"],
    "Tang_All": OI["orange"],
    "Tang_YR": OI["brown"],
    "Western_Painting": OI["green"],
    "Heian_Kasane": OI["purple"],
}
BASE_EN = {
    "cn_yellow_river_core": "Yellow River\n(35N)",
    "cn_jiangnan_core": "Jiangnan\n(30.5N)",
    "jp_kyoto_kansai": "Kyoto\n(35N)",
    "eu_western_temperate": "W. Europe\n(48-52N)",
    "phenocam_na": "N. America\nPhenoCam",
}


def _save(fig, stem: str):
    png = OUT / f"{stem}.png"
    pdf = OUT / f"{stem}.pdf"
    fig.savefig(png, dpi=350, bbox_inches="tight", facecolor="white")
    fig.savefig(pdf, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"  saved {stem}.pdf / .png", flush=True)


def _z(x):
    x = np.asarray(x, dtype=float)
    m, s = np.nanmean(x), np.nanstd(x)
    return (x - m) / (s if s > 1e-12 else 1.0)


def _headroom(ax, twin=None, factor: float = 1.32):
    for a in ((ax,) if twin is None else (ax, twin)):
        lo, hi = a.get_ylim()
        a.set_ylim(lo, lo + (hi - lo) * factor)


def _legend_merged(ax, axes, **kw):
    hs, ls = [], []
    for a in axes:
        h, l = a.get_legend_handles_labels()
        hs += h
        ls += l
    ax.legend(hs, ls, **kw)


def _panel(ax, letter: str, title: str, fontsize: float = 8.6):
    ax.set_title(f"{letter}   {title}", loc="left", fontsize=fontsize, fontweight="bold", pad=6)


# ===========================================================================
# Fig. 1 | Environmental Mean Mire & First-Order Chromatic Surprise
# ===========================================================================
def build_fig1(D: dict):
    m, po, k, pa, cn = D["modis"], D["poetry"], D["kasane"], D["painting"], D["cn384"]
    fig = plt.figure(figsize=(DOUBLE_W, 5.6))
    gs = GridSpec(2, 2, figure=fig, height_ratios=[1.05, 1.0], hspace=0.48, wspace=0.38)
    axA = fig.add_subplot(gs[0, :])
    axB = fig.add_subplot(gs[1, 0])
    axC = fig.add_subplot(gs[1, 1])

    nat = m[m.period_bin == "2001_2025"]
    axA.scatter(nat["mean_oklab_a"], nat["mean_oklab_b"], s=18, alpha=0.65,
                c=OI["sky"], label="MODIS natural surface mean (4 ecoregions x 24 solar terms; n = 96)", edgecolors="none")
    axA.scatter(cn["oklab_a"], cn["oklab_b"], s=10, alpha=0.45, c=OI["orange"],
                label="Modern 24-Solar-Term canon (384 swatches)", edgecolors="none")
    pv = po[(po.dynasty == "All") & (po.geo_macro_region == "all_china")
            & (po.filter_mode == "strict_phenological")
            & (po.anchor_mode == "all_anchored")
            & (po.time_bin_type == "solar_term_24")].dropna(subset=["weighted_oklab_a", "weighted_oklab_b"])
    axA.scatter(pv["weighted_oklab_a"], pv["weighted_oklab_b"], s=26, alpha=0.88,
                c=OI["vermilion"], marker="^", label="Tang-Song poetic centroids (24 solar terms)", edgecolors="none")
    ks = k[(k.time_bin_type == "solar_term_24") & (k.weighting == "uniform_1.0")]
    if "mean_omote_oklab_a" in ks.columns:
        axA.scatter(ks["mean_omote_oklab_a"], ks["mean_omote_oklab_b"], s=24, alpha=0.85,
                    c=OI["purple"], marker="D", label="Heian Kasane outer-silk centroids (n = 24)", edgecolors="none")
    pw = pa[pa.time_bin_type == "gregorian_month_12"]
    axA.scatter(pw["lower_mean_oklab_a"], pw["lower_mean_oklab_b"], s=28, alpha=0.90,
                c=OI["green"], marker="s", label="European landscape ground layer (12 months; N = 416)", edgecolors="none")
    axA.axhline(0, color="#CCCCCC", lw=0.7, zorder=0)
    axA.axvline(0, color="#CCCCCC", lw=0.7, zorder=0)
    axA.set_xlabel("Perceptual OKLab a* (green <-- 0 --> red)", fontsize=7.8)
    axA.set_ylabel("Perceptual OKLab b* (blue <-- 0 --> yellow)", fontsize=7.8)
    _panel(axA, "a", "The environmental 'Mean Mire' versus high-chroma cultural seasonal manifolds", 9.0)
    axA.legend(fontsize=6.2, loc="upper right", frameon=True, framealpha=0.92, ncol=2)
    axA.tick_params(labelsize=7.0)

    # b) Spring green: +S_t phase lead over static G_t
    jn = m[(m.region_id == "cn_jiangnan_core") & (m.period_bin == "2001_2025")].sort_values("solar_term_index")
    pc_g = po[(po.dynasty == "Song") & (po.geo_macro_region == "all_china")
              & (po.filter_mode == "strict_phenological")
              & (po.anchor_mode == "exact_bin_observational")
              & (po.time_bin_type == "lunar_month_12")].sort_values("time_bin_index")
    x_lunar_g = 2.0 * pc_g["time_bin_index"].to_numpy(float) - 0.5

    axB.plot(jn["solar_term_index"], _z(jn["pos_surprise_chroma_C"]), "-o", ms=3.0,
             color=OI["green"], lw=1.5, label="MODIS positive chroma surprise +S_t (M2)")
    axB.plot(jn["solar_term_index"], _z(jn["greenness_index"]), "-s", ms=2.6,
             color=OI["sky"], lw=1.3, alpha=0.85, label="MODIS static greenness G_t (M1)")
    axB2 = axB.twinx()
    axB2.spines["top"].set_visible(False)
    axB2.spines["right"].set_visible(True)
    axB2.plot(x_lunar_g, pc_g["share_green_foliage"], "^--", ms=4.0,
              color=OI["vermilion"], lw=1.6, label="Song Exact green share (r = +0.80; dR^2 rank 1/12)")
    axB2.set_ylabel("Poetic green share", color=OI["vermilion"], fontsize=7.2)
    axB2.tick_params(axis="y", labelsize=6.6, colors=OI["vermilion"])
    axB.set_xlim(0.5, 24.5)
    axB.set_xticks([1, 5, 9, 13, 17, 21, 24])
    axB.set_xticklabels(["Lichun", "Qingming", "Mangzhong", "Liqiu", "Hanlu", "Daxue", "Dahan"], rotation=22, ha="right", fontsize=6.2)
    axB.set_xlabel("24 Solar Terms (lunar months aligned at midpoints)", fontsize=7.2)
    axB.set_ylabel("Standardized phenology (z)", fontsize=7.2)
    _panel(axB, "b", "Spring green locks onto +S_t ahead of midsummer G_t", 8.2)
    _headroom(axB, axB2, 1.35)
    _legend_merged(axB, [axB, axB2], fontsize=5.6, loc="upper center", ncol=1, framealpha=0.92)
    axB.tick_params(labelsize=6.6)

    # c) Autumn yellow: -dG/dt senescence velocity locking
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
             color=OI["orange"], lw=1.5, label="MODIS senescence velocity V- (M2)")
    axC.plot(ph["solar_term_index"], _z(ph["senescence_velocity_gcc"]), ":", ms=2.8,
             color=OI["blue"], lw=1.5, label="Oblique PhenoCam browning velocity")
    axC2 = axC.twinx()
    axC2.spines["top"].set_visible(False)
    axC2.spines["right"].set_visible(True)
    axC2.plot(x_lunar_y, pc_y["share_yellow_autumn"], "s--", ms=4.0,
              color=OI["vermilion"], lw=1.6, label="Song Jiangnan yellow share (r = +0.82; dR^2 rank 2/12)")
    axC2.set_ylabel("Poetic yellow share", color=OI["vermilion"], fontsize=7.2)
    axC2.tick_params(axis="y", labelsize=6.6, colors=OI["vermilion"])
    axC.set_xlim(0.5, 24.5)
    axC.set_xticks([1, 5, 9, 13, 17, 21, 24])
    axC.set_xticklabels(["Lichun", "Qingming", "Mangzhong", "Liqiu", "Hanlu", "Daxue", "Dahan"], rotation=22, ha="right", fontsize=6.2)
    axC.set_xlabel("24 Solar Terms (Lunar Month 9 = Hanlu-Shuangjiang)", fontsize=7.2)
    axC.set_ylabel("Standardized phenology (z)", fontsize=7.2)
    _panel(axC, "c", "Autumn gold locks onto dual-sensor senescence V-", 8.2)
    _headroom(axC, axC2, 1.35)
    _legend_merged(axC, [axC, axC2], fontsize=5.6, loc="upper left", ncol=1, framealpha=0.92)
    axC.tick_params(labelsize=6.6)

    _save(fig, "Fig1")


# ===========================================================================
# Fig. 2 | Cross-Media Bandwidth-Derivative Law & Biogeographic Specificity
# ===========================================================================
def build_fig2():
    md = pd.read_csv(TABLES / "stat_p2_three_civ_model_competition.csv")
    mx = pd.read_csv(TABLES / "stat_p2_biogeographic_specificity_matrix.csv")
    fig = plt.figure(figsize=(DOUBLE_W, 6.2))
    gs = GridSpec(2, 2, figure=fig, height_ratios=[1.08, 1.12], hspace=0.50, wspace=0.52)
    axA = fig.add_subplot(gs[0, :])
    axB = fig.add_subplot(gs[1, 0])
    axC = fig.add_subplot(gs[1, 1])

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

    ch_en = {
        "share_green_foliage": "Spring green",
        "share_yellow_autumn": "Autumn yellow",
        "share_green_layer": "Green silk layer",
        "lower_share_green_foliage": "Ground foliage",
        "lower_share_white_snow": "Winter snow",
        "lower_share_yellow_autumn": "Autumn ochre",
    }
    short_cul = {
        "Tang_YR": "Tang (YR)", "Song_JN": "Song (JN)", "Tang_All": "Tang (All)",
        "Song_All": "Song (All)", "Song_Exact": "Song (Exact 1-bin)",
        "Heian_Kasane": "Heian Kasane", "Western_Painting": "Euro. Painting",
    }
    labels = [f"{short_cul.get(r.culture, r.culture)} - {ch_en.get(r.channel, r.channel)}" for r in sub.itertuples()]
    vals = sub["delta_aic_M2_minus_M1"].to_numpy(float)
    ypos = np.arange(len(vals))
    colors = [OI["vermilion"] if v < 0 else OI["sky"] for v in vals]
    axA.barh(ypos, vals, color=colors, height=0.68, alpha=0.90)
    axA.axvline(0, color=INK, lw=0.9)
    axA.axvline(-2, color=OI["vermilion"], lw=0.6, ls=":")
    axA.axvline(2, color=OI["blue"], lw=0.6, ls=":")
    axA.set_yticks(ypos)
    axA.set_yticklabels(labels, fontsize=6.4)
    axA.set_xlabel("Delta AIC (M2 - M1): negative (vermilion) favors 1st-order derivative/surprise M2; positive (sky blue) favors 0th-order state M1", fontsize=7.2)
    _panel(axA, "a", "Equal-complexity (k = 2) native-habitat model competition across three civilizations", 8.6)
    axA.tick_params(labelsize=6.6)
    axA.invert_yaxis()

    # b) Bandwidth-Derivative Hierarchy
    native_m2 = sub.groupby("culture")["akaike_weight"].mean().sort_values(ascending=True)
    y_b = np.arange(len(native_m2))
    bar_cols = [CIV_COLOR.get(c, OI["blue"]) for c in native_m2.index]
    axB.barh(y_b, native_m2.to_numpy(float), color=bar_cols, height=0.62, alpha=0.90)
    axB.set_yticks(y_b)
    axB.set_yticklabels([short_cul.get(c, c) for c in native_m2.index], fontsize=6.8)
    axB.set_xlim(0, 1.18)
    axB.set_xlabel("Mean native-habitat M2 Akaike weight (w_M2)", fontsize=7.2)
    _panel(axB, "b", "Media bandwidth-derivative hierarchy", 8.4)
    axB.tick_params(labelsize=6.6)
    for i, v in enumerate(native_m2.to_numpy(float)):
        axB.text(v + 0.02, i, f"{v:.2f}", va="center", ha="left", fontsize=6.5, fontweight="bold")

    # c) Biogeographic specificity matrix
    keep_rows = [
        ("Song_All", "share_yellow_autumn", "r2_M2", "Song All: Autumn [M2]"),
        ("Song_JN", "share_yellow_autumn", "r2_M2", "Song JN: Autumn [M2]"),
        ("Tang_YR", "share_yellow_autumn", "r2_M2", "Tang YR: Autumn [M2]"),
        ("Song_Exact", "share_green_foliage", "r2_M2", "Song Exact: Spring [M2]"),
        ("Tang_All", "share_green_foliage", "r2_M2", "Tang All: Spring [M2]"),
        ("Heian_Kasane", "share_green_layer", "r2_M1", "Heian Silk: Green [M1]"),
        ("Western_Painting", "lower_share_white_snow", "r2_M1", "Euro. Paint: Snow [M1]"),
        ("Western_Painting", "lower_share_green_foliage", "r2_M1", "Euro. Paint: Green [M1]"),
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

    axC.spines["top"].set_visible(True)
    axC.spines["right"].set_visible(True)
    im = axC.imshow(mat, cmap="YlGnBu", aspect="auto", norm=Normalize(vmin=0.0, vmax=0.88))
    axC.set_xticks(np.arange(len(order_cols)))
    axC.set_xticklabels([BASE_EN[c] for c in order_cols], rotation=25, ha="right", fontsize=6.0)
    axC.set_yticks(np.arange(len(row_labels)))
    axC.set_yticklabels(row_labels, fontsize=6.1)
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            v = mat[i, j]
            if np.isfinite(v):
                axC.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=5.8,
                         color="white" if v > 0.44 else INK)
    _panel(axC, "c", "Biogeographic specificity matrix (R^2)", 8.4)
    cb = fig.colorbar(im, ax=axC, fraction=0.045, pad=0.03)
    cb.ax.tick_params(labelsize=6.2)

    _save(fig, "Fig2")


# ===========================================================================
# Fig. 3 | Tri-Civilizational Winter Entropy Collapse & Contrast Compensation
# ===========================================================================
def build_fig3(D: dict):
    m, k, po, pa = D["modis"], D["kasane"], D["poetry"], D["painting"]
    ky = m[(m.region_id == "jp_kyoto_kansai") & (m.period_bin == "2001_2025")].sort_values("solar_term_index")
    fig = plt.figure(figsize=(DOUBLE_W, 4.9))
    gs = GridSpec(1, 3, figure=fig, wspace=0.48)
    axA, axB, axC = (fig.add_subplot(gs[0, i]) for i in range(3))

    # a) Heian Kasane
    kk = k[(k.time_bin_type == "solar_term_24") & (k.weighting == "uniform_1.0")].sort_values("time_bin_index")
    axA.plot(ky["solar_term_index"], _z(ky["greenness_index"]), "-o", ms=2.6,
             color=OI["green"], lw=1.4, label="Kyoto MODIS greenness G_t")
    axA.plot(ky["solar_term_index"], _z(ky["spatial_entropy_bits"]), "-s", ms=2.6,
             color=OI["blue"], lw=1.3, label="Kyoto chromatic entropy H_t")
    axA2 = axA.twinx()
    axA2.spines["top"].set_visible(False)
    axA2.spines["right"].set_visible(True)
    axA2.plot(kk["time_bin_index"], _z(kk["share_green_layer"]), "^--", ms=3.0,
              color=OI["orange"], lw=1.4, label="Kasane green silk (r = +0.77)")
    axA2.plot(kk["time_bin_index"], _z(kk["mean_pair_contrast_de"]), "d:", ms=3.2,
              color=OI["purple"], lw=1.6, label="Outer-inner dE (r = -0.86, rank 1/12)")
    axA2.set_ylabel("Kasane response (z)", fontsize=6.8)
    axA2.tick_params(labelsize=6.2)
    axA.set_xlabel("24 Solar Terms (1-24)", fontsize=7.0)
    axA.set_ylabel("Natural phenology (z)", fontsize=7.0)
    _panel(axA, "a", "Heian silk: anti-phase dE", 8.0)
    _headroom(axA, axA2, 1.40)
    _legend_merged(axA, [axA, axA2], fontsize=5.0, loc="upper center", ncol=1, framealpha=0.92)
    axA.tick_params(labelsize=6.4)

    # b) Tang/Song poetry winter snow + crimson plum
    for dyn, col, dlab in (("Tang", OI["vermilion"], "Tang"), ("Song", OI["blue"], "Song")):
        p = po[(po.dynasty == dyn) & (po.geo_macro_region == "all_china")
               & (po.filter_mode == "strict_phenological")
               & (po.anchor_mode == "observational_scene")
               & (po.time_bin_type == "lunar_month_12")].sort_values("time_bin_index")
        winter_comp = p["share_white_snow_frost"] + p["share_red_pink_floral"]
        axB.plot(p["time_bin_index"], winter_comp, "-o", ms=3.0,
                 color=col, lw=1.5, label=f"{dlab}: snow-white + red-plum")
        axB.plot(p["time_bin_index"], p["share_green_foliage"], "--", ms=2.6,
                 color=col, lw=1.1, alpha=0.65, label=f"{dlab}: green foliage")
    axB.axvspan(9.5, 12.4, color=OI["sky"], alpha=0.18, label="Mid-winter (Lunar 10-12)")
    axB.set_xlabel("Lunar month (1-12)", fontsize=7.0)
    axB.set_ylabel("Macroscopic color share", fontsize=7.0)
    _panel(axB, "b", "Poetry: snow-plum transition", 8.0)
    _headroom(axB, None, 1.40)
    axB.legend(fontsize=5.0, ncol=1, loc="upper center", framealpha=0.92)
    axB.tick_params(labelsize=6.4)

    # c) European oil painting contrast homeostasis
    pw = pa[pa.time_bin_type == "gregorian_month_12"].sort_values("time_bin_index")
    axC.plot(pw["time_bin_index"], pw["lower_spatial_entropy_bits"], "-o", ms=3.2,
             color=OI["blue"], lw=1.5, label="Ground entropy H_t (-53% in winter)")
    axC.plot(pw["time_bin_index"], pw["lower_intra_painting_contrast_de"], "-s", ms=3.2,
             color=OI["vermilion"], lw=1.6, label="Intra-canvas contrast dE_90-10 (~0.41)")
    axC.plot(pw["time_bin_index"], pw["lower_share_white_snow"] * 3.0, "^:", ms=3.0,
             color=OI["green"], lw=1.3, label="Ground snow share (x3)")
    axC.axvspan(11.5, 12.4, color=OI["sky"], alpha=0.18)
    axC.axvspan(0.6, 2.5, color=OI["sky"], alpha=0.18, label="Gregorian winter (Dec-Feb)")
    axC.set_xlabel("Gregorian month (1-12; N = 416)", fontsize=7.0)
    axC.set_ylabel("Canvas pixel statistic", fontsize=7.0)
    _panel(axC, "c", "Painting: contrast homeostasis", 8.0)
    _headroom(axC, None, 1.40)
    axC.legend(fontsize=5.0, loc="upper center", ncol=1, framealpha=0.92)
    axC.tick_params(labelsize=6.4)

    _save(fig, "Fig3")


# ===========================================================================
# Fig. 4 | Tang -> Song Southward Migration Natural Experiment
# ===========================================================================
def build_fig4(D: dict):
    a = pd.read_csv(TABLES / "stat_p2_tang_song_physical_alpha.csv")
    m = D["modis"]
    fig = plt.figure(figsize=(DOUBLE_W, 4.5))
    gs = GridSpec(1, 2, figure=fig, wspace=0.48, width_ratios=[1.0, 1.15])
    axA, axB = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])

    yr = m[(m.region_id == "cn_yellow_river_core") & (m.period_bin == "2001_2025")].sort_values("solar_term_index")
    jn = m[(m.region_id == "cn_jiangnan_core") & (m.period_bin == "2001_2025")].sort_values("solar_term_index")
    axA.plot(yr["solar_term_index"], yr["greenness_index"], "-o", ms=2.8,
             color=OI["orange"], lw=1.5, label="Yellow River 35N (temperate deciduous)")
    axA.plot(jn["solar_term_index"], jn["greenness_index"], "-s", ms=2.8,
             color=OI["green"], lw=1.5, label="Jiangnan 30.5N (subtropical evergreen/mixed)")
    axA.axvspan(2.5, 7.5, color=OI["green"], alpha=0.10, label="Jiangnan early-spring green-up lead")
    axA.axvspan(19.5, 24.4, color=OI["sky"], alpha=0.14, label="Winter evergreen gap (+0.0097)")
    axA.axhline(0, color="#CCCCCC", lw=0.7)
    axA.set_xlabel("24 Solar Terms (1 Lichun ... 24 Dahan)", fontsize=7.4)
    axA.set_ylabel("MODIS physical greenness G_t", fontsize=7.4)
    _panel(axA, "a", "Zhu Kezhen's phenological gradient (35N vs 30.5N)", 8.3)
    _headroom(axA, None, 1.28)
    axA.legend(fontsize=5.8, loc="upper left", framealpha=0.92)
    axA.tick_params(labelsize=6.6)

    en_case = {
        "Song_ritual": "Song ritual / solar-term\n(n = 79)",
        "Tang_All_obs": "Tang observational\n(All China; n = 3,925)",
        "Song_JN_obs": "Song observational\n(Jiangnan; n = 859)",
        "Song_All_obs": "Song observational\n(All China; n = 13,683)",
        "Song_JN_exact": "Song exact 1-month\n(Jiangnan; n = 389)",
    }
    yp = np.arange(len(a))
    ylabs = []
    for i, r in enumerate(a.itertuples()):
        key = str(r.case).split(" ")[0]
        ylabs.append(en_case.get(key, str(r.case)))
        axB.hlines(i, r.boot_ci_lo, r.boot_ci_hi, color=OI["blue"], lw=2.4, alpha=0.85,
                   label="Within-month multinomial 95% CI" if i == 0 else None)
        axB.hlines(i, r.profile_ci_lo, r.profile_ci_hi, color=OI["orange"], lw=1.1, alpha=0.85, linestyles=":",
                   label="Profile-likelihood 95% CI" if i == 0 else None)
        axB.plot([r.alpha], [i], "o", ms=6.2, color=OI["vermilion"], zorder=4,
                 label="Point estimate (alpha_hat)" if i == 0 else None)
        axB.text(min(r.alpha + 0.03, 0.94), i + 0.22, f"{r.alpha:.2f}",
                 fontsize=6.5, color=INK, fontweight="bold")
    axB.set_yticks(yp)
    axB.set_yticklabels(ylabs, fontsize=6.5)
    axB.set_xlim(-0.06, 1.08)
    axB.set_ylim(-0.7, len(a) - 0.15)
    axB.axvline(0, color=OI["orange"], lw=0.9, ls="--")
    axB.axvline(1, color=OI["green"], lw=0.9, ls="--")
    axB.set_xlabel("Satellite convex-combination weight alpha_hat (0 = Yellow River, 1 = Jiangnan)", fontsize=7.2)
    _panel(axB, "b", "Observational plasticity vs ritual calendrical imprint", 8.3)
    axB.legend(fontsize=5.6, loc="lower right", framealpha=0.92)
    axB.tick_params(labelsize=6.6)

    _save(fig, "Fig4")


# ===========================================================================
# Fig. 5 | Modern 384-Color Solar-Term Wheel & Variance Decomposition
# ===========================================================================
def build_fig5():
    gene = pd.read_csv(TABLES / "stat_p2_modern_384_palette_genealogy.csv").sort_values("bin")
    var = pd.read_csv(TABLES / "stat_p2_palette_variance_decomposition.csv")

    fig = plt.figure(figsize=(DOUBLE_W, 5.2))
    gs = GridSpec(1, 2, figure=fig, wspace=0.38, width_ratios=[1.02, 1.06])
    axA = fig.add_subplot(gs[0, 0], projection="polar")
    axB = fig.add_subplot(gs[0, 1])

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
    axA.set_xticklabels(ST_EN, fontsize=5.0)
    axA.spines["polar"].set_visible(False)
    axA.grid(False)
    axA.set_title("a   True perceptual OKLab->sRGB wheel (24 Solar Terms)",
                  fontsize=8.3, fontweight="bold", pad=14)

    ring_handles = [
        Patch(facecolor=gene["modis_true_hex"].iloc[6], edgecolor="#666666", label="Inner ring: MODIS natural surface (D65)"),
        Patch(facecolor=gene["poetry_true_hex"].iloc[16], edgecolor="#666666", label="Middle ring: Tang-Song poetic centroid"),
        Patch(facecolor=gene["cn384_true_hex"].iloc[2], edgecolor="#666666", label="Outer ring: Modern 384-color Solar Term canon"),
    ]
    fig.legend(handles=ring_handles, loc="lower center", bbox_to_anchor=(0.5, -0.01),
               ncol=3, fontsize=6.0, frameon=False)
    fig.subplots_adjust(bottom=0.18)

    blocks = ["M1_static", "M2_derivative_surprise", "M3_entropy", "poetic_prior"]
    blab = {
        "M1_static": "M1: Static\nsurface mean",
        "M2_derivative_surprise": "M2: Phenological\nsurprise",
        "M3_entropy": "M3: Spatial\nentropy",
        "poetic_prior": "Millennial\npoetic prior",
    }
    t_cfg = [
        ("mean_chroma_C", "Mean chroma C*", OI["blue"]),
        ("share_green", "Spring green share", OI["green"]),
        ("share_yellow", "Autumn yellow share", OI["orange"]),
        ("share_white", "Winter white share", OI["purple"]),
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
    axB.set_xticklabels([blab[b] for b in blocks], fontsize=6.5)
    axB.set_ylabel("Unique partial R^2 (drop-one-block loss)", fontsize=7.4)
    _panel(axB, "b", "Variance decomposition of 384-swatch Solar Term system", 8.3)
    _headroom(axB, None, 1.25)
    axB.legend(fontsize=6.0, ncol=2, loc="upper right", framealpha=0.92)
    axB.tick_params(labelsize=6.6)
    axB.axhline(0, color=INK, lw=0.8)

    _save(fig, "Fig5")


# ===========================================================================
# Extended Data Fig. 1 | Artwork-Level (N=416) Optical Transition & Homeostasis
# ===========================================================================
def build_ed_fig1():
    raw = pd.read_csv(INTERIM / "western_painting_artwork_level_v1.csv")
    ok = raw[raw["status"] == "OK"].copy()
    st2 = pd.read_csv(TABLES / "stat_ext_02_painting_strata_robustness.csv")

    season_months = {"Spring": [3, 4, 5], "Summer": [6, 7, 8], "Autumn": [9, 10, 11], "Winter": [12, 1, 2]}

    def get_season(ms_str: str) -> str:
        ms = [int(x) for x in str(ms_str).split(",") if x.strip().isdigit()]
        if not ms:
            return "Unknown"
        return max(season_months.keys(), key=lambda s: sum(1 for m in ms if m in season_months[s]))

    ok["Season"] = ok["matched_months"].apply(get_season)
    s_order = ["Spring", "Summer", "Autumn", "Winter"]

    fig = plt.figure(figsize=(DOUBLE_W, 5.0))
    gs = GridSpec(1, 2, figure=fig, wspace=0.40, width_ratios=[1.12, 1.0])
    axA, axB = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])

    # a) Artwork-level seasonal distributions (N=416): Ground Entropy H_t vs Whole-Canvas Contrast dE_90-10
    x = np.arange(len(s_order))
    ent_means, ent_sems, de_means, de_sems, ns = [], [], [], [], []
    for s in s_order:
        sub = ok[ok["Season"] == s]
        ns.append(len(sub))
        ev = sub["lower_spatial_entropy_bits"].dropna().to_numpy(float)
        dv = sub["full_intra_painting_contrast_de"].dropna().to_numpy(float)
        ent_means.append(np.mean(ev))
        ent_sems.append(np.std(ev, ddof=1) / np.sqrt(len(ev)))
        de_means.append(np.mean(dv))
        de_sems.append(np.std(dv, ddof=1) / np.sqrt(len(dv)))

    axA.errorbar(x - 0.08, ent_means, yerr=1.96 * np.array(ent_sems), fmt="-o", ms=5.5,
                 color=OI["blue"], lw=1.7, capsize=3.5,
                 label="Ground chromatic entropy H_t (Kruskal P = 2.1e-11)")
    axA.errorbar(x + 0.08, de_means, yerr=1.96 * np.array(de_sems), fmt="-s", ms=5.5,
                 color=OI["vermilion"], lw=1.7, capsize=3.5,
                 label="Whole-canvas contrast dE_90-10 (Kruskal P = 0.30, n.s.)")
    axA.set_xticks(x)
    axA.set_xticklabels([f"{s}\n(n={n})" for s, n in zip(s_order, ns)], fontsize=6.8)
    axA.set_ylabel("Individual canvas metric (mean +/- 95% CI)", fontsize=7.4)
    _panel(axA, "a", "Canvas-level winter entropy collapse vs contrast homeostasis", 8.2)
    _headroom(axA, None, 1.30)
    axA.legend(fontsize=5.8, loc="upper right", framealpha=0.92)
    axA.tick_params(labelsize=6.6)

    # b) Pre-1860 Studio (n=122) vs Post-1860 Plein-Air Impressionist (n=261) + Sky/Ground stratification
    bar_rows = [
        ("All_Clean_Paintings (N=416)", "full_share_white_snow", "Full canvas snow\n(sky cloud混入; N=416)"),
        ("All_Clean_Paintings (N=416)", "lower_share_white_snow", "Ground-layer snow\n(sky removed; N=416)"),
        ("Pre1860_Studio_Academic (1520-1859, n=122)", "lower_share_white_snow", "Pre-1860 Studio\nsnow (n=122)"),
        ("Post1860_PleinAir_Impressionist (1860-1923, n=261)", "lower_share_white_snow", "1860-1923 Plein-Air\nsnow (n=261)"),
        ("Pre1860_Studio_Academic (1520-1859, n=122)", "lower_share_green_foliage", "Pre-1860 Studio\nfoliage (n=122)"),
        ("Post1860_PleinAir_Impressionist (1860-1923, n=261)", "lower_share_green_foliage", "1860-1923 Plein-Air\nfoliage (n=261)"),
    ]
    r2_m1, r2_m2, ylabs = [], [], []
    for st_name, ch_name, lab in bar_rows:
        hit = st2[(st2["stratum"] == st_name) & (st2["channel"] == ch_name)]
        if len(hit):
            r2_m1.append(float(hit["r2_M1_state"].iloc[0]))
            r2_m2.append(float(hit["r2_M2_velocity"].iloc[0]))
            ylabs.append(lab.replace("混入", "included"))
    yb = np.arange(len(ylabs))
    axB.barh(yb - 0.17, r2_m1, height=0.32, color=OI["sky"], label="M1: 0th-order MODIS state R^2")
    axB.barh(yb + 0.17, r2_m2, height=0.32, color=OI["vermilion"], label="M2: 1st-order MODIS velocity R^2")
    axB.set_yticks(yb)
    axB.set_yticklabels(ylabs, fontsize=6.1)
    axB.set_xlim(0, 0.80)
    axB.set_xlabel("Variance explained against European MODIS (R^2)", fontsize=7.2)
    _panel(axB, "b", "1860 Plein-Air transition & sky-ground stratification", 8.2)
    axB.legend(fontsize=5.8, loc="lower right", framealpha=0.92)
    axB.tick_params(labelsize=6.4)
    axB.invert_yaxis()

    _save(fig, "Extended_Data_Fig1")


# ===========================================================================
# Extended Data Fig. 2 | 24-Solar-Term (T=24) Resolution & BH-FDR Calibration
# ===========================================================================
def build_ed_fig2():
    t1 = pd.read_csv(TABLES / "stat_ext_01_fdr_and_24st_sensitivity.csv")
    fig = plt.figure(figsize=(DOUBLE_W, 4.8))
    gs = GridSpec(1, 2, figure=fig, wspace=0.46)
    axA, axB = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])

    # a) T=24 Solar-Term Resolution Delta AIC
    sub24 = t1[t1["resolution"] == "24_solar_terms"].sort_values("delta_aic_M2_minus_M1")
    ch_short = {
        "share_green_foliage": "Spring green",
        "share_yellow_autumn": "Autumn yellow",
        "share_green_layer": "Green silk",
        "lower_share_green_foliage": "Ground foliage",
        "lower_share_white_snow": "Ground snow",
    }
    labs24 = [f"{r.culture} - {ch_short.get(r.channel, r.channel)} (n={r.n_bins})" for r in sub24.itertuples()]
    vals24 = sub24["delta_aic_M2_minus_M1"].to_numpy(float)
    y24 = np.arange(len(vals24))
    cols24 = [OI["vermilion"] if v < 0 else OI["sky"] for v in vals24]
    axA.barh(y24, vals24, color=cols24, height=0.65, alpha=0.90)
    axA.axvline(0, color=INK, lw=0.9)
    axA.set_yticks(y24)
    axA.set_yticklabels(labs24, fontsize=6.2)
    axA.set_xlabel("Delta AIC (M2 - M1) at T = 24 solar-term resolution", fontsize=7.2)
    _panel(axA, "a", "24-solar-term (15 deg ecliptic) model competition", 8.2)
    axA.tick_params(labelsize=6.4)
    axA.invert_yaxis()

    # b) Pre-specified weighted model difference Delta R^2_w = R^2_w(M2) - R^2_w(M1)
    # with within-bin count bootstrap 95% CIs and exact 12-shift rank annotations
    sub12 = t1[(t1["resolution"] == "12_bins_primary") & (t1["winning_model"] == "M2_derivative")].copy()
    sub12 = sub12.sort_values("delta_wR2_M2_minus_M1", ascending=True)
    y12 = np.arange(len(sub12))
    labs12 = [f"{r.culture} - {ch_short.get(r.channel, r.channel)}" for r in sub12.itertuples()]
    for i, r in enumerate(sub12.itertuples()):
        if np.isfinite(r.delta_wR2_boot_ci_lo) and np.isfinite(r.delta_wR2_boot_ci_hi):
            axB.hlines(i, r.delta_wR2_boot_ci_lo, r.delta_wR2_boot_ci_hi, color=OI["blue"], lw=2.2, alpha=0.85,
                       label="Within-bin count 95% CI" if i == 0 else None)
        axB.plot([r.delta_wR2_M2_minus_M1], [i], "o", ms=5.8, color=OI["vermilion"], zorder=4,
                 label="Weighted dR^2_w (M2 - M1)" if i == 0 else None)
        axB.text(max(float(r.delta_wR2_boot_ci_hi if np.isfinite(r.delta_wR2_boot_ci_hi) else r.delta_wR2_M2_minus_M1) + 0.02, 0.45),
                 i, f"rk {int(r.shift_rank_diff_wR2)}/12", va="center", ha="left", fontsize=5.8, color=INK)
    axB.axvline(0, color=INK, ls="--", lw=0.9)
    axB.set_yticks(y12)
    axB.set_yticklabels(labs12, fontsize=6.1)
    axB.set_xlim(-0.22, 1.05)
    axB.set_xlabel("Weighted model difference dR^2_w = R^2_w(M2) - R^2_w(M1)", fontsize=7.1)
    _panel(axB, "b", "Paired weighted model difference & exact 12-shift ranks", 8.1)
    axB.legend(fontsize=5.7, loc="lower right", framealpha=0.92)
    axB.tick_params(labelsize=6.3)

    _save(fig, "Extended_Data_Fig2")


# ===========================================================================
# Extended Data Fig. 3 | Multi-Decadal MODIS Climate Epoch Invariance & Alpha Profiles
# ===========================================================================
def build_ed_fig3():
    t4 = pd.read_csv(TABLES / "stat_ext_04_climate_epoch_invariance.csv")
    prof = pd.read_csv(TABLES / "stat_p2_alpha_profile_likelihood.csv")

    fig = plt.figure(figsize=(DOUBLE_W, 4.6))
    gs = GridSpec(1, 2, figure=fig, wspace=0.42)
    axA, axB = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])

    # a) Multi-decadal stability across 2001-2008, 2009-2016, 2017-2025, 2001-2025
    x = np.arange(len(t4))
    ep_labs = [e.replace("_", "-") for e in t4["modis_epoch"]]
    axA.plot(x, t4["song_exact_green_w_M2"], "-o", ms=5.0, color=OI["vermilion"], lw=1.6,
             label="Song Exact spring: w_M2 (0.95-1.00)")
    axA.plot(x, t4["song_exact_yellow_w_M2"], "-^", ms=5.0, color=OI["orange"], lw=1.6,
             label="Song Exact autumn: w_M2 (0.98-1.00)")
    axA.plot(x, t4["western_snow_w_M1"], "-s", ms=5.0, color=OI["green"], lw=1.6,
             label="European Painting snow: w_M1 (0.95-0.99)")
    axA.plot(x, t4["alpha_song_jn_obs"], "--D", ms=4.8, color=OI["blue"], lw=1.4,
             label="Song Jiangnan alpha_hat (0.55-1.00)")
    axA.plot(x, t4["alpha_song_ritual"], ":v", ms=5.0, color=OI["purple"], lw=1.5,
             label="Song Ritual alpha_hat (0.00 across all epochs)")
    axA.set_xticks(x)
    axA.set_xticklabels(ep_labs, fontsize=6.8)
    axA.set_ylim(-0.05, 1.18)
    axA.set_xlabel("Independent MODIS climate epoch", fontsize=7.2)
    axA.set_ylabel("Akaike weight / adaptation parameter alpha_hat", fontsize=7.2)
    _panel(axA, "a", "Invariance across 25 years of regional climate warming", 8.2)
    axA.legend(fontsize=5.5, loc="center right", framealpha=0.92)
    axA.tick_params(labelsize=6.5)

    # b) Profile likelihood Delta RSS curves over alpha in [0, 1]
    case_en = {
        "Song_ritual": ("Song ritual (alpha=0.00)", OI["purple"], ":"),
        "Tang_All_obs": ("Tang All obs (alpha=0.07)", OI["orange"], "--"),
        "Song_JN_obs": ("Song Jiangnan obs (alpha=0.61)", OI["blue"], "-"),
        "Song_All_obs": ("Song All obs (alpha=0.66)", OI["vermilion"], "-"),
        "Song_JN_exact": ("Song Jiangnan exact (alpha=0.71)", OI["green"], "-."),
    }
    for raw_case, grp in prof.groupby("case", sort=False):
        key = str(raw_case).split(" ")[0]
        lab, col, ls = case_en.get(key, (str(raw_case), INK, "-"))
        g = grp.sort_values("alpha_grid")
        drss = g["rss"].to_numpy(float) - float(g["rss"].min())
        axB.plot(g["alpha_grid"], drss, linestyle=ls, color=col, lw=1.6, label=lab)
    axB.set_xlabel("Convex-combination weight alpha (0 = Yellow River, 1 = Jiangnan)", fontsize=7.2)
    axB.set_ylabel("Profile Delta RSS (rss(alpha) - rss_min)", fontsize=7.2)
    _panel(axB, "b", "Three-channel joint profile-likelihood surfaces", 8.2)
    axB.legend(fontsize=5.7, loc="upper center", framealpha=0.92)
    axB.tick_params(labelsize=6.5)

    _save(fig, "Extended_Data_Fig3")


def main():
    D = {
        "modis": pd.read_csv(PROCESSED / "env_modis_mcd43a4_24st_by_region_v2.csv"),
        "pheno": pd.read_csv(PROCESSED / "env_phenocam_24st_calibration_v2.csv"),
        "poetry": pd.read_csv(PROCESSED / "cul_tang_song_poetry_seasonal_colors_v3.csv"),
        "kasane": pd.read_csv(PROCESSED / "cul_kasane_irome_24st_and_12m_agg_v2.csv"),
        "painting": pd.read_csv(PROCESSED / "cul_western_painting_seasonal_v1.csv"),
        "cn384": pd.read_csv(PROCESSED / "cul_cn_384_traditional_24st_bench_v1.csv"),
    }
    build_fig1(D)
    build_fig2()
    build_fig3(D)
    build_fig4(D)
    build_fig5()
    build_ed_fig1()
    build_ed_fig2()
    build_ed_fig3()


if __name__ == "__main__":
    main()
