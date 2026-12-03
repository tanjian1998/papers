#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WB-T04 | Tang/Song poetry: no-leakage seasonal colour extraction.

Real corpus: ``chinese-poetry/chinese-poetry`` master tarball, cached in
``data/raw/chinese_poetry_master.tar.gz`` (94,919,439 bytes, gzip-verified).
Poems live under ``全唐诗/`` -- BOTH ``poet.tang.*.json`` (58 files) and
``poet.song.*.json`` (255 files); the ``error/`` subdirectory duplicates are
excluded.  Each file holds 1000 poems with keys
``author / paragraphs(list[str]) / title / id``.  The corpus is TRADITIONAL
Chinese; every lexicon in the configs already carries both traditional and
simplified forms, so we match the original text directly instead of
normalising 300k poems (which would also erase variant glyph information).

Four-step no-leakage pipeline (strictly per WB-T04 ticket):

  1. Temporal anchoring at COUPLET level (two adjacent half-lines).  A couplet
     containing time words from two different seasons is discarded to avoid
     "春風...秋月..." season mixing.
  2. Step A: mask ALL solar-term / festival names -> [TIME_MASK] BEFORE any
     colour matching, so the 白 of 白露 can never be counted as a colour.
  3. Step B: mask the full metaphor_blacklist -> [META_MASK].
  4. Step C: ``strict_phenological`` keeps colour tokens only when the same
     couplet also contains >=1 natural_scene_anchor; single 青 is disambiguated
     by co-occurring flora (green prior) vs sky/mountain/water (blue prior).

Geo stratification uses ``chinese_historical_geo_anchors.json``.  Poems matching
BOTH northern and southern toponyms are flagged ``cross_regional_excluded`` and
are kept only in the ``all_china`` roll-up, so the two regional subsets stay pure.

Output: the strict 23-column table in ``configs/data_schemas.json`` (full
3 dynasty x 4 geo x 2 filter x (24+12) bin grid = 864 rows) plus a seeded
200-row audit sample for manual precision checking.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import random
import re
import sys
import tarfile
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "00_utils"))

from s01_color_space_transforms import srgb_hex_to_oklab_cielab  # noqa: E402
from s02_solar_longitude_24st import solar_term_name_zh  # noqa: E402

RAW_DIR = ROOT / "data" / "raw"
INTERIM_DIR = ROOT / "data" / "interim"
PROCESSED_DIR = ROOT / "data" / "processed"
TARBALL = RAW_DIR / "chinese_poetry_master.tar.gz"
LEX_CFG = ROOT / "configs" / "chinese_color_lexicon_seed.json"
GEO_CFG = ROOT / "configs" / "chinese_historical_geo_anchors.json"
SCHEMA = ROOT / "configs" / "data_schemas.json"
OUT_CSV = PROCESSED_DIR / "cul_tang_song_poetry_seasonal_colors_v1.csv"
AUDIT_CSV = INTERIM_DIR / "poetry_color_audit_sample_200.csv"
MANIFEST = RAW_DIR / "chinese_poetry_manifest.json"

SEED = 20261202
TAR_PREFIX = "chinese-poetry-master/全唐诗/"
SOURCE_URL = "https://codeload.github.com/chinese-poetry/chinese-poetry/tar.gz/refs/heads/master"

TERM_ALIASES = {
    1: ["立春"], 2: ["雨水"], 3: ["惊蛰", "驚蟄"], 4: ["春分"], 5: ["清明"],
    6: ["谷雨", "穀雨"], 7: ["立夏"], 8: ["小满", "小滿"], 9: ["芒种", "芒種"],
    10: ["夏至"], 11: ["小暑"], 12: ["大暑"], 13: ["立秋"],
    14: ["处暑", "處暑"], 15: ["白露"], 16: ["秋分"], 17: ["寒露"],
    18: ["霜降"], 19: ["立冬"], 20: ["小雪"], 21: ["大雪"], 22: ["冬至"],
    23: ["小寒"], 24: ["大寒"],
}
WARM_CATS = {"pink_peach_rouge", "red_vermilion_crimson", "yellow_gold_ochre"}
# RULE 1 explicitly names these idiomatic/temporal compounds; mask them in
# Step A so their colour characters can never be counted.
RULE1_EXTRA_MASKS = ["青天", "黃梅", "黄梅", "青春", "白日", "白晝", "白日"]
# Audit-driven Step B2: real-scene compounds whose colour character is part of
# a proper noun / activity name, NOT a colour description.  Kept explicit and
# recorded in the manifest so the precision decision is fully reviewable.
NON_COLOR_COMPOUND_MASKS = [
    "踏青", "踏靑", "牡丹", "丹桂", "朱槿", "黄粱", "黃粱", "黄梁", "黃梁",
    "青蚨", "白堕", "白墮", "青冢", "青塚", "丹井", "朱陈", "朱陳",
    "青囊", "白圭", "黄庭", "黃庭", "丹丘", "青丘", "白榆", "青琐", "青瑣",
]
GEO_REGIONS = ["yellow_river_north", "jiangnan_south", "all_china", "unlocated"]
FILTER_MODES = ["strict_phenological", "metaphor_removed_all"]
DYNasties = ["Tang", "Song", "All"]
SPLIT_RE = re.compile(r"[，。？！；、,.;:!?\s]+")
GREEN_CTX = set("草柳苔林叶葉麦麥秧芜蕪桑")
BLUE_CTX = set("天霄云雲山峰峯峦巒黛烟煙水")


def _build_lexicons():
    lex = json.loads(LEX_CFG.read_text(encoding="utf-8"))
    geo = json.loads(GEO_CFG.read_text(encoding="utf-8"))

    cats = lex["color_categories"]
    cat_ids = [c["category_id"] for c in cats]
    cat_hex = {}
    tokens = []  # (token, category_id), longest first
    for c in cats:
        cat_hex[c["category_id"]] = srgb_hex_to_oklab_cielab(c["canonical_srgb_hex"])
        for t in c["tokens"]:
            tokens.append((t, c["category_id"]))
    tokens.sort(key=lambda z: (-len(z[0]), z[0]))

    anchors = set()
    for group in lex["natural_scene_anchors"].values():
        anchors.update(group)

    term_alias2idx = {}
    for idx, aliases in TERM_ALIASES.items():
        for a in aliases:
            term_alias2idx[a] = idx
    month_alias2num = {}
    for m_str, aliases in lex["temporal_anchors_mapping"]["lunar_months_12"].items():
        for a in aliases:
            month_alias2num[a] = int(m_str)

    time_masks = list(dict.fromkeys(list(lex["temporal_name_masks"]) + RULE1_EXTRA_MASKS))
    time_masks.sort(key=lambda z: (-len(z), z))
    blacklist = sorted(set(lex["metaphor_blacklist"]), key=lambda z: (-len(z), z))
    non_color = sorted(set(NON_COLOR_COMPOUND_MASKS), key=lambda z: (-len(z), z))
    north = set(geo["yellow_river_north"]["toponyms"])
    south = set(geo["jiangnan_south"]["toponyms"])
    return {
        "cats": cats, "cat_ids": cat_ids, "cat_hex": cat_hex, "tokens": tokens,
        "anchors": anchors, "term_alias2idx": term_alias2idx,
        "month_alias2num": month_alias2num, "time_masks": time_masks,
        "blacklist": blacklist, "non_color": non_color,
        "north": north, "south": south,
    }


def _mask(text: str, words: list[str], placeholder: str) -> str:
    for w in words:
        if w in text:
            text = text.replace(w, placeholder)
    return text


def _extract_colors(half: str, tokens: list, anchors: set):
    """Return (list of category_id, masked work string). 青 disambiguated here."""
    work = half
    hits = []
    for token, cat in tokens:
        if token not in work:
            continue
        n = work.count(token)
        for _ in range(n):
            if token == "青":
                # Same-line context disambiguation (RULE 4 / Step C).
                if any(ch in GREEN_CTX for ch in half) and not any(ch in BLUE_CTX for ch in half):
                    cat_eff = "vivid_green_emerald"
                else:
                    cat_eff = "cyan_blue_indigo"
                hits.append(cat_eff)
            else:
                hits.append(cat)
        work = work.replace(token, "\u0000" * len(token))
    return hits, work


def _season_of_term(st: int) -> int:
    return (st - 1) // 6 + 1


def _season_of_month(m: int) -> int:
    return (m - 1) // 3 + 1


def _poem_files(t: tarfile.TarFile):
    tang, song = [], []
    for n in t.getnames():
        if not n.startswith(TAR_PREFIX) or "/error/" in n or not n.endswith(".json"):
            continue
        if "/poet.tang." in n:
            tang.append(n)
        elif "/poet.song." in n:
            song.append(n)
    return sorted(tang), sorted(song)


def _self_test_leakage(L: dict) -> dict:
    """QA-04 + Step-B2 precision guard: no time-word / proper-noun colour leakage."""
    def pipeline(s: str) -> str:
        return _mask(
            _mask(_mask(s, L["time_masks"], "[TIME_MASK]"),
                  L["blacklist"], "[META_MASK]"),
            L["non_color"], "[NOUN_MASK]",
        )

    cases = [
        # (text, masked word that must disappear, forbidden colour category)
        ("白露沾野草，時節忽復易。", "白露", "white_frost_snow"),
        ("小雪滿山頭，大雪壓青松。", "小雪", "white_frost_snow"),
        ("清明時節雨紛紛，路上行人欲斷魂。", "清明", "cyan_blue_indigo"),
        ("霜降碧天靜，秋事促西風。", "霜降", "white_frost_snow"),
        ("黃梅時節家家雨，青草池塘處處蛙。", "黃梅", "yellow_gold_ochre"),
        ("踏青二三月，牡丹生黃花。", "踏青", "red_vermilion_crimson"),
    ]
    char_of = {"白露": "白", "小雪": "雪", "清明": "清", "霜降": "霜", "黃梅": "黃"}
    leaked = 0
    for text, word, forbidden in cases:
        masked = pipeline(text)
        if word in masked:
            leaked += 1
        if word in char_of and char_of[word] in masked:
            leaked += 1
        hits, _ = _extract_colors(masked, L["tokens"], L["anchors"])
        if word in ("踏青", "牡丹") and forbidden in hits:
            leaked += 1
    assert leaked == 0, f"QA-04 FAILED: {leaked} leaked time-word / proper-noun colour characters"
    return {"leaked_count": leaked, "n_test_lines": len(cases),
            "step_b2_cases": ["踏青", "牡丹", "黃梅"]}


def run(verbose: bool = True) -> dict:
    for d in (INTERIM_DIR, PROCESSED_DIR):
        d.mkdir(parents=True, exist_ok=True)
    L = _build_lexicons()
    leak = _self_test_leakage(L)

    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    expected_cols = list(schema["tables"][OUT_CSV.name]["columns"].keys())

    # Incremental aggregation: never materialise millions of hit rows.
    agg = defaultdict(lambda: {"counts": defaultdict(int), "poems": set(), "n_mentions": 0})
    rng = random.Random(SEED)
    audit_reservoir = []
    stats = defaultdict(int)
    poem_seq = 0

    def add(key, cat_hits, pseq, has_anchor):
        a = agg[key]
        for c in cat_hits:
            a["counts"][c] += 1
        a["n_mentions"] += len(cat_hits)
        a["poems"].add(pseq)

    with tarfile.open(TARBALL, "r:gz") as t:
        tang_files, song_files = _poem_files(t)
        author_files = [n for n in t.getnames()
                        if n.startswith(TAR_PREFIX) and "authors." in n and n.endswith(".json")
                        and "/error/" not in n]
        for dynasty, files in (("Tang", tang_files), ("Song", song_files)):
            for fname in files:
                data = json.load(t.extractfile(fname))
                for poem in data:
                    poem_seq += 1
                    stats[f"n_poems_{dynasty}"] += 1
                    paras = poem.get("paragraphs") or []
                    if isinstance(paras, str):
                        try:
                            import ast
                            paras = ast.literal_eval(paras)
                        except Exception:  # noqa: BLE001
                            paras = [paras]
                    title = str(poem.get("title") or "")
                    full = title + "。" + "".join(str(p) for p in paras)

                    # ---- geographic stratification (whole poem) -----------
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
                    stats[f"n_geo_{geo_label}"] += 1
                    geo_targets = ["all_china"] if geo_label == "cross_regional_excluded" \
                        else [geo_label, "all_china"]

                    # ---- split into half-lines, then couplets -------------
                    halves = []
                    for p in paras:
                        halves.extend([h for h in SPLIT_RE.split(str(p)) if h])
                    if not halves:
                        continue
                    for i in range(0, len(halves), 2):
                        couplet_halves = halves[i:i + 2]
                        stats["n_couplets"] += 1
                        couplet = "，".join(couplet_halves)

                        # ---- 1. temporal anchoring (couplet-local) --------
                        term_bins, month_bins = [], []
                        seasons = set()
                        for alias, idx in L["term_alias2idx"].items():
                            if alias in couplet:
                                term_bins.append(idx)
                                seasons.add(_season_of_term(idx))
                        for alias, m in L["month_alias2num"].items():
                            if alias in couplet:
                                month_bins.append(m)
                                seasons.add(_season_of_month(m))
                        if not term_bins and not month_bins:
                            continue
                        if len(seasons) > 1:
                            stats["n_couplets_cross_season_excluded"] += 1
                            continue
                        stats["n_couplets_temporally_anchored"] += 1

                        # ---- 2. Step A + 3. Step B + 3b. Step B2 ----------
                        masked = _mask(couplet, L["time_masks"], "[TIME_MASK]")
                        masked = _mask(masked, L["blacklist"], "[META_MASK]")
                        masked = _mask(masked, L["non_color"], "[NOUN_MASK]")
                        masked_halves = [h for h in SPLIT_RE.split(masked) if h]

                        # ---- 4. Step C: colour extraction + gate -----------
                        all_hits = []
                        for h in masked_halves:
                            hits, _ = _extract_colors(h, L["tokens"], L["anchors"])
                            all_hits.extend(hits)
                        if not all_hits:
                            continue
                        stats["n_couplets_with_color"] += 1
                        stats[f"n_hit_couplets_{dynasty}"] += 1
                        if geo_label in ("yellow_river_north", "jiangnan_south"):
                            stats["n_hit_couplets_geo_located"] += 1
                        has_anchor = any(ch in L["anchors"] for ch in masked)
                        if has_anchor:
                            stats["n_couplets_phenological_gate_pass"] += 1

                        time_bins = []
                        if term_bins:
                            time_bins.append(("solar_term_24", int(term_bins[0])))
                        if month_bins:
                            time_bins.append(("lunar_month_12", int(month_bins[0])))

                        for dyn in (dynasty, "All"):
                            for g in geo_targets:
                                for tbt, bidx in time_bins:
                                    add((dyn, g, "metaphor_removed_all", tbt, bidx),
                                        all_hits, poem_seq, has_anchor)
                                    if has_anchor:
                                        add((dyn, g, "strict_phenological", tbt, bidx),
                                            all_hits, poem_seq, has_anchor)

                        # ---- seeded 200-row audit reservoir ---------------
                        if len(audit_reservoir) < 200:
                            audit_reservoir.append({
                                "dynasty": dynasty, "poem_id": poem.get("id", ""),
                                "author": poem.get("author", ""), "title": title,
                                "couplet_raw": couplet, "couplet_masked": masked,
                                "geo_macro_region": geo_label,
                                "time_bin_type": ";".join(x[0] for x in time_bins),
                                "time_bin_index": ";".join(str(x[1]) for x in time_bins),
                                "color_hit_categories": ";".join(all_hits),
                                "n_color_hits": len(all_hits),
                                "phenological_gate_pass": has_anchor,
                            })
                        else:
                            j = rng.randrange(poem_seq)
                            if j < 200:
                                audit_reservoir[j] = {
                                    "dynasty": dynasty, "poem_id": poem.get("id", ""),
                                    "author": poem.get("author", ""), "title": title,
                                    "couplet_raw": couplet, "couplet_masked": masked,
                                    "geo_macro_region": geo_label,
                                    "time_bin_type": ";".join(x[0] for x in time_bins),
                                    "time_bin_index": ";".join(str(x[1]) for x in time_bins),
                                    "color_hit_categories": ";".join(all_hits),
                                    "n_color_hits": len(all_hits),
                                    "phenological_gate_pass": has_anchor,
                                }

    # ---- build the full 864-row grid ------------------------------------
    rows = []
    cat_ids = L["cat_ids"]
    for dyn in DYNasties:
        for geo in GEO_REGIONS:
            for fm in FILTER_MODES:
                for tbt, nbins in (("solar_term_24", 24), ("lunar_month_12", 12)):
                    for bidx in range(1, nbins + 1):
                        a = agg.get((dyn, geo, fm, tbt, bidx))
                        row = {"dynasty": dyn, "geo_macro_region": geo,
                               "filter_mode": fm, "time_bin_type": tbt,
                               "time_bin_index": bidx}
                        if not a or a["n_mentions"] == 0:
                            row.update({"n_poems_total": 0, "n_color_mentions": 0})
                            for c in ("weighted_oklab_L", "weighted_oklab_a", "weighted_oklab_b",
                                      "weighted_oklch_C", "weighted_oklch_h_deg",
                                      "warm_color_share", "category_entropy_bits"):
                                row[c] = np.nan
                            for cid in cat_ids:
                                row[f"prop_{cid}"] = np.nan
                        else:
                            counts = a["counts"]
                            total = a["n_mentions"]
                            wL = wa = wb = 0.0
                            for cid in cat_ids:
                                w = counts.get(cid, 0)
                                if w:
                                    hx = L["cat_hex"][cid]
                                    wL += w * hx["oklab_L"]
                                    wa += w * hx["oklab_a"]
                                    wb += w * hx["oklab_b"]
                            wL, wa, wb = wL / total, wa / total, wb / total
                            probs = [counts.get(cid, 0) / total for cid in cat_ids]
                            ent = -sum(p * math.log2(p) for p in probs if p > 0)
                            warm = sum(counts.get(cid, 0) for cid in WARM_CATS) / total
                            row.update({
                                "n_poems_total": len(a["poems"]),
                                "n_color_mentions": total,
                                "weighted_oklab_L": wL, "weighted_oklab_a": wa,
                                "weighted_oklab_b": wb,
                                "weighted_oklch_C": math.hypot(wa, wb),
                                "weighted_oklch_h_deg": math.degrees(math.atan2(wb, wa)) % 360.0,
                                "warm_color_share": warm,
                                "category_entropy_bits": ent,
                            })
                            for cid in cat_ids:
                                row[f"prop_{cid}"] = counts.get(cid, 0) / total
                        rows.append(row)

    df = pd.DataFrame(rows)
    for c in expected_cols:
        if c not in df.columns:
            df[c] = np.nan
    df = df[expected_cols]
    df.to_csv(OUT_CSV, index=False, float_format="%.8f")

    audit = pd.DataFrame(audit_reservoir[:200])
    audit.to_csv(AUDIT_CSV, index=False, encoding="utf-8")

    manifest = {
        "source_url": SOURCE_URL,
        "cache_file": str(TARBALL.relative_to(ROOT)),
        "cache_bytes": TARBALL.stat().st_size,
        "cache_sha256": hashlib.sha256(TARBALL.read_bytes()).hexdigest(),
        "fetched_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "global_seed": SEED,
        "tarball_layout_note": "Both Tang and Song poems are under 全唐诗/; error/ duplicates excluded; no 全宋诗/ directory.",
        "n_tang_files": len(tang_files), "n_song_files": len(song_files),
        "n_author_metadata_files": len(author_files),
        "author_metadata_note": "Repo-bundled authors.tang.json / authors.song.json used; OpenQTS not fetched (extra network dependency, geographic stratification relies on the configured toponym dictionary).",
        "openqts_status": "not_used",
        "traditional_text_handling": "Lexicons carry traditional+simplified forms; original text matched directly (no full-corpus normalisation).",
        "n_color_categories": len(cat_ids),
        "rule1_extra_time_masks": RULE1_EXTRA_MASKS,
        "step_b2_non_color_compound_masks": NON_COLOR_COMPOUND_MASKS,
        "step_b2_rationale": "Audit-driven precision fix: 踏青 (spring outing), 牡丹 (peony) etc. contain colour characters but are not colour descriptions; masked before token extraction.",
        "qa04_leakage_self_test": leak,
        "pipeline_stats": dict(stats),
        "output_sha256": hashlib.sha256(OUT_CSV.read_bytes()).hexdigest(),
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- self-test assertions -------------------------------------------
    assert len(df) == 864, f"expected 864 grid rows, got {len(df)}"
    assert list(df.columns) == expected_cols, "column order violates data_schemas.json"
    assert leak["leaked_count"] == 0, "QA-04 leakage self-test failed"
    assert len(audit) == 200, f"audit sample must be 200 rows, got {len(audit)}"
    assert int(df["n_color_mentions"].sum()) > 0, "no colour mentions extracted"
    assert int(df["n_poems_total"].sum()) > 0, "no poems counted"
    assert df["weighted_oklab_L"].dropna().between(0, 1).all()
    assert df["warm_color_share"].dropna().between(0, 1).all()
    assert df["category_entropy_bits"].dropna().ge(0).all()

    summary = {
        "ticket": "WB-T04",
        "output_csv": str(OUT_CSV.relative_to(ROOT)),
        "n_rows": int(len(df)),
        "n_populated_rows": int((df["n_color_mentions"] > 0).sum()),
        "n_poems_tang": stats["n_poems_Tang"], "n_poems_song": stats["n_poems_Song"],
        "n_couplets": stats["n_couplets"],
        "n_couplets_temporally_anchored": stats["n_couplets_temporally_anchored"],
        "n_couplets_cross_season_excluded": stats["n_couplets_cross_season_excluded"],
        "n_couplets_with_color": stats["n_couplets_with_color"],
        "n_couplets_phenological_gate_pass": stats["n_couplets_phenological_gate_pass"],
        "n_cross_regional_excluded": stats["n_cross_regional_excluded"],
        "total_color_mentions": int(df[df.dynasty == "All"]["n_color_mentions"].sum()),
        "qa04_leaked_count": leak["leaked_count"],
        "audit_sample_rows": len(audit),
        "self_test": "PASS",
    }
    if verbose:
        print(f"[WB-T04] wrote {OUT_CSV.name}: {len(df)} rows | "
              f"poems T={stats['n_poems_Tang']} S={stats['n_poems_Song']}")
        print(f"[WB-T04] couplets anchored={stats['n_couplets_temporally_anchored']} "
              f"with_color={stats['n_couplets_with_color']} "
              f"gate_pass={stats['n_couplets_phenological_gate_pass']}")
        print("[WB-T04] QA-04 leakage self-test: PASS | self-test assertions: PASS")
    return summary


if __name__ == "__main__":
    print(json.dumps(run(verbose=True), ensure_ascii=False, indent=2))
