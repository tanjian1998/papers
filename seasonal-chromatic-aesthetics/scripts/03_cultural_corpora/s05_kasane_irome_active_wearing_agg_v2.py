#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WB-R2-T03 | Kasane no Irome: expand real wearing intervals into an Active Wearing Set.

R1 root cause #6: a cross-month record like 「十一月より二月まで」 was collapsed
to a single midpoint solar term, piling 40+ records onto ST04/10/16/22 and
manufacturing 9 empty bins.  R2 expands each record across EVERY lunar month and
solar term it was actually worn, keeping the v1 95-row detail table untouched.

Outputs data/processed/cul_kasane_irome_24st_and_12m_agg_v2.csv with separate
Omote / Ura / combined layer statistics and mean pair contrast (Delta E).

NOTE (honesty): an independent R1 recheck found the claimed antiphase
r(DeltaE, Kyoto greenness) = -0.506 was NOT reproducible (+0.218 with our
reconstruction).  This script therefore emits the raw monthly DeltaE series so
R2-T04 can re-test winter compensation from scratch instead of assuming it.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT / "data" / "processed"
INTERIM_DIR = ROOT / "data" / "interim"
V1_CSV = PROCESSED_DIR / "cul_kasane_irome_seasonal_palettes_v1.csv"
OUT_CSV = PROCESSED_DIR / "cul_kasane_irome_24st_and_12m_agg_v2.csv"
MANIFEST = ROOT / "data" / "raw" / "kasane_irome_round2_manifest.json"
CFG = ROOT / "configs" / "study_regions_and_solar_terms.json"

SEED = 20261202
# Traditional Japanese kyureki (lunar) seasons matching study_regions_and_solar_terms.json:
# Spring (立春..谷雨) = lunar months 1..3; Summer = 4..6; Autumn = 7..9; Winter = 10..12.
SEASON_MONTHS = {"spring": [1, 2, 3], "summer": [4, 5, 6],
                 "autumn": [7, 8, 9], "winter": [10, 11, 12]}

# Colour-layer keyword sets (Japanese dye names, traditional + variant glyphs).
GREEN = ["萌黄", "萌黃", "淡萌黄", "濃萌黄", "青", "緑", "綠", "柳", "若草",
         "松葉", "木賊", "若緑", "青緑", "常磐", "深緑", "浅葱", "浅蔥", "薄青"]
RED = ["紅", "红", "梅", "桜", "櫻", "桃", "蘇芳", "苏芳", "茜", "緋", "绯",
       "赤", "朱", "躑躅", "紅梅", "濃紅", "淡紅", "薄紅"]
YELLOW = ["黄", "黃", "朽葉", "朽叶", "山吹", "女郎花", "櫨", "栌", "香",
          "金", "鬱金", "黄櫨", "梔子", "支子"]
WHITE = ["白", "雪", "氷", "冰", "卯の花", "卯花", "白練", "練"]


def _has(name: str, words) -> bool:
    return any(w in name for w in words)


def _fn(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _expand_months(row):
    """Return (months, is_interval) from v1 lunar_month_start/end."""
    a, b = _fn(row["lunar_month_start"]), _fn(row["lunar_month_end"])
    if a is None or b is None:
        return [], False
    a, b = int(round(a)), int(round(b))
    if not (1 <= a <= 12 and 1 <= b <= 12):
        return [], False
    if a <= b:
        return list(range(a, b + 1)), True
    # cross-year interval, e.g. 11..2
    return list(range(a, 13)) + list(range(1, b + 1)), True


def _month_to_terms(month2term):
    return month2term


def run(verbose=True):
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    month2term = defaultdict(list)
    for s in cfg["solar_terms"]:
        month2term[s["approx_lunar_month"]].append(s["solar_term_index"])

    v1 = pd.read_csv(V1_CSV)
    assert len(v1) == 95, f"v1 kasane detail must be 95 rows, got {len(v1)}"

    records = []
    stats = defaultdict(int)
    for _, r in v1.iterrows():
        months, is_interval = _expand_months(r)
        if is_interval:
            stats["n_records_with_explicit_interval"] += 1
        else:
            months = SEASON_MONTHS.get(str(r["season_tag"]), [])
            stats["n_records_season_fallback"] += 1
            stats[f"n_season_fallback_{r['season_tag']}"] += 1
        if not months:
            stats["n_records_unmapped"] += 1
            continue
        if len(months) > 1:
            stats["n_records_multi_month"] += 1
        omote, ura = str(r["omote_color_name"]), str(r["ura_color_name"])
        de = _fn(r["pair_contrast_oklab_de"])
        rec = {
            "kasane_id": int(r["kasane_id"]), "name_ja": str(r["name_ja"]),
            "is_interval": is_interval, "season_tag": str(r["season_tag"]),
            "months": months,
            "omote_green": _has(omote, GREEN), "ura_green": _has(ura, GREEN),
            "omote_red": _has(omote, RED), "ura_red": _has(ura, RED),
            "omote_yellow": _has(omote, YELLOW), "ura_yellow": _has(ura, YELLOW),
            "omote_white": _has(omote, WHITE), "ura_white": _has(ura, WHITE),
            "de": de,
        }
        rec["green"] = rec["omote_green"] or rec["ura_green"]
        rec["red"] = rec["omote_red"] or rec["ura_red"]
        rec["yellow"] = rec["omote_yellow"] or rec["ura_yellow"]
        rec["white"] = rec["omote_white"] or rec["ura_white"]
        records.append(rec)
    assert records, "no kasane records expanded"

    rows = []
    for weighting in ("uniform_1.0", "seasonal_0.5_sensitivity", "explicit_interval_only"):
        for tbt, nbins in (("lunar_month_12", 12), ("solar_term_24", 24)):
            for idx in range(1, nbins + 1):
                active = []
                for rec in records:
                    if weighting == "explicit_interval_only" and not rec["is_interval"]:
                        continue
                    if tbt == "lunar_month_12":
                        hit = idx in rec["months"]
                    else:
                        hit = any(idx in month2term[m] for m in rec["months"])
                    if not hit:
                        continue
                    w = 0.5 if (weighting == "seasonal_0.5_sensitivity"
                                and not rec["is_interval"]) else 1.0
                    active.append((rec, w))
                n = len(active)
                row = {"time_bin_type": tbt, "time_bin_index": idx,
                       "weighting": weighting, "n_active_records": n,
                       "n_interval_records": sum(1 for r, _ in active if r["is_interval"])}
                if n == 0:
                    for key in ["share_green_layer", "share_red_pink_layer",
                                "share_yellow_autumn_layer", "share_white_snow_layer",
                                "share_omote_green_layer", "share_ura_green_layer",
                                "share_omote_white_layer", "share_ura_white_layer",
                                "mean_pair_contrast_de", "std_pair_contrast_de"]:
                        row[key] = np.nan
                else:
                    W = sum(w for _, w in active)
                    for key, field in [("share_green_layer", "green"),
                                       ("share_red_pink_layer", "red"),
                                       ("share_yellow_autumn_layer", "yellow"),
                                       ("share_white_snow_layer", "white"),
                                       ("share_omote_green_layer", "omote_green"),
                                       ("share_ura_green_layer", "ura_green"),
                                       ("share_omote_white_layer", "omote_white"),
                                       ("share_ura_white_layer", "ura_white")]:
                        row[key] = sum(w for r, w in active if r[field]) / W
                    valid = [(r["de"], w) for r, w in active if r["de"] is not None]
                    if valid:
                        Wd = sum(w for _, w in valid)
                        mu = sum(d * w for d, w in valid) / Wd
                        var = sum(w * (d - mu) ** 2 for d, w in valid) / Wd
                        row["mean_pair_contrast_de"] = mu
                        row["std_pair_contrast_de"] = math.sqrt(max(0.0, var))
                    else:
                        row["mean_pair_contrast_de"] = np.nan
                        row["std_pair_contrast_de"] = np.nan
                rows.append(row)

    df = pd.DataFrame(rows)
    df.to_csv(OUT_CSV, index=False, float_format="%.8f")

    # raw monthly DeltaE series for honest winter-compensation re-test
    winter = df[(df.time_bin_type == "lunar_month_12")
                & (df.weighting == "uniform_1.0")].sort_values("time_bin_index")
    monthly_de = {int(r.time_bin_index): r.mean_pair_contrast_de
                  for _, r in winter.iterrows()}
    manifest = {
        "ticket": "WB-R2-T03",
        "source_v1_detail": str(V1_CSV.relative_to(ROOT)),
        "n_v1_records": len(v1),
        "lexicon": {"green": GREEN, "red": RED, "yellow": YELLOW, "white": WHITE},
        "season_fallback_months": SEASON_MONTHS,
        "pipeline_stats": dict(stats),
        "monthly_mean_pair_contrast_de": monthly_de,
        "honesty_note": "R1 forensic audit claimed r(DeltaE, Kyoto G) = -0.506; "
                        "independent v1 recheck gave +0.218. R2-T04 must re-test "
                        "with these explicit active-wearing-set definitions.",
        "output_sha256": hashlib.sha256(OUT_CSV.read_bytes()).hexdigest(),
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- self-tests -------------------------------------------------------
    assert len(df) == 3 * (12 + 24), f"expected 108 rows, got {len(df)}"
    core = df[(df.time_bin_type == "lunar_month_12") & (df.weighting == "uniform_1.0")]
    assert (core.n_active_records > 0).all(), "every lunar month must have active records"
    assert df["share_green_layer"].dropna().between(0, 1).all()
    assert df["mean_pair_contrast_de"].dropna().ge(0).all()
    assert stats["n_records_with_explicit_interval"] >= 20, "interval expansion failed"

    summary = {
        "ticket": "WB-R2-T03", "output_csv": str(OUT_CSV.relative_to(ROOT)),
        "n_rows": len(df),
        "n_records_with_explicit_interval": stats["n_records_with_explicit_interval"],
        "n_records_season_fallback": stats["n_records_season_fallback"],
        "n_records_multi_month": stats["n_records_multi_month"],
        "n_records_unmapped": stats["n_records_unmapped"],
        "monthly_active_counts": core.set_index("time_bin_index")["n_active_records"].to_dict(),
        "monthly_share_green": {int(r.time_bin_index): round(r.share_green_layer, 4)
                                for _, r in core.iterrows()},
        "monthly_mean_pair_contrast_de": {k: (None if v is None or (isinstance(v, float) and math.isnan(v))
                                              else round(v, 5)) for k, v in monthly_de.items()},
        "self_test": "PASS",
    }
    if verbose:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    print(json.dumps(run(verbose=True), ensure_ascii=False, indent=2))
