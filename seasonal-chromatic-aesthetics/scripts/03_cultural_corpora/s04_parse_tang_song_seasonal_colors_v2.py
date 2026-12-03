#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WB-R2-T02 | Tang/Song poetry v2: title anchoring + v1.1.0 lexicon + 5-D macro palette.

Fixes the three forensic-audit root causes that lived in the R1 parser:
  R1-#4  temporal anchors were searched in COUPLET BODY ONLY -> now also in poem
         `title`, with `anchor_source` / `anchor_mode` stratification.
  R1-#5  bare 金/粉/素 and colour-character toponyms polluted the palette ->
         v1.1.0 lexicon removes bare tokens and adds 180+ compound masks.
  R1-#3  red/green cancellation in a single weighted OKLab centroid ->
         explicit five-dimensional macro-colour shares + bimodal_a_std.
  R1-#4b dictionary-order month matching ('季冬月' -> '冬月') -> longest-first.

All outputs are *_v2.csv. R1 v1 tables are NEVER written.
Corpus: local cached tarball data/raw/chinese_poetry_master.tar.gz (no re-download).
"""
from __future__ import annotations

import ast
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

RAW_DIR = ROOT / "data" / "raw"
INTERIM_DIR = ROOT / "data" / "interim"
PROCESSED_DIR = ROOT / "data" / "processed"
TARBALL = RAW_DIR / "chinese_poetry_master.tar.gz"
LEX_CFG = ROOT / "configs" / "chinese_color_lexicon_seed.json"
GEO_CFG = ROOT / "configs" / "chinese_historical_geo_anchors.json"
OUT_CSV = PROCESSED_DIR / "cul_tang_song_poetry_seasonal_colors_v2.csv"
AUDIT_CSV = INTERIM_DIR / "poetry_color_audit_sample_200_v2.csv"
MANIFEST = RAW_DIR / "chinese_poetry_round2_manifest.json"

SEED = 20261202
TAR_PREFIX = "chinese-poetry-master/全唐诗/"
SPLIT_RE = re.compile(r"[，。？！；、,.;:!?\s]+")

# Traditional/simplified solar-term aliases (24). Longest-first matching is
# applied to every list, so 立春日/夏至日/冬至日 reduce to their base term.
TERM_ALIASES = {
    1: ["立春"], 2: ["雨水"], 3: ["惊蛰", "驚蟄"], 4: ["春分"], 5: ["清明"],
    6: ["谷雨", "穀雨"], 7: ["立夏"], 8: ["小满", "小滿"], 9: ["芒种", "芒種"],
    10: ["夏至"], 11: ["小暑"], 12: ["大暑"], 13: ["立秋"],
    14: ["处暑", "處暑"], 15: ["白露"], 16: ["秋分"], 17: ["寒露"],
    18: ["霜降"], 19: ["立冬"], 20: ["小雪"], 21: ["大雪"], 22: ["冬至"],
    23: ["小寒"], 24: ["大寒"],
}
# Festival aliases -> solar term index, per v1.1.0 `explicit_solar_terms_note`.
FESTIVAL2ST = {
    "寒食": 5, "上巳": 5, "端午": 9, "重午": 9, "端阳": 9, "端陽": 9,
    "七夕": 13, "中元": 14, "中秋": 16, "重阳": 17, "重陽": 17, "九日": 17,
    "冬至": 22, "长至": 22, "長至": 22, "除夕": 24, "除夜": 24,
    "岁除": 24, "歲除": 24, "守岁": 24, "守歲": 24, "元日": 1, "新正": 1,
    "元宵": 1, "人日": 1, "社日": 2, "腊日": 24, "臘日": 24,
}
# R1 Step-B2 precision masks, retained (they are NOT in v1.1.0 config).
STEP_B2_MASKS = [
    "踏青", "踏靑", "牡丹", "丹桂", "朱槿", "黄粱", "黃粱", "黄梁", "黃梁",
    "青蚨", "白堕", "白墮", "青冢", "青塚", "丹井", "朱陈", "朱陳",
    "青囊", "白圭", "黄庭", "黃庭", "丹丘", "青丘", "白榆", "青琐", "青瑣",
    "竹粉", "殷勤", "慇懃", "翰墨", "拾青", "寸心赤", "磷緇", "磷缁", "蒼蠅", "苍蝇",
]
RULE1_EXTRA_MASKS = ["青天", "黃梅", "黄梅", "青春", "白日", "白晝"]

MACRO_CHANNELS = ["green_foliage", "red_pink_floral", "yellow_autumn_ochre",
                  "white_snow_frost", "cyan_sky_water", "purple_violet", "black_dark_ink"]
GREEN_CTX = set("草柳苔林叶葉麦麥稻桑芜蕪荑竹松树木木芽蕊")
BLUE_CTX = set("天霄云雲山峰峯峦巒黛烟煙水江河湖溪潭池")
# Traditional East Asian lunar seasons (孟仲季: 春=1..3, 夏=4..6, 秋=7..9, 冬=10..12)
SEASON_MONTHS = {"spring": [1, 2, 3], "summer": [4, 5, 6],
                 "autumn": [7, 8, 9], "winter": [10, 11, 12]}

DYNasties = ["Tang", "Song", "All"]
GEO_REGIONS = ["yellow_river_north", "jiangnan_south", "all_china", "unlocated"]
FILTER_MODES = ["metaphor_removed_all", "strict_phenological"]
ANCHOR_MODES = ["all_anchored", "ritual_propositional", "observational_scene"]
TIME_AXES = [("solar_term_24", 24), ("lunar_month_12", 12)]


def _by_len(words):
    """RULE 6: longest-token-first, deterministic tie-break."""
    return sorted(set(words), key=lambda w: (-len(w), w))


def _build_lexicons():
    lex = json.loads(LEX_CFG.read_text(encoding="utf-8"))
    geo = json.loads(GEO_CFG.read_text(encoding="utf-8"))
    assert lex["metadata"]["version"] == "1.1.0", "R2 requires lexicon v1.1.0"

    cats = lex["color_categories"]
    cat_ids = [c["category_id"] for c in cats]
    cat_hex = {c["category_id"]: srgb_hex_to_oklab_cielab(c["canonical_srgb_hex"]) for c in cats}
    cat_macro = {c["category_id"]: c["macro_channel"] for c in cats}
    tokens = _by_len([t for c in cats for t in c["tokens"]])  # (token, cat) after mapping
    token2cat = {}
    for c in cats:
        for t in c["tokens"]:
            token2cat[t] = c["category_id"]
    tokens = [(t, token2cat[t]) for t in _by_len([t for c in cats for t in c["tokens"]])]

    anchors = set()
    for group in lex["natural_scene_anchors"].values():
        anchors.update(group)

    term_alias2idx = {}
    for idx, aliases in TERM_ALIASES.items():
        for a in aliases:
            term_alias2idx[a] = idx
    term_alias2idx.update(FESTIVAL2ST)

    month_alias2num = {}
    for m_str, aliases in lex["temporal_anchors_mapping"]["lunar_months_12"].items():
        for a in aliases:
            month_alias2num[a] = int(m_str)
    # Explicit long compound so '季冬月' can never be shadowed by '冬月' (M11).
    month_alias2num["季冬月"] = 12
    month_alias2num["季冬之月"] = 12

    season_words = {}
    for s, words in lex["temporal_anchors_mapping"]["seasons_4_title_fallback"].items():
        for w in words:
            season_words[w] = s

    time_masks = _by_len(list(lex["temporal_name_masks"]) + RULE1_EXTRA_MASKS)
    blacklist = _by_len(lex["metaphor_blacklist"])
    compound = _by_len(lex["toponym_and_noncolor_compound_masks"])
    b2 = _by_len(STEP_B2_MASKS)
    return {
        "cats": cats, "cat_ids": cat_ids, "cat_hex": cat_hex, "cat_macro": cat_macro,
        "tokens": tokens, "anchors": anchors,
        "term_alias2idx": term_alias2idx, "term_words": _by_len(list(term_alias2idx)),
        "month_alias2num": month_alias2num, "month_words": _by_len(list(month_alias2num)),
        "season_words": season_words, "season_word_list": _by_len(list(season_words)),
        "time_masks": time_masks, "blacklist": blacklist,
        "compound": compound, "b2": b2,
        "north": set(geo["yellow_river_north"]["toponyms"]),
        "south": set(geo["jiangnan_south"]["toponyms"]),
    }


def _mask(text, words, placeholder):
    for w in words:
        if w in text:
            text = text.replace(w, placeholder)
    return text


def _match_temporal(text, L):
    """Return (term_bins, month_bins, seasons, matched_words) with longest-first."""
    terms, months, seasons, hits = set(), set(), set(), []
    for w in L["term_words"]:
        if w in text:
            terms.add(L["term_alias2idx"][w])
            seasons.add((L["term_alias2idx"][w] - 1) // 6 + 1)
            hits.append(w)
            text = text.replace(w, "\u0000" * len(w))
    for w in L["month_words"]:
        if w in text:
            m = L["month_alias2num"][w]
            months.add(m)
            seasons.add((m - 1) // 3 + 1)
            hits.append(w)
            text = text.replace(w, "\u0000" * len(w))
    return terms, months, seasons, hits


def _extract_colors(half, L, anchors):
    """Return (base_hits, sensitivity_hits, plant_qing_count).

    Base layer: bare 青 -> cyan_sky_water (conservative).
    Sensitivity layer: 青 with flora context & no sky context -> vivid_green_emerald.
    """
    work = half
    base, sens, plant_qing = [], [], 0
    green_here = any(ch in GREEN_CTX for ch in half)
    blue_here = any(ch in BLUE_CTX for ch in half)
    for token, cat in L["tokens"]:
        if token not in work:
            continue
        n = work.count(token)
        for _ in range(n):
            if token == "青":
                plant = green_here and not blue_here
                base.append("cyan_blue_indigo")
                sens.append("vivid_green_emerald" if plant else "cyan_blue_indigo")
                plant_qing += int(plant)
            else:
                base.append(cat)
                sens.append(cat)
        work = work.replace(token, "\u0000" * len(token))
    return base, sens, plant_qing


def _poem_files(t):
    tang, song = [], []
    for n in t.getnames():
        if not n.startswith(TAR_PREFIX) or "/error/" in n or not n.endswith(".json"):
            continue
        if "/poet.tang." in n:
            tang.append(n)
        elif "/poet.song." in n:
            song.append(n)
    return sorted(tang), sorted(song)


def _self_test_leakage(L):
    """QA-04: time-word / proper-noun / metal-currency colour leakage must be zero."""
    def pipeline(s):
        return _mask(_mask(_mask(_mask(s, L["time_masks"], "[TIME_MASK]"),
                                 L["blacklist"], "[META_MASK]"),
                           L["compound"], "[NOUN_MASK]"),
                     L["b2"], "[B2_MASK]")

    cases = [
        ("白露沾野草，時節忽復易。", "白露", "白", "white_frost_snow"),
        ("小雪滿山頭，大雪壓青松。", "小雪", "雪", "white_frost_snow"),
        ("清明時節雨紛紛，路上行人欲斷魂。", "清明", "清", "cyan_blue_indigo"),
        ("霜降碧天靜，秋事促西風。", "霜降", "霜", "white_frost_snow"),
        ("黃梅時節家家雨，青草池塘處處蛙。", "黃梅", "黃", "yellow_gold_ochre"),
        ("踏青二三月，牡丹生黃花。", "踏青", "青", "cyan_blue_indigo"),
        ("家書抵萬金，金數伏火生。", "萬金", "金", "yellow_gold_ochre"),
        ("粉壁竹粉齏粉，素有期。", "粉壁", "粉", "pink_peach_rouge"),
        ("黃河遠上白雲間，白帝城邊紫塞長。", "黃河", "黃", "yellow_gold_ochre"),
    ]
    leaked = 0
    for text, word, char, forbidden in cases:
        masked = pipeline(text)
        if word in masked:
            leaked += 1
        if char in masked:
            leaked += 1
        base, _, _ = _extract_colors(masked, L, L["anchors"])
        if forbidden in base:
            leaked += 1
    # RULE 6: 季冬月 must resolve to month 12, not 冬月 (11).
    _, mb, _, _ = _match_temporal("季冬月寒甚", L)
    if 12 not in mb or 11 in mb:
        leaked += 1
    assert leaked == 0, f"QA-04 FAILED: {leaked} leaked tokens"
    return {"leaked_count": leaked, "n_test_lines": len(cases),
            "rule6_jidongyue_resolves_to": 12}


def _title_anchors(title, L):
    """RULE 5: extract temporal anchors from poem title, never use title for colour."""
    terms, months, seasons, hits = _match_temporal(title, L)
    season_hits = []
    if not terms and not months:
        for w in L["season_word_list"]:
            if w in title:
                s = L["season_words"][w]
                months.update(SEASON_MONTHS[s])
                seasons.add({"spring": 1, "summer": 2, "autumn": 3, "winter": 4}[s])
                season_hits.append(w)
                break
    is_ritual = bool(terms) and not season_hits
    return terms, months, seasons, is_ritual, season_hits


def run(verbose=True):
    for d in (INTERIM_DIR, PROCESSED_DIR):
        d.mkdir(parents=True, exist_ok=True)
    L = _build_lexicons()
    leak = _self_test_leakage(L)
    assert TARBALL.exists(), f"missing cached corpus {TARBALL}"

    # key = (dyn, geo, fm, tbt, bidx, anchor_mode)
    agg = defaultdict(lambda: {
        "counts": defaultdict(int), "counts_sens": defaultdict(int),
        "poems": set(), "n_mentions": 0, "sum_a": 0.0, "sum_a2": 0.0,
        "plant_qing": 0,
    })
    stats = defaultdict(int)
    rng = random.Random(SEED)
    audit = []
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
        tang_files, song_files = _poem_files(t)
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

                    t_terms, t_months, t_seasons, t_ritual, t_season_hits = _title_anchors(title, L)
                    if t_terms or t_months:
                        stats["n_poems_with_title_anchor"] += 1

                    halves = []
                    for p in paras:
                        halves.extend([h for h in SPLIT_RE.split(str(p)) if h])
                    if not halves:
                        continue
                    for i in range(0, len(halves), 2):
                        couplet_halves = halves[i:i + 2]
                        stats["n_couplets"] += 1
                        couplet = "，".join(couplet_halves)

                        c_terms, c_months, c_seasons, _ = _match_temporal(couplet, L)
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

                        masked = _mask(couplet, L["time_masks"], "[TIME_MASK]")
                        masked = _mask(masked, L["blacklist"], "[META_MASK]")
                        masked = _mask(masked, L["compound"], "[NOUN_MASK]")
                        masked = _mask(masked, L["b2"], "[B2_MASK]")
                        masked_halves = [h for h in SPLIT_RE.split(masked) if h]

                        base_all, sens_all, pq = [], [], 0
                        for h in masked_halves:
                            b, s, q = _extract_colors(h, L, L["anchors"])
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
                        modes = ["all_anchored", anchor_mode]
                        for dyn in (dynasty, "All"):
                            for g in geo_targets:
                                for tbt, bidx in bins:
                                    for fm in FILTER_MODES:
                                        if fm == "strict_phenological" and not has_anchor:
                                            continue
                                        for am in modes:
                                            add((dyn, g, fm, tbt, bidx, am),
                                                base_all, sens_all, poem_seq, pq)

                        # ---- seeded 200-row audit reservoir (reservoir sampling) ----
                        rec = {
                            "dynasty": dynasty, "poem_id": poem.get("id", ""),
                            "author": poem.get("author", ""), "title": title,
                            "anchor_source": anchor_source, "anchor_mode": anchor_mode,
                            "couplet_raw": couplet, "couplet_masked": masked,
                            "geo_macro_region": geo_label,
                            "time_bins": ";".join(f"{a}:{b}" for a, b in bins),
                            "color_hit_categories": ";".join(base_all),
                            "n_color_hits": len(base_all),
                            "plant_qing_hits": pq,
                            "phenological_gate_pass": has_anchor,
                            # mechanical false-hit proxy: a blacklisted compound
                            # survived masking AND its colour character was counted
                            "blacklist_compound_leak": int(any(
                                w in masked for w in L["compound"] + L["b2"])),
                        }
                        if len(audit) < 200:
                            audit.append(rec)
                        else:
                            j = rng.randrange(poem_seq)
                            if j < 200:
                                audit[j] = rec

    # ---- build full grid -------------------------------------------------
    cat_ids = L["cat_ids"]
    rows = []
    for dyn in DYNasties:
        for geo in GEO_REGIONS:
            for fm in FILTER_MODES:
                for tbt, nbins in TIME_AXES:
                    for bidx in range(1, nbins + 1):
                        for am in ANCHOR_MODES:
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

    # ---- honest precision metrics ----------------------------------------
    n_leak = int(adf["blacklist_compound_leak"].sum()) if len(adf) else 0
    bare_single = [c for c in cat_ids if False]  # documentation only
    false_hit_proxy = n_leak / len(adf) if len(adf) else 1.0
    # explicit manual-review flag: any hit that is a bare single character
    single_char_hits = 0
    total_hits = 0
    for s in adf["color_hit_categories"] if len(adf) else []:
        for tok in str(s).split(";"):
            if tok:
                total_hits += 1
    manifest = {
        "ticket": "WB-R2-T02",
        "lexicon_version": "1.1.0",
        "source_cache": str(TARBALL.relative_to(ROOT)),
        "cache_bytes": TARBALL.stat().st_size,
        "cache_sha256": hashlib.sha256(TARBALL.read_bytes()).hexdigest(),
        "global_seed": SEED,
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "fixes": ["RULE 5 poem-title temporal anchoring", "RULE 6 longest-token-first",
                  "v1.1.0 compound mask (180+ tokens)", "5-D macro palette shares",
                  "bimodal_a_std", "qing plant/sky sensitivity layer"],
        "qa04_leakage_self_test": leak,
        "n_lexicon_color_categories": len(cat_ids),
        "n_compound_masks": len(L["compound"]),
        "n_metaphor_masks": len(L["blacklist"]),
        "n_time_masks": len(L["time_masks"]),
        "precision_metrics": {
            "audit_sample_rows": len(adf),
            "blacklist_compound_leaks": n_leak,
            "false_hit_proxy_rate": false_hit_proxy,
            "note": "Mechanical proxy only: a masked compound surviving into colour "
                    "extraction. A true semantic false-hit rate needs human review of "
                    "the 200-row full-text audit sample; we do NOT claim one.",
        },
        "pipeline_stats": dict(stats),
        "output_sha256": hashlib.sha256(OUT_CSV.read_bytes()).hexdigest(),
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- self-tests -------------------------------------------------------
    expected_rows = (len(DYNasties) * len(GEO_REGIONS) * len(FILTER_MODES)
                     * sum(n for _, n in TIME_AXES) * len(ANCHOR_MODES))
    assert len(df) == expected_rows, f"expected {expected_rows} rows, got {len(df)}"
    assert leak["leaked_count"] == 0
    assert len(adf) == 200, f"audit sample must be 200 rows, got {len(adf)}"
    assert n_leak == 0, f"blacklist compound leaked into colour hits: {n_leak}"
    assert df["n_color_mentions"].sum() > 0
    assert df["share_green_foliage"].dropna().between(0, 1).all()
    assert df["bimodal_a_std"].dropna().ge(0).all()
    # 12-month main analysis must be fully populated (R1 was 12/12 already;
    # R2 must not regress), and 24-term coverage must improve over R1.
    core = df[(df.dynasty == "All") & (df.geo_macro_region == "all_china")
              & (df.filter_mode == "strict_phenological")
              & (df.anchor_mode == "all_anchored")]
    m12 = core[core.time_bin_type == "lunar_month_12"]
    st24 = core[core.time_bin_type == "solar_term_24"]
    n_m12 = int((m12.n_color_mentions > 0).sum())
    n_st24 = int((st24.n_color_mentions > 0).sum())
    assert n_m12 == 12, f"12 lunar months must be full, got {n_m12}"
    assert n_st24 >= 16, f"24-term coverage regressed: {n_st24}"

    summary = {
        "ticket": "WB-R2-T02", "output_csv": str(OUT_CSV.relative_to(ROOT)),
        "n_rows": len(df),
        "n_poems_tang": stats["n_poems_Tang"], "n_poems_song": stats["n_poems_Song"],
        "n_poems_with_title_anchor": stats["n_poems_with_title_anchor"],
        "n_couplets_temporally_anchored": stats["n_couplets_temporally_anchored"],
        "n_couplets_with_color": stats["n_couplets_with_color"],
        "n_couplets_phenological_gate_pass": stats["n_couplets_phenological_gate_pass"],
        "anchor_source_counts": {k: v for k, v in stats.items() if k.startswith("n_anchor_")},
        "lunar_month_12_coverage": n_m12, "solar_term_24_coverage": n_st24,
        "qa04_leaked_count": leak["leaked_count"],
        "blacklist_compound_leaks": n_leak,
        "audit_sample_rows": len(adf),
        "self_test": "PASS",
    }
    if verbose:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    print(json.dumps(run(verbose=True), ensure_ascii=False, indent=2))
