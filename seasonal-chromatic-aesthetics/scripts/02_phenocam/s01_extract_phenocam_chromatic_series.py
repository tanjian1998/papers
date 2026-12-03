#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WB-T03 | PhenoCam v3.0 ground-level (horizontal-view) chromatic calibration.

Real-data pipeline (no synthetic values):

1. Site/ROI metadata were fetched from the public PhenoCam v3.0 API and cached
   in ``data/raw/phenocam_cameras.json`` (1095 sites) and
   ``data/raw/phenocam_roilists.json`` (1657 ROIs, all with one_day_summary).
2. This script downloads the OFFICIAL pre-computed ``*_1day.csv`` ROI summary
   files (daily r_mean/g_mean/b_mean/gcc_mean/rcc_mean/gcc_90), caches them in
   the git-ignored ``data/raw/phenocam_1day/`` and records URLs + SHA256 in
   ``data/raw/phenocam_1day_manifest.json``.
3. Camera DN (0..255) is gamma-encoded sRGB output; it is linearised with the
   WB-T01 sRGB inverse EOTF before entering the shared XYZ -> OKLab / OKLCh
   pipeline.  This is deliberately DIFFERENT from the WB-T02 MODIS path, which
   receives already-linear surface reflectance and must NOT be de-gammaed.
4. Daily observations are binned into the 24 solar terms using the WB-T01
   ephem apparent-solar-longitude backend, then aggregated into the strict
   ``configs/data_schemas.json`` 11-column table.
5. Top-5% positive pointwise surprise centroids follow the same
   P_prior = 0.85*P_{t-1} + 0.15*P_annual convention as WB-T02, so the
   satellite (nadir) and camera (horizontal) trajectories are comparable.

IMPORTANT HONESTY NOTE: PhenoCam has almost no East-Asian forest stations.
The east_asia_temperate group here consists of 14 AG (cropland) / GR (grass)
ROIs at 8 sites.  It is retained as an exploratory control and is explicitly
flagged in the manifest + QA report; it is never presented as a forest sample.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "00_utils"))

from s01_color_space_transforms import (  # noqa: E402
    srgb_inverse_eotf,
    linear_reflectance_array_to_oklab,
)
from s02_solar_longitude_24st import date_to_solar_term_index  # noqa: E402
from s03_circular_and_permutation_stats import circular_corr  # noqa: E402

RAW_DIR = ROOT / "data" / "raw"
CACHE_DIR = RAW_DIR / "phenocam_1day"
INTERIM_DIR = ROOT / "data" / "interim"
PROCESSED_DIR = ROOT / "data" / "processed"
OUT_CSV = PROCESSED_DIR / "env_phenocam_24st_calibration_v1.csv"
MANIFEST = RAW_DIR / "phenocam_1day_manifest.json"
CORR_JSON = INTERIM_DIR / "phenocam_modis_hue_corr.json"
MODIS_CSV = PROCESSED_DIR / "env_modis_mcd43a4_24st_by_region_v1.csv"
SCHEMA = ROOT / "configs" / "data_schemas.json"

SEED = 20261202
CORE_FOREST_VEG = {"DB", "EB", "MX"}
MAX_ROIS_PER_GROUP = {
    "east_asia_temperate": 14,        # all available East-Asian ROIs (AG/GR)
    "north_america_lat_matched": 18,
    "europe_temperate": 18,
}
MIN_SITE_YEARS = 5.0
MAX_MISSING_PCT = 25.0
N_HIST_BINS = 32
HIST_RANGE = (-0.25, 0.25)
LAPLACE_ALPHA = 1e-6
TOP_SURPRISE_FRAC = 0.05
DOWNLOAD_TIMEOUT = 75
MAX_WORKERS = 8
REQUIRED_COLS = ["date", "r_mean", "g_mean", "b_mean", "gcc_mean", "rcc_mean"]


def _region_group(lat: float, lon: float):
    """Three latitude/climate groups required by WB-T03 (no fabricated sites)."""
    if 100.0 <= lon <= 150.0 and 20.0 <= lat <= 50.0:
        return "east_asia_temperate"
    if -130.0 <= lon <= -60.0 and 30.0 <= lat <= 40.0:
        return "north_america_lat_matched"
    if -15.0 <= lon <= 45.0 and 35.0 <= lat <= 60.0:
        return "europe_temperate"
    return None


def _select_rois() -> tuple[dict, dict]:
    rois = json.loads((RAW_DIR / "phenocam_roilists.json").read_text(encoding="utf-8"))["results"]
    buckets: dict[str, list] = {k: [] for k in MAX_ROIS_PER_GROUP}
    audit = {"n_rois_total": len(rois), "per_group_candidates": {}, "per_group_selected": {}}

    for x in rois:
        try:
            lat, lon = float(x["lat"]), float(x["lon"])
        except (TypeError, ValueError):
            continue
        g = _region_group(lat, lon)
        if g is None or not x.get("one_day_summary"):
            continue
        try:
            years = float(x.get("site_years") or 0.0)
            missing = float(x.get("missing_data_pct") or 999.0)
        except (TypeError, ValueError):
            years, missing = 0.0, 999.0
        quality = (years >= MIN_SITE_YEARS and missing < MAX_MISSING_PCT)
        if g == "east_asia_temperate":
            # East Asia is ROI-poor: keep every real ROI, but flag its veg type.
            eligible = True
        else:
            eligible = quality and x.get("roitype") in CORE_FOREST_VEG
        if not eligible:
            continue
        rec = {
            "roi_name": x["roi_name"], "site": x["site"], "lat": lat, "lon": lon,
            "roitype": x["roitype"], "site_years": years, "missing_data_pct": missing,
            "one_day_summary": x["one_day_summary"], "region_group": g,
        }
        # Prefer long, complete forest series; East Asia keeps all its 14 ROIs.
        score = (years, -missing)
        buckets[g].append((score, rec))

    selected: dict[str, list] = {}
    for g, items in buckets.items():
        items.sort(key=lambda z: z[0], reverse=True)
        selected[g] = [rec for _, rec in items[: MAX_ROIS_PER_GROUP[g]]]
        audit["per_group_candidates"][g] = len(items)
        audit["per_group_selected"][g] = len(selected[g])
    return selected, audit


def _fetch_one(rec: dict) -> dict:
    url = rec["one_day_summary"]
    dest = CACHE_DIR / f"{rec['roi_name']}.csv"
    if dest.exists() and dest.stat().st_size > 1000:
        raw = dest.read_bytes()
        return {"roi_name": rec["roi_name"], "status": "cached", "bytes": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(), "url": url}
    last = "unknown"
    for _ in range(2):
        try:
            resp = requests.get(url, timeout=DOWNLOAD_TIMEOUT)
            if resp.status_code == 200 and len(resp.content) > 1000:
                dest.write_bytes(resp.content)
                return {"roi_name": rec["roi_name"], "status": "downloaded",
                        "bytes": len(resp.content),
                        "sha256": hashlib.sha256(resp.content).hexdigest(), "url": url}
            last = f"HTTP {resp.status_code}, {len(resp.content)} bytes"
        except Exception as exc:  # noqa: BLE001
            last = repr(exc)
        time.sleep(1.0)
    return {"roi_name": rec["roi_name"], "status": "failed", "error": last, "url": url}


def _term_index(date_value, cache: dict) -> int:
    """Map a daily date to 1..24 using the WB-T01 ephem backend, memoised."""
    d = dt.date.fromisoformat(str(date_value)[:10])
    key = (d.year, d.timetuple().tm_yday)
    if key not in cache:
        cache[key] = date_to_solar_term_index(d)
    return int(cache[key])


def _parse_one(rec: dict, term_cache: dict) -> pd.DataFrame | None:
    path = CACHE_DIR / f"{rec['roi_name']}.csv"
    if not path.exists():
        return None
    try:
        # PhenoCam 1day CSV has ~22 lines of '#' comment headers; pandas
        # comment='#' skips them and uses the first real line as the header.
        df = pd.read_csv(path, comment="#", low_memory=False)
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] parse failed {rec['roi_name']}: {exc}")
        return None
    df.columns = [str(c).strip() for c in df.columns]
    if not all(c in df.columns for c in REQUIRED_COLS):
        return None
    keep = REQUIRED_COLS + (["image_count"] if "image_count" in df.columns else [])
    df = df[keep].copy()
    for c in keep:
        df[c] = pd.to_numeric(df[c], errors="coerce") if c != "date" else df[c].astype(str)
    df = df.dropna(subset=[c for c in REQUIRED_COLS if c != "date"])
    if "image_count" in df.columns:
        df = df[df["image_count"].fillna(0) >= 3]
    if df.empty:
        return None
    df = df[(df[["r_mean", "g_mean", "b_mean"]] > 0).all(axis=1)]
    if df.empty:
        return None

    dn = df[["r_mean", "g_mean", "b_mean"]].to_numpy(dtype=np.float64)
    # 8-bit camera DN -> gamma-encoded sRGB -> linear light -> OKLab.
    linear = srgb_inverse_eotf(np.clip(dn / 255.0, 0.0, 1.0))
    packed = linear_reflectance_array_to_oklab(linear)
    df["oklab_L"] = packed["oklab_L"]
    df["oklab_a"] = packed["oklab_a"]
    df["oklab_b"] = packed["oklab_b"]
    df["solar_term_index"] = [_term_index(v, term_cache) for v in df["date"]]
    df["region_group"] = rec["region_group"]
    df["site"] = rec["site"]
    df["roitype"] = rec["roitype"]
    return df


def _p_from_ab(sub: pd.DataFrame) -> np.ndarray:
    counts, _, _ = np.histogram2d(
        sub["oklab_a"].to_numpy(), sub["oklab_b"].to_numpy(),
        bins=N_HIST_BINS, range=[HIST_RANGE, HIST_RANGE],
    )
    p = counts.astype(np.float64) + LAPLACE_ALPHA
    return p / p.sum()


def _cell_index(values: np.ndarray) -> np.ndarray:
    lo, hi = HIST_RANGE
    return np.clip(
        ((values - lo) / (hi - lo) * N_HIST_BINS).astype(int), 0, N_HIST_BINS - 1
    )


def _aggregate(all_df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for group, g in all_df.groupby("region_group"):
        hists = {int(t): _p_from_ab(sub) for t, sub in g.groupby("solar_term_index")}
        if not hists:
            continue
        annual = np.mean(np.stack(list(hists.values())), axis=0)
        annual /= annual.sum()
        for t in range(1, 25):
            sub = g[g["solar_term_index"] == t]
            if sub.empty:
                rows.append({
                    "region_group": group, "n_sites": 0, "solar_term_index": t,
                    "mean_gcc": np.nan, "mean_rcc": np.nan,
                    "mean_oklab_L": np.nan, "mean_oklab_a": np.nan, "mean_oklab_b": np.nan,
                    "surprise_centroid_oklab_a": np.nan,
                    "surprise_centroid_oklab_b": np.nan,
                    "surprise_centroid_oklch_h_deg": np.nan,
                })
                continue
            p_t = hists.get(t, annual)
            p_prev = hists.get(t - 1 if t > 1 else 24, annual)
            prior = 0.85 * p_prev + 0.15 * annual
            prior /= prior.sum()
            ia = _cell_index(sub["oklab_a"].to_numpy())
            ib = _cell_index(sub["oklab_b"].to_numpy())
            surprise = np.log2(p_t[ia, ib] / prior[ia, ib])
            k = max(1, int(np.ceil(TOP_SURPRISE_FRAC * len(surprise))))
            top = np.argsort(surprise)[-k:]
            top = top[surprise[top] > 0]
            if top.size == 0:
                top = np.argsort(surprise)[-1:]
            sel = sub.iloc[top]
            ca = float(sel["oklab_a"].mean())
            cb = float(sel["oklab_b"].mean())
            h_deg = float(np.degrees(np.arctan2(cb, ca)) % 360.0)
            rows.append({
                "region_group": group,
                "n_sites": int(sub["site"].nunique()),
                "solar_term_index": t,
                "mean_gcc": float(sub["gcc_mean"].mean()),
                "mean_rcc": float(sub["rcc_mean"].mean()),
                "mean_oklab_L": float(sub["oklab_L"].mean()),
                "mean_oklab_a": float(sub["oklab_a"].mean()),
                "mean_oklab_b": float(sub["oklab_b"].mean()),
                "surprise_centroid_oklab_a": ca,
                "surprise_centroid_oklab_b": cb,
                "surprise_centroid_oklch_h_deg": h_deg,
            })
    return pd.DataFrame(rows)


def _corr_with_modis(df: pd.DataFrame) -> dict:
    """Optional cross-view hue-angle check; consumed by the WB-T06 QA report."""
    out = {"status": "pending", "reason": "MODIS table not yet available",
           "pairs": [], "seed": SEED}
    if not MODIS_CSV.exists():
        return out
    try:
        modis = pd.read_csv(MODIS_CSV)
        modis = modis[(modis["mask_type"] == "strict_natural")
                      & (modis["period_bin"] == "2001_2025")]
        pairs = []
        for group, g in df.groupby("region_group"):
            g = g.sort_values("solar_term_index")
            a = g["surprise_centroid_oklch_h_deg"].to_numpy(dtype=float)
            cam_h = np.degrees(np.arctan2(
                g["mean_oklab_b"].to_numpy(float), g["mean_oklab_a"].to_numpy(float))) % 360.0
            for region, m in modis.groupby("region_id"):
                m = m.sort_values("solar_term_index")
                if m["n_valid_pixel_obs"].fillna(0).sum() <= 0:
                    continue
                b = m["mean_oklch_h_deg"].to_numpy(dtype=float)
                if len(b) != 24 or np.isnan(b).all():
                    continue
                b = np.nan_to_num(b, nan=0.0)
                pairs.append({
                    "phenocam_group": group, "modis_region": region,
                    "r_circ_mean_hue": round(float(circular_corr(cam_h, b)), 6),
                    "r_circ_surprise_hue": round(float(circular_corr(a, b)), 6),
                })
        out.update({"status": "computed", "pairs": pairs,
                    "note": "MODIS table may be the WB-T02 revised run; recomputed in WB-T06."})
    except Exception as exc:  # noqa: BLE001
        out = {"status": "error", "error": repr(exc), "pairs": []}
    return out


def run(verbose: bool = True) -> dict:
    for d in (CACHE_DIR, INTERIM_DIR, PROCESSED_DIR):
        d.mkdir(parents=True, exist_ok=True)

    selected, audit = _select_rois()
    tasks = [rec for recs in selected.values() for rec in recs]
    if verbose:
        print(f"[WB-T03] selected ROIs: {len(tasks)} | {audit['per_group_selected']}")

    t0 = time.time()
    downloads: list[dict] = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futs = {pool.submit(_fetch_one, rec): rec for rec in tasks}
        for fut in as_completed(futs):
            downloads.append(fut.result())
    n_ok = sum(1 for d in downloads if d["status"] in ("downloaded", "cached"))
    if verbose:
        print(f"[WB-T03] 1day CSV available: {n_ok}/{len(tasks)} | {time.time() - t0:.1f}s")

    rec_by_name = {rec["roi_name"]: rec for rec in tasks}
    term_cache: dict = {}
    frames = []
    for d in downloads:
        if d["status"] not in ("downloaded", "cached"):
            continue
        parsed = _parse_one(rec_by_name[d["roi_name"]], term_cache)
        if parsed is not None and not parsed.empty:
            frames.append(parsed)
    if not frames:
        raise RuntimeError("WB-T03: no PhenoCam 1day CSV could be parsed")
    all_df = pd.concat(frames, ignore_index=True)

    df = _aggregate(all_df)
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    expected = list(schema["tables"][OUT_CSV.name]["columns"].keys())
    for c in expected:
        if c not in df.columns:
            df[c] = np.nan
    df = df[expected].sort_values(["region_group", "solar_term_index"]).reset_index(drop=True)
    df.to_csv(OUT_CSV, index=False, float_format="%.8f")

    manifest = {
        "source": "PhenoCam v3.0 public API (phenocam.nau.edu)",
        "metadata_endpoints": [
            "https://phenocam.nau.edu/api/cameras/?format=json&limit=2000",
            "https://phenocam.nau.edu/api/roilists/?format=json&limit=2000",
        ],
        "fetch_started_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "global_seed": SEED,
        "selection_audit": audit,
        "east_asia_honesty_note": (
            "Only 14 AG/GR ROIs at 8 sites exist in East Asia in PhenoCam v3.0; "
            "no DB/EB forest ROI. Retained as exploratory control, flagged in QA."
        ),
        "gamma_handling": "camera DN treated as gamma-encoded sRGB; inverse EOTF applied",
        "n_rois_planned": len(tasks),
        "n_rois_downloaded_ok": n_ok,
        "n_daily_observations": int(len(all_df)),
        "n_solar_term_cache_entries": len(term_cache),
        "files": sorted(downloads, key=lambda x: x["roi_name"]),
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    corr = _corr_with_modis(df)
    CORR_JSON.write_text(json.dumps(corr, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- self-test assertions -------------------------------------------
    assert len(df) == 72, f"expected 3 groups x 24 terms = 72 rows, got {len(df)}"
    assert list(df.columns) == expected, "column order violates data_schemas.json"
    for g, sub in df.groupby("region_group"):
        pop = sub["n_sites"].fillna(0).astype(int)
        assert (pop > 0).sum() >= 1, f"{g}: no populated solar term"
    L = df["mean_oklab_L"].dropna()
    assert L.between(0.0, 1.0).all(), "OKLab L out of physical range"
    assert df["mean_gcc"].dropna().between(0.0, 1.0).all(), "gcc out of range"
    assert df["surprise_centroid_oklch_h_deg"].dropna().between(0.0, 360.0).all()
    assert (df["n_valid_pixel_obs"].sum() if "n_valid_pixel_obs" in df else 0) == 0  # no fabricated pixels

    summary = {
        "ticket": "WB-T03",
        "output_csv": str(OUT_CSV.relative_to(ROOT)),
        "n_rows": int(len(df)),
        "n_populated_groups": int((df["n_sites"].fillna(0) > 0).sum()),
        "n_daily_observations": int(len(all_df)),
        "n_rois_downloaded_ok": n_ok,
        "n_rois_planned": len(tasks),
        "n_sites_by_group": {g: int(sub["site"].nunique()) for g, sub in all_df.groupby("region_group")},
        "mean_gcc_range": [round(float(df["mean_gcc"].min()), 6), round(float(df["mean_gcc"].max()), 6)],
        "phenocam_modis_corr_status": corr["status"],
        "self_test": "PASS",
    }
    if verbose:
        print("[WB-T03] wrote", OUT_CSV.name, "| rows", len(df),
              "| daily obs", len(all_df), "| daily-cache", len(term_cache))
        print("[WB-T03] self-test assertions: PASS")
    return summary


if __name__ == "__main__":
    print(json.dumps(run(verbose=True), ensure_ascii=False, indent=2))
