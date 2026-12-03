#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WB-T05 (part 1) | Heian-period Kasane no Irome (襲の色目) standardisation.

Real source: ``http://linkdata.org/download/rdf1s7188i/link/kasaneirome.txt``
cached as ``data/raw/kasaneirome_linkdata.txt`` (8 '#' metadata lines + 95
tab-separated records: id, 名称, 読み方, 表, 裏, 摘要, 出典, 季節).

Dye -> sRGB HEX comes from ``configs/jp_traditional_dye_hex_map.json``.
Colour names NOT present in that dictionary are never invented out of thin air:
  * ``A×B`` woven silks are mixed 50:50 in LINEAR light (config
    ``composite_weave_rules``), then re-encoded to sRGB;
  * ``薄X`` / ``X黒味`` are derived by explicit, recorded lightening/darkening
    rules from an existing dye;
  * anything still unresolved is left as NaN and counted in the manifest.

All OKLab conversions go through the WB-T01 dual-channel utility.  The silk
overlay blend (0.65 omote + 0.35 ura) is performed in LINEAR light, not in
gamma-encoded sRGB, as required by the ticket.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "00_utils"))

from s01_color_space_transforms import (  # noqa: E402
    srgb_hex_to_oklab_cielab,
    linear_reflectance_to_oklab_cielab,
    srgb_inverse_eotf,
    srgb_forward_eotf,
)

RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
SRC = RAW_DIR / "kasaneirome_linkdata.txt"
DYE_CFG = ROOT / "configs" / "jp_traditional_dye_hex_map.json"
OUT_CSV = PROCESSED_DIR / "cul_kasane_irome_seasonal_palettes_v1.csv"
MANIFEST = RAW_DIR / "kasaneirome_manifest.json"
SCHEMA = ROOT / "configs" / "data_schemas.json"

SEED = 20261202
BLEND_OMOTE = 0.65
BLEND_URA = 0.35
JP_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6,
          "七": 7, "八": 8, "九": 9, "十": 10, "十一": 11, "十二": 12}
SEASON_MAP = {"春": "spring", "夏": "summer", "秋": "autumn", "冬": "winter",
              "雑|四季": "all_year", "雑": "all_year", "四季": "all_year"}
SEASON_CENTER_TERM = {"spring": 4, "summer": 10, "autumn": 16, "winter": 22}


def _hex_to_linear(hex_str: str) -> np.ndarray:
    h = str(hex_str).strip().lstrip("#")
    if len(h) != 6:
        raise ValueError(f"bad hex: {hex_str}")
    enc = np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float64)
    return np.asarray(srgb_inverse_eotf(enc), dtype=np.float64)


def _linear_to_hex(linear: np.ndarray) -> str:
    enc = np.clip(np.asarray(srgb_forward_eotf(linear), dtype=np.float64), 0.0, 1.0)
    return "#" + "".join(f"{int(round(c * 255)):02X}" for c in enc)


def _resolve_dye(name: str, dye: dict, notes: dict) -> str | None:
    """Return sRGB HEX for a dye name, using only recorded derivations."""
    name = (name or "").strip()
    if not name:
        return None
    if name in dye:
        return dye[name]

    # 1) Woven warp×weft silk: 50:50 linear-light mixture of two real dyes.
    if "×" in name:
        parts = name.split("×")
        if len(parts) == 2:
            a, b = _resolve_dye(parts[0], dye, notes), _resolve_dye(parts[1], dye, notes)
            if a and b:
                mixed = 0.5 * _hex_to_linear(a) + 0.5 * _hex_to_linear(b)
                notes[name] = f"woven 50:50 linear mix of {parts[0]}({a}) + {parts[1]}({b})"
                return _linear_to_hex(mixed)

    # 2) 薄X = diluted form; brighten the base dye with white in linear light.
    if name.startswith("薄") and name[1:] in dye:
        base = _hex_to_linear(dye[name[1:]])
        mixed = 0.45 * base + 0.55 * _hex_to_linear("#F7F6F2")
        notes[name] = f"薄-form: 45% {name[1:]} + 55% white (linear light)"
        return _linear_to_hex(mixed)

    # 3) X黒味 = darkened/black-tinted variant of an existing dye.
    if name.endswith("黒味"):
        stem = name[:-2]
        if stem in dye:
            mixed = 0.75 * _hex_to_linear(dye[stem]) + 0.25 * _hex_to_linear("#2B2B2B")
            notes[name] = f"黒味-form: 75% {stem} + 25% ink black (linear light)"
            return _linear_to_hex(mixed)

    # 4) 濃X / 淡X / 浅X variants of a known dye.
    for pref, keep, tint in (("濃", 0.80, "#2B2B2B"), ("淡", 0.55, "#F7F6F2"),
                             ("浅", 0.65, "#F7F6F2")):
        if name.startswith(pref) and name[1:] in dye:
            base = _hex_to_linear(dye[name[1:]])
            mixed = keep * base + (1 - keep) * _hex_to_linear(tint)
            notes[name] = f"{pref}-form: {keep:.2f} {name[1:]} + {1-keep:.2f} {tint} (linear light)"
            return _linear_to_hex(mixed)
    return None


def _lunar_months(text: str):
    """Extract (start, end) lunar months from the 摘要 field, or (None, None)."""
    if not text:
        return None, None
    s = str(text)
    if "正月" in s:
        s = s.replace("正月", "一月")
    months = []
    for m in re.finditer(r"([一二三四五六七八九十]+)月", s):
        token = m.group(1)
        if token in JP_NUM:
            months.append(JP_NUM[token])
        elif token.startswith("十") and len(token) == 2 and token[1] in JP_NUM:
            months.append(10 + JP_NUM[token[1]])
    if not months:
        return None, None
    start = months[0]
    end = months[-1] if ("から" in s or "より" in s or "〜" in s or "～" in s or "-" in s) else start
    return start, end


def _solar_term_center(start, end, season_tag: str):
    if start is None:
        return SEASON_CENTER_TERM.get(season_tag)
    a, b = int(start), int(end or start)
    # Cross-year range (e.g. 十一月より二月まで) -> circular midpoint.
    if b < a:
        mid = ((a - 1) + (b + 12 - 1)) / 2.0 % 12 + 1
    else:
        mid = (a + b) / 2.0
    st = int(round(2 * mid))
    while st > 24:
        st -= 24
    return max(1, st)


def _oklab_from_hex(hex_str: str):
    if not hex_str:
        return dict.fromkeys(["oklab_L", "oklab_a", "oklab_b", "oklch_C", "oklch_h_deg"], np.nan)
    return srgb_hex_to_oklab_cielab(hex_str)


def run(verbose: bool = True) -> dict:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    dye_cfg = json.loads(DYE_CFG.read_text(encoding="utf-8"))
    dye = dye_cfg["dye_colors"]

    raw_lines = SRC.read_text(encoding="utf-8").splitlines()
    data_lines = [l for l in raw_lines if l.strip() and not l.startswith("#")]
    notes: dict = {}
    rows = []
    unresolved = []
    for line in data_lines:
        f = line.split("\t")
        if len(f) < 8:
            continue
        kid, name, reading, omote, ura, summary, source, season_raw = f[:8]
        omote_hex = _resolve_dye(omote, dye, notes)
        ura_hex = _resolve_dye(ura, dye, notes)
        for label, val in (("表", omote), ("裏", ura)):
            if (omote_hex if label == "表" else ura_hex) is None:
                unresolved.append({"kasane_id": int(kid), "layer": label, "color_name": val})

        o = _oklab_from_hex(omote_hex)
        u = _oklab_from_hex(ura_hex)
        de = float(np.linalg.norm([
            o["oklab_L"] - u["oklab_L"],
            o["oklab_a"] - u["oklab_a"],
            o["oklab_b"] - u["oklab_b"],
        ])) if omote_hex and ura_hex else np.nan

        blended = dict.fromkeys(["oklab_L", "oklab_a", "oklab_b", "oklch_C", "oklch_h_deg"], np.nan)
        if omote_hex and ura_hex:
            lin = BLEND_OMOTE * _hex_to_linear(omote_hex) + BLEND_URA * _hex_to_linear(ura_hex)
            b = linear_reflectance_to_oklab_cielab(float(lin[0]), float(lin[1]), float(lin[2]))
            blended = {k: b[k] for k in blended}

        season_tag = SEASON_MAP.get(season_raw.strip(), "all_year")
        m_start, m_end = _lunar_months(summary)
        rows.append({
            "kasane_id": int(kid),
            "name_ja": name,
            "reading_kana": reading,
            "season_tag": season_tag,
            "lunar_month_start": m_start,
            "lunar_month_end": m_end,
            "mapped_solar_term_center": _solar_term_center(m_start, m_end, season_tag),
            "omote_color_name": omote,
            "ura_color_name": ura,
            "omote_hex": omote_hex or "",
            "ura_hex": ura_hex or "",
            "omote_oklab_L": o["oklab_L"], "omote_oklab_a": o["oklab_a"], "omote_oklab_b": o["oklab_b"],
            "ura_oklab_L": u["oklab_L"], "ura_oklab_a": u["oklab_a"], "ura_oklab_b": u["oklab_b"],
            "pair_contrast_oklab_de": de,
            "blended_oklab_a": blended["oklab_a"],
            "blended_oklab_b": blended["oklab_b"],
            "blended_oklch_C": blended["oklch_C"],
            "blended_oklch_h_deg": blended["oklch_h_deg"],
            "_source": source, "_summary": summary, "_season_raw": season_raw,
        })

    df = pd.DataFrame(rows)
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    expected = list(schema["tables"][OUT_CSV.name]["columns"].keys())
    for c in expected:
        if c not in df.columns:
            df[c] = np.nan
    out = df[expected].sort_values("kasane_id").reset_index(drop=True)
    out.to_csv(OUT_CSV, index=False, float_format="%.8f")

    # Interim audit trail (source text, derivation provenance) is not part of
    # the strict schema but is kept for the Cursor review side.
    interim = ROOT / "data" / "interim"
    interim.mkdir(parents=True, exist_ok=True)
    df[["kasane_id", "name_ja", "reading_kana", "season_tag", "_season_raw",
        "omote_color_name", "omote_hex", "ura_color_name", "ura_hex", "_summary", "_source"]].to_csv(
        interim / "kasane_irome_mapping_audit.csv", index=False, encoding="utf-8")

    manifest = {
        "source_url": "http://linkdata.org/download/rdf1s7188i/link/kasaneirome.txt",
        "dye_map_config": "configs/jp_traditional_dye_hex_map.json",
        "fetched_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "global_seed": SEED,
        "n_source_records": len(data_lines),
        "n_source_lines_total": len(raw_lines),
        "n_output_rows": int(len(out)),
        "n_dye_names_in_config": len(dye),
        "n_unresolved_color_tokens": len(unresolved),
        "unresolved_color_tokens": unresolved,
        "derived_color_rules": notes,
        "silk_blend_weights": {"omote": BLEND_OMOTE, "ura": BLEND_URA,
                               "space": "linear light (inverse EOTF applied first)"},
        "season_distribution": df["season_tag"].value_counts().to_dict(),
        "month_parsed_count": int(df["lunar_month_start"].notna().sum()),
        "output_sha256": __import__("hashlib").sha256(OUT_CSV.read_bytes()).hexdigest(),
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- self-test assertions -------------------------------------------
    assert len(out) == 95, f"expected 95 kasane records, got {len(out)}"
    assert list(out.columns) == expected, "column order violates data_schemas.json"
    assert out["kasane_id"].is_unique and out["kasane_id"].between(1, 95).all()
    assert out["omote_hex"].str.startswith("#").all(), "some omote HEX unresolved"
    assert out["ura_hex"].str.startswith("#").all(), "some ura HEX unresolved"
    assert out["pair_contrast_oklab_de"].dropna().ge(0).all()
    assert out["blended_oklch_h_deg"].dropna().between(0, 360).all()
    assert len(unresolved) == 0, f"unresolved dye names remain: {unresolved[:5]}"

    summary = {
        "ticket": "WB-T05-part1",
        "output_csv": str(OUT_CSV.relative_to(ROOT)),
        "n_rows": int(len(out)),
        "n_unresolved_dye_tokens": len(unresolved),
        "n_derived_dye_rules": len(notes),
        "season_distribution": manifest["season_distribution"],
        "n_month_parsed": manifest["month_parsed_count"],
        "pair_contrast_de_range": [round(float(out["pair_contrast_oklab_de"].min()), 6),
                                   round(float(out["pair_contrast_oklab_de"].max()), 6)],
        "self_test": "PASS",
    }
    if verbose:
        print(f"[WB-T05/1] wrote {OUT_CSV.name}: {len(out)} rows | "
              f"derived rules {len(notes)} | unresolved {len(unresolved)}")
        print("[WB-T05/1] self-test assertions: PASS")
    return summary


if __name__ == "__main__":
    print(json.dumps(run(verbose=True), ensure_ascii=False, indent=2))
