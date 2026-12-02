#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WB-T05 (part 2) | Chinese 384 traditional colours (24 solar terms x 16).

Real source: GitHub public repo ``daodaolee/china-color``, file
``src/global/color.json``, fetched through the GitHub Contents API and cached
as ``data/raw/cn_384_traditional_colors.json`` (base64-encoded JSON envelope).

The upstream category labels use TRADITIONAL characters for five solar terms
(驚蟄/穀雨/小滿/芒種/處暑); an explicit, audited trad->simplified map aligns
them with the WB-T01 solar-term index (1=立春 .. 24=大寒).

NOTE: this table is a MODERN documentary reference baseline only.  The primary
statistical evidence remains the Tang/Song first-hand corpus (WB-T04) and the
Heian Kasane no Irome first-hand source (WB-T05 part 1).
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "00_utils"))

from s01_color_space_transforms import srgb_hex_array_to_oklab  # noqa: E402
from s02_solar_longitude_24st import solar_term_name_zh  # noqa: E402

RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
SRC = RAW_DIR / "cn_384_traditional_colors.json"
OUT_CSV = PROCESSED_DIR / "cul_cn_384_traditional_24st_bench_v1.csv"
MANIFEST = RAW_DIR / "cn_384_traditional_colors_manifest.json"

SEED = 20261202
API_URL = "https://api.github.com/repos/daodaolee/china-color/contents/src/global/color.json"
TRAD2SIMP_TERM = {
    "驚蟄": "惊蛰", "穀雨": "谷雨", "小滿": "小满",
    "芒種": "芒种", "處暑": "处暑",
}
# This table is NOT defined in configs/data_schemas.json (which only fixes the
# four primary tables); its columns are documented here and in the QA report.
BENCH_COLUMNS = [
    "solar_term_index", "solar_term_name_zh", "solar_term_name_source",
    "color_index_in_term", "color_name_zh", "hex", "r", "g", "b",
    "oklab_L", "oklab_a", "oklab_b", "oklch_C", "oklch_h_deg",
    "cielab_L", "cielab_a", "cielab_b",
    "sentence", "author", "sentence_from",
]


def run(verbose: bool = True) -> dict:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    envelope = json.loads(SRC.read_text(encoding="utf-8"))
    assert envelope.get("encoding") == "base64", "unexpected API envelope encoding"
    payload = json.loads(base64.b64decode(envelope["content"]).decode("utf-8"))
    assert isinstance(payload, list) and len(payload) == 24, "expected 24 solar-term groups"

    name2idx = {solar_term_name_zh(i): i for i in range(1, 25)}
    rows = []
    unmapped = []
    for group in payload:
        assert isinstance(group, list) and len(group) == 16, "expected 16 colours per term"
        for j, item in enumerate(group, start=1):
            cat_src = str(item["category"])
            cat = TRAD2SIMP_TERM.get(cat_src, cat_src)
            st = name2idx.get(cat)
            if st is None:
                unmapped.append(cat_src)
                continue
            rows.append({
                "solar_term_index": st,
                "solar_term_name_zh": cat,
                "solar_term_name_source": cat_src,
                "color_index_in_term": j,
                "color_name_zh": item.get("name", ""),
                "hex": str(item.get("hex", "")).upper(),
                "r": item.get("r"), "g": item.get("g"), "b": item.get("b"),
                "sentence": item.get("sentence", ""),
                "author": item.get("author", ""),
                "sentence_from": item.get("sentenceFrom", ""),
            })

    df = pd.DataFrame(rows)
    packed = srgb_hex_array_to_oklab(df["hex"].tolist())
    for key, col in (("oklab_L", "oklab_L"), ("oklab_a", "oklab_a"), ("oklab_b", "oklab_b"),
                     ("oklch_C", "oklch_C"), ("oklch_h_deg", "oklch_h_deg"),
                     ("cielab_L", "cielab_L"), ("cielab_a", "cielab_a"), ("cielab_b", "cielab_b")):
        df[col] = np.asarray(packed[key], dtype=float)
    df = df[BENCH_COLUMNS].sort_values(["solar_term_index", "color_index_in_term"]).reset_index(drop=True)
    df.to_csv(OUT_CSV, index=False, float_format="%.8f")

    manifest = {
        "source_url": API_URL,
        "upstream_repo": "daodaolee/china-color",
        "upstream_path": envelope.get("path"),
        "upstream_sha": envelope.get("sha"),
        "upstream_size_bytes": envelope.get("size"),
        "cache_file": str(SRC.relative_to(ROOT)),
        "fetched_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "global_seed": SEED,
        "n_groups": len(payload),
        "n_colors_per_group": len(payload[0]),
        "n_output_rows": int(len(df)),
        "n_traditional_term_names_mapped": len(TRAD2SIMP_TERM),
        "traditional_term_map": TRAD2SIMP_TERM,
        "n_unmapped_categories": len(unmapped),
        "unmapped_categories": sorted(set(unmapped)),
        "column_note": "cul_cn_384_traditional_24st_bench_v1.csv is not in data_schemas.json; columns documented here.",
        "output_sha256": hashlib.sha256(OUT_CSV.read_bytes()).hexdigest(),
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- self-test assertions -------------------------------------------
    assert len(df) == 384, f"expected 384 colours, got {len(df)}"
    assert df["solar_term_index"].between(1, 24).all()
    assert df.groupby("solar_term_index").size().eq(16).all(), "not 16 colours per term"
    assert df["hex"].str.match(r"^#[0-9A-F]{6}$").all(), "invalid HEX"
    assert df["oklab_L"].between(0.0, 1.0).all(), "OKLab L out of range"
    assert df["oklch_h_deg"].between(0.0, 360.0).all()
    assert len(unmapped) == 0, f"unmapped term names: {set(unmapped)}"

    summary = {
        "ticket": "WB-T05-part2",
        "output_csv": str(OUT_CSV.relative_to(ROOT)),
        "n_rows": int(len(df)),
        "n_terms": int(df["solar_term_index"].nunique()),
        "n_traditional_names_mapped": len(TRAD2SIMP_TERM),
        "oklab_L_range": [round(float(df["oklab_L"].min()), 6), round(float(df["oklab_L"].max()), 6)],
        "oklch_C_range": [round(float(df["oklch_C"].min()), 6), round(float(df["oklch_C"].max()), 6)],
        "self_test": "PASS",
    }
    if verbose:
        print(f"[WB-T05/2] wrote {OUT_CSV.name}: {len(df)} rows | "
              f"24 terms x 16 | trad-map {len(TRAD2SIMP_TERM)}")
        print("[WB-T05/2] self-test assertions: PASS")
    return summary


if __name__ == "__main__":
    print(json.dumps(run(verbose=True), ensure_ascii=False, indent=2))
