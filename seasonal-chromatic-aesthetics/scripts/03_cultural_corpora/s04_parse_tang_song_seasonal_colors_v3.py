#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WB-P2-T02 | Tang/Song poetry v3: exact old-calendar rerun + exact_bin layer.

Reuses the R2.1-AUDITED v2 parser (s04_parse_tang_song_seasonal_colors_v2.py)
by importing ALL of its pure functions -- ZERO code duplication, ZERO drift:

  * SEASON_MONTHS already fixed to traditional East-Asian lunar seasons
    spring=[1,2,3], summer=[4,5,6], autumn=[7,8,9], winter=[10,11,12]
  * STEP_B2_MASKS already contains 殷勤 / 翰墨 / 竹粉 / ...
  * RULE 5 title anchoring, RULE 6 longest-token-first, 5-D macro shares,
    QA-04 leakage self-test -- all inherited unchanged.

What v3 ADDS (tasks/WORKBUDDY_PHASE2_TASKS.md 2.2):
  * New anchor_mode `exact_bin_observational` = ONLY poems anchored to a
    SINGLE explicit lunar month or a SINGLE explicit solar term, with the
    broad 4-season title fallback (which smears one poem over 3 months)
    STRICTLY EXCLUDED.  No 3-month boxcar convolution, so the February
    green-up spike and September frost-leaf spike are no longer flattened.
  * v3 keeps observational_scene (large-sample, seasonal expansion),
    exact_bin_observational (precision layer) and ritual_propositional.
  * 200-row audit sample v3, leaked_count == 0.

Outputs (NONE overwrite *_v1.csv / *_v2.csv):
  data/processed/cul_tang_song_poetry_seasonal_colors_v3.csv
  data/interim/poetry_color_audit_sample_200_v3.csv
  data/raw/chinese_poetry_phase2_v3_manifest.json
"""
from __future__ import annotations

import ast
import datetime as dt
import hashlib
import json
import math
import random
import sys
import tarfile
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "scripts" / "00_utils"))

import s04_parse_tang_song_seasonal_colors_v2 as V2  # noqa: E402  (R2.1 audited)

TARBALL = V2.TARBALL
OUT_CSV = V2.PROCESSED_DIR / "cul_tang_song_poetry_seasonal_colors_v3.csv"
AUDIT_CSV = V2.INTERIM_DIR / "poetry_color_audit_sample_200_v3.csv"
MANIFEST = V2.RAW_DIR / "chinese_poetry_phase2_v3_manifest.json"
V2_CSV = V2.OUT_CSV  # read-only baseline, hash-checked before/after

SEED = V2.SEED
EXACT_MODE = "exact_bin_observational"
ANCHOR_MODES_V3 = list(V2.ANCHOR_MODES) + [EXACT_MODE]   # 4 modes


def run(verbose: bool = True) -> dict:
    for d in (V2.INTERIM_DIR, V2.PROCESSED_DIR):
        d.mkdir(parents=True, exist_ok=True)
    assert TARBALL.exists(), f"missing cached corpus {TARBALL}"
    v2_hash_before = hashlib.sha256(V2_CSV.read_bytes()).hexdigest() if V2_CSV.exists() else None

    L = V2._build_lexicons()
    leak = V2._self_test_leakage(L)
    # Hard contract: old lunar calendar MUST be the R2.1-fixed mapping.
    assert V2.SEASON_MONTHS == {"spring": [1, 2, 3], "summer": [4, 5, 6],
                                "autumn": [7, 8, 9], "winter": [10, 11, 12]}, \
        "R2.1 old-calendar fix is missing -- refuse to write v3"

    agg = defaultdict(lambda: {
        "counts": defaultdict(int), "counts_sens": defaultdict(int),
        "poems": set(), "n_mentions": 0, "sum_a": 0.0, "sum_a2": 0.0,
        "plant_qing": 0,
    })
    stats = defaultdict(int)
    rng = random.Random(SEED)
    audit: list[dict] = []
    poem_seq = 0

    def add(key, base, sens, pseq, plant_qing):
        a = agg[key]
        for c in base:
            a["counts"][c] += 1
            av = L["cat_hex"][c]["oklab_a"]
            a["sum_a"] += av
            a["sum_a2"] += av * av
        for c in sens:
            a["counts_sens"][c] += 1
        a["n_mentions"] += len(base)
        a["plant_qing"] += plant_qing
        a["poems"].add(pseq)

    with tarfile.open(TARBALL, "r:gz") as t:
        tang_files, song_files = V2._poem_files(t)
        for dynasty, files in (("Tang", tang_files), ("Song", song_files)):
            for fname in files:
                data = json.load(t.extractfile(fname))
                for poem in data:
                    poem_seq += 1
                    stats[f"n_poems_{dynasty}"] += 1
                    paras = poem.get("paragraphs") or []
                    if isinstance(paras, str):
                        try:
                            paras = ast.literal_eval(paras)
                        except Exception:
                            paras = [paras]
                    title = str(poem.get("title") or "")
                    full = title + "。" + "".join(str(p) for p in paras)

                    north_hit = any(w in full for w in L["north"])
                    south_hit = any(w in full for w in L["south"])
                    if north_hit and south_hit:
                        geo_label = "cross_regional_excluded"
                        stats["n_cross_regional_excluded"] += 1
                    elif north_hit:
                        geo_label = "yellow_river_north"
                    elif south_hit:
                        geo_label = "jiangnan_south"
                    else:
                        geo_label = "unlocated"
                    geo_targets = (["all_china"] if geo_label == "cross_regional_excluded"
                                   else [geo_label, "all_china"])

                    t_terms, t_months, t_seasons, t_ritual, t_season_hits = \
                        V2._title_anchors(title, L)
                    if t_terms or t_months:
                        stats["n_poems_with_title_anchor"] += 1

                    halves = []
                    for p in paras:
                        halves.extend([h for h in V2.SPLIT_RE.split(str(p)) if h])
                    if not halves:
                        continue
                    for i in range(0, len(halves), 2):
                        couplet_halves = halves[i:i + 2]
                        stats["n_couplets"] += 1
                        couplet = "，".join(couplet_halves)

                        c_terms, c_months, c_seasons, _ = V2._match_temporal(couplet, L)
                        if c_terms or c_months:
                            terms, months, seasons = c_terms, c_months, c_seasons
                            anchor_source = "couplet_explicit"
                            anchor_mode = "observational_scene"
                        elif t_terms or t_months:
                            terms, months, seasons = t_terms, t_months, t_seasons
                            anchor_source = ("title_solar_term_or_festival" if t_ritual
                                             else "title_seasonal_obs")
                            anchor_mode = ("ritual_propositional" if t_ritual
                                           else "observational_scene")
                        else:
                            continue
                        if len(seasons) > 1:
                            stats["n_couplets_cross_season_excluded"] += 1
                            continue
                        stats["n_couplets_temporally_anchored"] += 1
                        stats[f"n_anchor_{anchor_source}"] += 1

                        masked = V2._mask(couplet, L["time_masks"], "[TIME_MASK]")
                        masked = V2._mask(masked, L["blacklist"], "[META_MASK]")
                        masked = V2._mask(masked, L["compound"], "[NOUN_MASK]")
                        masked = V2._mask(masked, L["b2"], "[B2_MASK]")
                        masked_halves = [h for h in V2.SPLIT_RE.split(masked) if h]

                        base_all, sens_all, pq = [], [], 0
                        for h in masked_halves:
                            b, s, q = V2._extract_colors(h, L, L["anchors"])
                            base_all.extend(b)
                            sens_all.extend(s)
                            pq += q
                        if not base_all:
                            continue
                        stats["n_couplets_with_color"] += 1
                        stats[f"n_hit_couplets_{dynasty}"] += 1
                        if geo_label in ("yellow_river_north", "jiangnan_south"):
                            stats["n_hit_couplets_geo_located"] += 1
                        has_anchor = any(ch in L["anchors"] for ch in masked)
                        if has_anchor:
                            stats["n_couplets_phenological_gate_pass"] += 1

                        bins = []
                        if terms:
                            bins.append(("solar_term_24", int(sorted(terms)[0])))
                        for m in sorted(months):
                            bins.append(("lunar_month_12", m))

                        # ---- v3 EXACT-BIN precision layer ----------------------
                        # A poem is "exact" iff it maps to EXACTLY ONE time bin
                        # and does NOT come from the broad 4-season title
                        # fallback (which expands 1 poem into 3 months).
                        n_bins = (1 if terms else 0) + len(months)
                        is_exact = (n_bins == 1) and (not t_season_hits)
                        if is_exact:
                            stats["n_couplets_exact_bin"] += 1
                            stats[f"n_exact_bin_{dynasty}"] += 1
                            stats[f"n_exact_src_{anchor_source}"] += 1

                        modes = ["all_anchored", anchor_mode]
                        if is_exact:
                            modes.append(EXACT_MODE)

                        for dyn in (dynasty, "All"):
                            for g in geo_targets:
                                for tbt, bidx in bins:
                                    for fm in V2.FILTER_MODES:
                                        if fm == "strict_phenological" and not has_anchor:
                                            continue
                                        for am in modes:
                                            add((dyn, g, fm, tbt, bidx, am),
                                                base_all, sens_all, poem_seq, pq)

                        # ---- seeded 200-row audit reservoir --------------------
                        rec = {
                            "dynasty": dynasty, "poem_id": poem.get("id", ""),
                            "author": poem.get("author", ""), "title": title,
                            "anchor_source": anchor_source, "anchor_mode": anchor_mode,
                            "is_exact_bin": int(is_exact),
                            "n_time_bins": n_bins,
                            "season_fallback_smear": int(bool(t_season_hits)),
                            "couplet_raw": couplet, "couplet_masked": masked,
                            "geo_macro_region": geo_label,
                            "time_bins": ";".join(f"{a}:{b}" for a, b in bins),
                            "color_hit_categories": ";".join(base_all),
                            "n_color_hits": len(base_all),
                            "plant_qing_hits": pq,
                            "phenological_gate_pass": has_anchor,
                            "blacklist_compound_leak": int(any(
                                w in masked for w in L["compound"] + L["b2"])),
                        }
                        if len(audit) < 200:
                            audit.append(rec)
                        else:
                            j = rng.randrange(poem_seq)
                            if j < 200:
                                audit[j] = rec

    # ---- build full grid (4 anchor modes) --------------------------------
    cat_ids = L["cat_ids"]
    rows = []
    for dyn in V2.DYNasties:
        for geo in V2.GEO_REGIONS:
            for fm in V2.FILTER_MODES:
                for tbt, nbins in V2.TIME_AXES:
                    for bidx in range(1, nbins + 1):
                        for am in ANCHOR_MODES_V3:
                            a = agg.get((dyn, geo, fm, tbt, bidx, am))
                            row = {"dynasty": dyn, "geo_macro_region": geo,
                                   "filter_mode": fm, "time_bin_type": tbt,
                                   "time_bin_index": bidx, "anchor_mode": am}
                            if not a or a["n_mentions"] == 0:
                                row.update({"n_poems_total": 0, "n_color_mentions": 0})
                                for c in ("weighted_oklab_L", "weighted_oklab_a",
                                          "weighted_oklab_b", "weighted_oklch_C",
                                          "weighted_oklch_h_deg", "category_entropy_bits",
                                          "warm_color_share", "bimodal_a_std",
                                          "share_green_foliage", "share_green_with_plant_qing",
                                          "share_red_pink_floral", "share_yellow_autumn",
                                          "share_white_snow_frost", "share_cyan_dark_ink",
                                          "share_cyan_sky_water_qing"):
                                    row[c] = np.nan
                                for cid in cat_ids:
                                    row[f"prop_{cid}"] = np.nan
                            else:
                                cnt = a["counts"]
                                total = a["n_mentions"]
                                wL = wa = wb = 0.0
                                for cid in cat_ids:
                                    w = cnt.get(cid, 0)
                                    if w:
                                        hx = L["cat_hex"][cid]
                                        wL += w * hx["oklab_L"]
                                        wa += w * hx["oklab_a"]
                                        wb += w * hx["oklab_b"]
                                wL, wa, wb = wL / total, wa / total, wb / total
                                probs = [cnt.get(cid, 0) / total for cid in cat_ids]
                                ent = -sum(p * math.log2(p) for p in probs if p > 0)
                                warm = sum(cnt.get(cid, 0) for cid in
                                           ("pink_peach_rouge", "red_vermilion_crimson",
                                            "yellow_gold_ochre")) / total
                                var_a = max(0.0, a["sum_a2"] / total - (a["sum_a"] / total) ** 2)
                                macro = defaultdict(float)
                                for cid in cat_ids:
                                    macro[L["cat_macro"][cid]] += cnt.get(cid, 0) / total
                                sens = a["counts_sens"]
                                green_sens = (sens.get("tender_yellow_green", 0)
                                              + sens.get("vivid_green_emerald", 0)) / total
                                row.update({
                                    "n_poems_total": len(a["poems"]),
                                    "n_color_mentions": total,
                                    "weighted_oklab_L": wL, "weighted_oklab_a": wa,
                                    "weighted_oklab_b": wb,
                                    "weighted_oklch_C": math.hypot(wa, wb),
                                    "weighted_oklch_h_deg": math.degrees(math.atan2(wb, wa)) % 360,
                                    "category_entropy_bits": ent,
                                    "warm_color_share": warm,
                                    "bimodal_a_std": math.sqrt(var_a),
                                    "share_green_foliage": macro["green_foliage"],
                                    "share_green_with_plant_qing": green_sens,
                                    "share_red_pink_floral": macro["red_pink_floral"],
                                    "share_yellow_autumn": macro["yellow_autumn_ochre"],
                                    "share_white_snow_frost": macro["white_snow_frost"],
                                    "share_cyan_dark_ink": (macro["cyan_sky_water"]
                                                            + macro["purple_violet"]
                                                            + macro["black_dark_ink"]),
                                    "share_cyan_sky_water_qing": macro["cyan_sky_water"],
                                })
                                for cid in cat_ids:
                                    row[f"prop_{cid}"] = cnt.get(cid, 0) / total
                            rows.append(row)

    df = pd.DataFrame(rows)
    df.to_csv(OUT_CSV, index=False, float_format="%.8f")
    adf = pd.DataFrame(audit[:200])
    adf.to_csv(AUDIT_CSV, index=False, encoding="utf-8")

    n_leak = int(adf["blacklist_compound_leak"].sum()) if len(adf) else 0
    v2_hash_after = hashlib.sha256(V2_CSV.read_bytes()).hexdigest() if V2_CSV.exists() else None
    exact_mentions = int(df[df.anchor_mode == EXACT_MODE]["n_color_mentions"].sum())
    obs_mentions = int(df[df.anchor_mode == "observational_scene"]["n_color_mentions"].sum())

    manifest = {
        "ticket": "WB-P2-T02",
        "lexicon_version": "1.1.0",
        "base_parser": "scripts/03_cultural_corpora/s04_parse_tang_song_seasonal_colors_v2.py (R2.1 audited)",
        "source_cache": str(TARBALL.relative_to(ROOT)),
        "cache_bytes": TARBALL.stat().st_size,
        "cache_sha256": hashlib.sha256(TARBALL.read_bytes()).hexdigest(),
        "global_seed": SEED,
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "old_lunar_seasons": V2.SEASON_MONTHS,
        "old_lunar_seasons_contract": "spring=[1,2,3] summer=[4,5,6] "
                                      "autumn=[7,8,9] winter=[10,11,12] (R2.1 fixed)",
        "exact_bin_definition": {
            "mode": EXACT_MODE,
            "rule": "n_time_bins == 1 AND no broad 4-season title fallback; "
                    "single explicit lunar month OR single explicit solar term only. "
                    "NO 3-month boxcar smearing.",
            "n_couplets_exact_bin": stats["n_couplets_exact_bin"],
            "exact_color_mentions": exact_mentions,
            "observational_scene_color_mentions": obs_mentions,
            "note": "exact_bin_observational is a PRECISION layer across "
                    "ritual/observational provenance; reviewers can cross-filter "
                    "by anchor_mode and is_exact_bin in the 200-row audit sample.",
        },
        "anchor_modes": ANCHOR_MODES_V3,
        "qa04_leakage_self_test": leak,
        "precision_metrics": {
            "audit_sample_rows": len(adf),
            "blacklist_compound_leaks": n_leak,
            "false_hit_proxy_rate": n_leak / len(adf) if len(adf) else 1.0,
        },
        "pipeline_stats": dict(stats),
        "n_rows": len(df),
        "output_sha256": hashlib.sha256(OUT_CSV.read_bytes()).hexdigest(),
        "v2_baseline_unchanged": (v2_hash_before == v2_hash_after),
        "v2_baseline_sha256": v2_hash_after,
    }

    # ---- self-tests -------------------------------------------------------
    expected_rows = (len(V2.DYNasties) * len(V2.GEO_REGIONS) * len(V2.FILTER_MODES)
                     * sum(n for _, n in V2.TIME_AXES) * len(ANCHOR_MODES_V3))
    assert len(df) == expected_rows, f"expected {expected_rows} rows, got {len(df)}"
    assert leak["leaked_count"] == 0
    assert len(adf) == 200
    assert n_leak == 0
    assert stats["n_couplets_exact_bin"] > 0, "exact-bin layer is empty"
    assert 0 < exact_mentions < obs_mentions, "exact layer must be a strict precision subset"
    assert v2_hash_before == v2_hash_after, "v2 baseline was MODIFIED -- redline violation"
    core = df[(df.dynasty == "All") & (df.geo_macro_region == "all_china")
              & (df.filter_mode == "strict_phenological")
              & (df.anchor_mode == "all_anchored")]
    n_m12 = int((core[core.time_bin_type == "lunar_month_12"].n_color_mentions > 0).sum())
    n_st24 = int((core[core.time_bin_type == "solar_term_24"].n_color_mentions > 0).sum())
    assert n_m12 == 12, f"12 lunar months must be full, got {n_m12}"
    assert n_st24 >= 16, f"24-term coverage regressed: {n_st24}"

    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {
        "ticket": "WB-P2-T02", "output_csv": str(OUT_CSV.relative_to(ROOT)),
        "n_rows": len(df),
        "n_poems_tang": stats["n_poems_Tang"], "n_poems_song": stats["n_poems_Song"],
        "n_poems_with_title_anchor": stats["n_poems_with_title_anchor"],
        "n_couplets_temporally_anchored": stats["n_couplets_temporally_anchored"],
        "n_couplets_with_color": stats["n_couplets_with_color"],
        "n_couplets_exact_bin": stats["n_couplets_exact_bin"],
        "exact_color_mentions": exact_mentions,
        "observational_scene_color_mentions": obs_mentions,
        "lunar_month_12_coverage": n_m12, "solar_term_24_coverage": n_st24,
        "qa04_leaked_count": leak["leaked_count"],
        "blacklist_compound_leaks": n_leak,
        "audit_sample_rows": len(adf),
        "v2_baseline_unchanged": True,
        "self_test": "PASS",
    }
    if verbose:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    print(json.dumps(run(verbose=True), ensure_ascii=False, indent=2))
