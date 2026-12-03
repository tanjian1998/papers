#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""s00_clean_reaggregate_western_paintings.py -- P2.1 forensic hygiene pass.

Re-aggregates `data/interim/western_painting_artwork_level_v1.csv` into
`data/processed/cul_western_painting_seasonal_v1.csv` WITHOUT touching raw
pixel features, applying four transparent forensic rules caught in code audit:
  1. Exclude military-march idioms matched to token='march' ("on the march",
     "march across"): met_437260, met_437641, wd_Q18581586.
  2. Explicit season noun ("Spring") takes precedence over "ice" proxy in
     "Spring Evening During the Break-Up of the Ice" (wd_Q11871246 -> [3,4,5]).
  3. Deduplicate exact cross-source Met <-> Wikidata overlaps and identical
     pixel-hash duplicates so no single painting is double-counted.
  4. Fix Gregorian January -> Solar Terms [23 (小寒), 24 (大寒)] instead of
     [24, 1], yielding complete 24/24 solar-term coverage with zero imputation.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"

SOLAR_TERM_BINS = {
    1: [23, 24], 2: [1, 2], 3: [3, 4], 4: [5, 6], 5: [7, 8], 6: [9, 10],
    7: [11, 12], 8: [13, 14], 9: [15, 16], 10: [17, 18], 11: [19, 20],
    12: [21, 22],
}
SEASON_OF_MONTH = {
    12: "winter", 1: "winter", 2: "winter",
    3: "spring", 4: "spring", 5: "spring",
    6: "summer", 7: "summer", 8: "summer",
    9: "autumn", 10: "autumn", 11: "autumn",
}
AGG_COLS = [
    "lower_mean_oklab_L", "lower_mean_oklab_a", "lower_mean_oklab_b",
    "lower_mean_chroma_C", "lower_q90_chroma_C", "lower_greenness_index",
    "lower_yellowness_index", "lower_intra_painting_contrast_de",
    "lower_spatial_entropy_bits", "lower_q90_focus_greenness",
    "lower_q90_focus_yellowness", "lower_share_green_foliage",
    "lower_share_yellow_autumn", "lower_share_red_warm",
    "lower_share_white_snow", "lower_share_dark_earth_ochre",
    "full_mean_chroma_C", "full_q90_chroma_C",
]


def main() -> None:
    art_path = INTERIM / "western_painting_artwork_level_v1.csv"
    art = pd.read_csv(art_path)
    art["p2_1_audit_action"] = "kept"

    # 1) Military march idioms
    march_pat = re.compile(r"\b(on\s+the\s+march|march\s+across|march\s+to|march\s+from|march\s+of)\b", re.I)
    mask_mil = (art["status"] == "OK") & art["title"].fillna("").astype(str).apply(lambda s: bool(march_pat.search(s)))
    art.loc[mask_mil, "status"] = "excluded_military_march_idiom"
    art.loc[mask_mil, "p2_1_audit_action"] = "excluded_military_march_idiom"

    # 2) Explicit season noun precedence over ice proxy
    mask_spring_ice = (
        (art["status"] == "OK")
        & art["title"].fillna("").astype(str).str.contains(r"\bspring\b", case=False, regex=True, na=False)
        & (art["anchor_token"] == "ice")
    )
    art.loc[mask_spring_ice, "matched_months"] = "3,4,5"
    art.loc[mask_spring_ice, "anchor_token"] = "spring"
    art.loc[mask_spring_ice, "p2_1_audit_action"] = "reanchored_spring_over_ice"

    # 3) Deduplicate Met <-> Wikidata overlaps and identical-image Wikidata entries
    ok = art[art["status"] == "OK"].copy()
    ok["_ntitle"] = ok["title"].fillna("").astype(str).str.lower().str.replace(r"[^a-z0-9]+", " ", regex=True).str.strip()
    met_titles = set(ok[ok["museum_source"].str.contains("Met", na=False)]["_ntitle"])
    dup_met_wd_idx = ok[ok["museum_source"].str.contains("Wikidata", na=False) & ok["_ntitle"].isin(met_titles)].index
    art.loc[dup_met_wd_idx, "status"] = "duplicate_of_met_record"
    art.loc[dup_met_wd_idx, "p2_1_audit_action"] = "excluded_duplicate_of_met"

    ok2 = art[art["status"] == "OK"].copy()
    dup_px_idx = ok2[ok2.duplicated(subset=["image_bytes", "n_valid_pixels", "lower_mean_oklab_L"], keep="first")].index
    art.loc[dup_px_idx, "status"] = "duplicate_identical_image"
    art.loc[dup_px_idx, "p2_1_audit_action"] = "excluded_identical_image_dup"

    art.to_csv(art_path, index=False, float_format="%.8f")

    clean = art[art["status"] == "OK"].copy()
    clean["_months"] = clean["matched_months"].astype(str).apply(
        lambda s: [int(x) for x in s.split(",") if x.strip().isdigit()]
    )

    rows = []
    # 12 Gregorian months
    for m in range(1, 13):
        sub = clean[clean["_months"].apply(lambda ms: m in ms)]
        if sub.empty:
            continue
        w = sub["n_valid_pixels"].to_numpy(float)
        d = {
            "time_bin_type": "gregorian_month_12",
            "time_bin_index": m,
            "season": SEASON_OF_MONTH[m],
            "n_artworks": int(len(sub)),
            "n_explicit_month": int((sub["anchor_precision"] == "explicit_month").sum()),
            "n_valid_pixels": int(w.sum()),
        }
        for c in AGG_COLS:
            v = sub[c].to_numpy(float)
            okm = np.isfinite(v) & (w > 0)
            d[c] = float(np.average(v[okm], weights=w[okm])) if okm.any() else np.nan
        rows.append(d)

    # 4 seasons
    for idx, s in enumerate(("spring", "summer", "autumn", "winter"), 1):
        sub = clean[clean["_months"].apply(lambda ms: any(SEASON_OF_MONTH.get(mm) == s for mm in ms))]
        if sub.empty:
            continue
        w = sub["n_valid_pixels"].to_numpy(float)
        d = {
            "time_bin_type": "season_4",
            "time_bin_index": idx,
            "season": s,
            "n_artworks": int(len(sub)),
            "n_explicit_month": int((sub["anchor_precision"] == "explicit_month").sum()),
            "n_valid_pixels": int(w.sum()),
        }
        for c in AGG_COLS:
            v = sub[c].to_numpy(float)
            okm = np.isfinite(v) & (w > 0)
            d[c] = float(np.average(v[okm], weights=w[okm])) if okm.any() else np.nan
        rows.append(d)

    # 24 solar terms (with 1 -> [23, 24] fixed!)
    st_season = {st: SEASON_OF_MONTH[m] for m, sts in SOLAR_TERM_BINS.items() for st in sts}
    for st in range(1, 25):
        sub = clean[clean["_months"].apply(lambda ms: any(st in SOLAR_TERM_BINS.get(mm, []) for mm in ms))]
        if sub.empty:
            continue
        w = sub["n_valid_pixels"].to_numpy(float)
        d = {
            "time_bin_type": "solar_term_24",
            "time_bin_index": st,
            "season": st_season[st],
            "n_artworks": int(len(sub)),
            "n_explicit_month": int((sub["anchor_precision"] == "explicit_month").sum()),
            "n_valid_pixels": int(w.sum()),
        }
        for c in AGG_COLS:
            v = sub[c].to_numpy(float)
            okm = np.isfinite(v) & (w > 0)
            d[c] = float(np.average(v[okm], weights=w[okm])) if okm.any() else np.nan
        rows.append(d)

    agg = pd.DataFrame(rows)
    agg.to_csv(PROCESSED / "cul_western_painting_seasonal_v1.csv", index=False, float_format="%.8f")

    mf_path = RAW / "western_painting_manifest.json"
    if mf_path.exists():
        mf = json.loads(mf_path.read_text(encoding="utf-8"))
        mf["n_valid_artworks_raw_v1"] = 431
        mf["n_valid_artworks"] = int(len(clean))
        mf["n_solar_term_bins"] = int((agg["time_bin_type"] == "solar_term_24").sum())
        mf["agg_table_rows"] = int(len(agg))
        mf["status_counts"] = art["status"].value_counts().to_dict()
        mf["anchor_precision_counts"] = clean["anchor_precision"].value_counts().to_dict()
        mf["p2_1_hygiene_notes"] = {
            "excluded_military_march_idioms": int(mask_mil.sum()),
            "reanchored_spring_over_ice": int(mask_spring_ice.sum()),
            "excluded_met_wikidata_duplicates": int(len(dup_met_wd_idx)),
            "excluded_identical_image_duplicates": int(len(dup_px_idx)),
            "january_solar_terms_fixed_to": [23, 24],
        }
        mf_path.write_text(json.dumps(mf, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[P2.1-clean] clean unique artworks = {len(clean)} | "
          f"12m={(agg.time_bin_type=='gregorian_month_12').sum()} | "
          f"4s={(agg.time_bin_type=='season_4').sum()} | "
          f"24st={(agg.time_bin_type=='solar_term_24').sum()}")


if __name__ == "__main__":
    main()
