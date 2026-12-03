#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WB-R2-T01 (annex) | PhenoCam v2: ground-level phenological derivative columns.

Round 2 task book, WB-R2-T01 line 31:
  "Based on the already downloaded ground data, produce
   data/processed/env_phenocam_24st_calibration_v2.csv with
   d_gcc_dt, greenup_velocity_gcc, senescence_velocity_gcc,
   d_oklab_a_dt, d_oklab_b_dt."

This script reuses the v1 24-solar-term calibration table, which itself was
aggregated from the 50 official PhenoCam ``*_1day.csv`` files cached in
``data/raw/phenocam_1day/``.  A derivative of the aggregated series is exactly
the derivative the task asks for; NO network access and NO synthetic values are
introduced.  The v1 table is never overwritten.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
V1_CSV = PROCESSED_DIR / "env_phenocam_24st_calibration_v1.csv"
OUT_CSV = PROCESSED_DIR / "env_phenocam_24st_calibration_v2.csv"
MANIFEST = RAW_DIR / "phenocam_round2_manifest.json"


def _cyclic_derivatives(g: pd.DataFrame) -> pd.DataFrame:
    """Circular (wrap-around) forward/central differences on a 24-term ring."""
    g = g.sort_values("solar_term_index").copy().reset_index(drop=True)
    assert len(g) == 24, f"expected 24 solar terms, got {len(g)}"
    assert g["solar_term_index"].tolist() == list(range(1, 25)), "ST01..ST24 incomplete"

    def _series(col):
        return g[col].to_numpy(dtype=float)

    gcc = _series("mean_gcc")
    a = _series("mean_oklab_a")
    b = _series("mean_oklab_b")
    prev = np.roll(gcc, 1)
    nxt = np.roll(gcc, -1)

    g["d_gcc_dt"] = (nxt - prev) / 2.0
    g["delta_gcc_fwd"] = gcc - prev
    g["greenup_velocity_gcc"] = np.maximum(0.0, gcc - prev)
    g["senescence_velocity_gcc"] = np.maximum(0.0, prev - gcc)
    g["d_oklab_a_dt"] = (np.roll(a, -1) - np.roll(a, 1)) / 2.0
    g["d_oklab_b_dt"] = (np.roll(b, -1) - np.roll(b, 1)) / 2.0
    # Same sign convention as MODIS: G = -mean_oklab_a (green = negative a).
    g["greenness_index_gcc"] = -a
    g["d_greenness_dt"] = -g["d_oklab_a_dt"]
    return g


def run(verbose=True):
    for d in (RAW_DIR, PROCESSED_DIR):
        d.mkdir(parents=True, exist_ok=True)
    v1 = pd.read_csv(V1_CSV)
    required = ["region_group", "n_sites", "solar_term_index", "mean_gcc",
                "mean_rcc", "mean_oklab_L", "mean_oklab_a", "mean_oklab_b"]
    missing = [c for c in required if c not in v1.columns]
    assert not missing, f"v1 table missing columns: {missing}"
    assert len(v1) == 72, f"unexpected v1 row count {len(v1)}"

    parts = [_cyclic_derivatives(g) for _, g in v1.groupby("region_group", sort=True)]
    df = pd.concat(parts, ignore_index=True)

    # v1 core columns first, then R2 derivative additions
    core = list(v1.columns)
    extra = ["greenness_index_gcc", "d_gcc_dt", "delta_gcc_fwd",
             "greenup_velocity_gcc", "senescence_velocity_gcc",
             "d_oklab_a_dt", "d_oklab_b_dt", "d_greenness_dt"]
    df = df[core + extra]
    df.to_csv(OUT_CSV, index=False, float_format="%.8f")

    manifest = {
        "ticket": "WB-R2-T01-annex",
        "source": "env_phenocam_24st_calibration_v1.csv (aggregated from 50 cached "
                  "official PhenoCam v3.0 *_1day.csv ROI summaries)",
        "network_access": False,
        "method": "circular wrap-around forward and central differences on the "
                  "24-solar-term ring, per region_group",
        "n_rows": len(df),
        "region_groups": sorted(df["region_group"].unique().tolist()),
        "n_solar_terms_per_group": 24,
        "derivative_columns": extra,
        "output_sha256": hashlib.sha256(OUT_CSV.read_bytes()).hexdigest(),
        "honesty_note": "PhenoCam has almost no East-Asian forest stations; "
                        "east_asia_temperate is 14 AG/GR ROIs at 8 sites and is "
                        "retained only as an exploratory control, never as a forest sample.",
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- self-tests -------------------------------------------------------
    assert len(df) == 72
    assert df["greenup_velocity_gcc"].ge(0).all()
    assert df["senescence_velocity_gcc"].ge(0).all()
    assert np.isfinite(df[extra].to_numpy(dtype=float)).all()
    assert not OUT_CSV.name.endswith("_v1.csv")
    assert V1_CSV.exists(), "v1 baseline must remain intact"

    summary = {
        "ticket": "WB-R2-T01-annex",
        "output_csv": str(OUT_CSV.relative_to(ROOT)),
        "n_rows": len(df),
        "region_groups": manifest["region_groups"],
        "self_test": "PASS",
    }
    if verbose:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    print(json.dumps(run(verbose=True), ensure_ascii=False, indent=2))
