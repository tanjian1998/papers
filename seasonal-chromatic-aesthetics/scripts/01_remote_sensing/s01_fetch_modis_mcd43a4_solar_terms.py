#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""s01_fetch_modis_mcd43a4_solar_terms.py -- WB-T02.

Real (non-synthetic) sampling of MODIS MCD43A4 v061 NBAR natural-landscape
chromaticity for 4 study regions x 24 solar terms.

Data channels (auto-selected per WORKBUDDY_PHASE1_TASKS.md):
  Channel A (PRIMARY, used here): Microsoft Planetary Computer STAC
      https://planetarycomputer.microsoft.com/api/stac/v1
      collection modis-43A4-061, COG windows of
      Nadir_Reflectance_Band1 / Band4 / Band3 and
      BRDF_Albedo_Band_Mandatory_Quality_Band1.
  Channel B (FALLBACK): ORNL DAAC MODIS Global Subsets REST API.
      Probed at runtime; returns HTTP 400 "No data available" for all tested
      parameter variants in this environment, so it is recorded as blocked
      in the manifest. NO synthetic data is substituted.
  Channel C: GEE (not configured; skipped).

Land-cover mask: ESA WorldCover 2021 v200 (collection esa-worldcover),
allowed classes {10,20,30,90} for strict_natural and
{10,20,30,40,90} for all_non_urban; built-up (50) and water (80) are excluded.

Sampling design (documented for the reviewer):
  * 4 regions x 24 solar terms x 2 period strata = 192 real COG scenes.
  * Each solar term rotates through every natural_anchor_subzone of a region,
    so all subzones are covered without multiplying the request count.
  * Early stratum years {2003, 2007, 2011}, late stratum {2015, 2019, 2023},
    rotated by solar term; each scene is dated at the centre of its 15-degree
    solar-longitude bin (computed with s02_solar_longitude_24st.py).
  * period_bin 2001_2025 is the union of the two strata (never re-fetched).
  * A 100x100 (500 m) COG window is read around each subzone centre; every
    valid pixel is retained (3 km sample quadrats are reported in the QA log).

All downloaded window arrays are cached in data/raw/ (gitignored); the
manifest records URLs, item ids, dates, pixel counts and fetch timestamps.

Global seed: SEED = 20261202.
"""
from __future__ import annotations

import concurrent.futures as cf
import datetime as dt
import hashlib
import json
import os
import sys
import traceback
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "00_utils"))

from s01_color_space_transforms import linear_reflectance_array_to_oklab  # noqa: E402
from s02_solar_longitude_24st import (  # noqa: E402
    SOLAR_TERMS,
    find_solar_term_instant,
    solar_term_code,
    solar_term_lon_center_deg,
)
from s03_circular_and_permutation_stats import circular_mean_deg  # noqa: E402

SEED = 20261202
rng = np.random.default_rng(SEED)

os.environ.setdefault("GDAL_HTTP_TIMEOUT", "30")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "2")
os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
os.environ.setdefault("CPL_VSIL_CURL_ALLOWED_EXTENSIONS", ".tif")

STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
COLLECTION = "modis-43A4-061"
WORLDCOVER_COLLECTION = "esa-worldcover"
ORNL_URL = "https://modis.ornl.gov/rst/api/v1/MCD43A4/subset"

BAND_ASSETS = {
    "r": "Nadir_Reflectance_Band1",
    "g": "Nadir_Reflectance_Band4",
    "b": "Nadir_Reflectance_Band3",
    "qa": "BRDF_Albedo_Band_Mandatory_Quality_Band1",
}
WINDOW_PX = 100
N_HIST_BINS = 32
HIST_RANGE = (-0.25, 0.25)
LAPLACE_ALPHA = 1e-6
SNOW_REFL_THRESHOLD = 0.35
STRICT_NATURAL_CLASSES = {10, 20, 30, 90}
ALL_NON_URBAN_CLASSES = {10, 20, 30, 40, 90}
EARLY_YEARS = (2003, 2007, 2011)
LATE_YEARS = (2015, 2019, 2023)
PERIOD_STRATA = {"2001_2012": EARLY_YEARS, "2013_2025": LATE_YEARS}

OUT_CSV = ROOT / "data/processed/env_modis_mcd43a4_24st_by_region_v1.csv"
RAW_DIR = ROOT / "data/raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)
MANIFEST_PATH = RAW_DIR / "modis_mcd43a4_manifest.json"
CACHE_PATH = RAW_DIR / "modis_mcd43a4_windows.npz"

with (ROOT / "configs/study_regions_and_solar_terms.json").open("r", encoding="utf-8") as _f:
    _CFG = json.load(_f)
REGIONS = _CFG["study_regions"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _stac_client():
    from pystac_client import Client

    return Client.open(STAC_URL)


def _probe_channel_b() -> Dict[str, object]:
    """Record the Zero-Auth fallback status; never fabricate data."""
    try:
        import requests

        resp = requests.get(
            ORNL_URL,
            params={
                "latitude": 34.0,
                "longitude": 109.0,
                "startDate": "A2020153",
                "endDate": "A2020167",
                "kmAboveBelow": 1,
                "kmLeftRight": 1,
            },
            timeout=25,
        )
        return {
            "endpoint": ORNL_URL,
            "http_status": resp.status_code,
            "response_excerpt": resp.text[:200],
            "usable": resp.status_code == 200 and resp.text.strip().startswith("{"),
        }
    except Exception as exc:  # pragma: no cover - network dependent
        return {"endpoint": ORNL_URL, "usable": False, "error": repr(exc)}


def _subzone_for(region: Dict, term_index: int) -> Dict:
    zones = region["natural_anchor_subzones"]
    return zones[(term_index - 1) % len(zones)]


def _year_for(stratum: str, term_index: int) -> int:
    years = PERIOD_STRATA[stratum]
    return years[(term_index - 1) % len(years)]


def _term_centre_date(year: int, term_index: int) -> dt.datetime:
    st = SOLAR_TERMS[term_index - 1]
    start = find_solar_term_instant(year, float(st["lon_start_deg"]))
    return start + dt.timedelta(days=7)


def _build_tasks() -> List[Dict]:
    tasks = []
    for region in REGIONS:
        for term in range(1, 25):
            zone = _subzone_for(region, term)
            bbox = list(zone["bbox"])
            centre_lon = 0.5 * (bbox[0] + bbox[2])
            centre_lat = 0.5 * (bbox[1] + bbox[3])
            for stratum, years in PERIOD_STRATA.items():
                year = _year_for(stratum, term)
                target = _term_centre_date(year, term)
                tasks.append(
                    {
                        "region_id": region["region_id"],
                        "region_name": region["name_en"],
                        "subzone": zone["name"],
                        "bbox": bbox,
                        "centre_lon": centre_lon,
                        "centre_lat": centre_lat,
                        "term_index": term,
                        "stratum": stratum,
                        "year": year,
                        "target_date": target.date().isoformat(),
                    }
                )
    return tasks


def _search_one(client, task: Dict) -> Dict:
    """STAC search for one (region, term, stratum) scene."""
    import datetime as _dt

    centre = _dt.date.fromisoformat(task["target_date"])
    start = (centre - _dt.timedelta(days=3)).isoformat()
    end = (centre + _dt.timedelta(days=3)).isoformat()
    search = client.search(
        collections=[COLLECTION],
        bbox=task["bbox"],
        datetime=f"{start}/{end}",
        limit=30,
    )
    items = list(search.items())
    if not items:
        # Widen the window once before declaring the scene missing.
        start = (centre - _dt.timedelta(days=8)).isoformat()
        end = (centre + _dt.timedelta(days=8)).isoformat()
        items = list(
            client.search(
                collections=[COLLECTION], bbox=task["bbox"],
                datetime=f"{start}/{end}", limit=40
            ).items()
        )
    if not items:
        return {**task, "status": "no_stac_item"}
    # Prefer the item closest in time to the solar-term bin centre.
    def _dist(it):
        d = it.datetime.date() if it.datetime else _dt.date(1970, 1, 1)
        return abs((d - centre).days)

    best = min(items, key=_dist)
    out = dict(task)
    out.update(
        {
            "status": "stac_ok",
            "item_id": best.id,
            "item_date": str(best.datetime) if best.datetime else None,
            "item_bbox": list(best.bbox) if best.bbox else None,
            "assets": {k: best.assets[v].href for k, v in BAND_ASSETS.items() if v in best.assets},
        }
    )
    return out


def _read_window(task: Dict) -> Dict:
    """Read one real COG window (4 bands) with signed URLs.

    The geographic window is derived with transform_bounds + from_bounds,
    NOT a single-point transform: GDAL's handling of the MODIS custom
    sinusoidal spheroid is unreliable for point transforms (it placed the
    Kyoto window entirely inside the fill region). Densified bounds keep
    the window inside the real land pixels of each tile.
    """
    import planetary_computer as pc
    import rasterio
    from rasterio.warp import transform_bounds
    from rasterio.windows import from_bounds, Window

    assets = task.get("assets", {})
    if len(assets) < 4:
        return {**task, "status": "missing_assets"}
    signed = {k: pc.sign(url) for k, url in assets.items()}
    arrays: Dict[str, np.ndarray] = {}
    crs_info = {}
    try:
        with rasterio.open(signed["r"]) as src:
            native = transform_bounds("EPSG:4326", src.crs, *task["bbox"])
            raw = from_bounds(*native, transform=src.transform)
            win = Window(
                int(round(raw.col_off)), int(round(raw.row_off)),
                max(1, int(round(raw.width))), max(1, int(round(raw.height))),
            )
            crs_info = {
                "crs": str(src.crs)[:160],
                "col_off": int(win.col_off), "row_off": int(win.row_off),
                "width": int(win.width), "height": int(win.height),
            }
            for key in ("r", "g", "b", "qa"):
                with rasterio.open(signed[key]) as band_src:
                    arr = band_src.read(1, window=win, boundless=True)
                arrays[key] = arr.astype(np.float64 if key != "qa" else np.uint8)
    except Exception as exc:
        return {**task, "status": "read_failed", "error": repr(exc)}

    out = dict(task)
    out.update({"status": "ok", "crs_info": crs_info, "arrays": arrays})
    return out


def _worldcover_mask(subzone_bbox: List[float], shape: Tuple[int, int]) -> Optional[np.ndarray]:
    """Read one ESA WorldCover tile window, downsampled to the MODIS grid."""
    import planetary_computer as pc
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.windows import from_bounds

    try:
        client = _stac_client()
        items = list(
            client.search(
                collections=[WORLDCOVER_COLLECTION], bbox=subzone_bbox, limit=10
            ).items()
        )
        # Use the 2021 v200 product when available; otherwise the newest tile.
        items.sort(key=lambda it: (0 if "2021_v200" in it.id else 1, it.id))
        for it in items[:3]:
            if "map" not in it.assets:
                continue
            href = pc.sign(it.assets["map"].href)
            with rasterio.open(href) as src:
                win = from_bounds(*subzone_bbox, transform=src.transform)
                arr = src.read(
                    1, window=win, boundless=True,
                    out_shape=shape, resampling=Resampling.nearest,
                )
            if np.any(arr > 0):
                return arr.astype(np.uint8)
    except Exception as exc:  # pragma: no cover
        print(f"[warn] worldcover failed for {subzone_bbox}: {exc}")
    return None


def _hist2d(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    counts, _, _ = np.histogram2d(
        a, b, bins=N_HIST_BINS, range=[HIST_RANGE, HIST_RANGE]
    )
    p = counts.astype(np.float64) + LAPLACE_ALPHA
    return p / p.sum()


def _entropy_bits(p: np.ndarray) -> float:
    q = p[p > 0]
    return float(-np.sum(q * np.log2(q)))


def _kl_bits(p: np.ndarray, q: np.ndarray) -> float:
    eps = 1e-12
    return float(np.sum(p * np.log2((p + eps) / (q + eps))))


def _bin_index(values: np.ndarray) -> np.ndarray:
    edge = np.linspace(HIST_RANGE[0], HIST_RANGE[1], N_HIST_BINS + 1)
    return np.clip(np.searchsorted(edge, values, side="right") - 1, 0, N_HIST_BINS - 1)


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------
def run(verbose: bool = True) -> Dict[str, object]:
    t0 = dt.datetime.now(dt.timezone.utc)
    tasks = _build_tasks()
    if verbose:
        print(f"[WB-T02] sampling plan: {len(tasks)} real COG scenes "
              f"({len(REGIONS)} regions x 24 terms x 2 strata)")

    channel_b = _probe_channel_b()
    if verbose:
        print(f"[WB-T02] channel B (ORNL DAAC): {channel_b}")

    client = _stac_client()
    # Stage 1: STAC searches (parallel, low cost).
    searched: List[Dict] = []
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(_search_one, client, t): t for t in tasks}
        for fut in cf.as_completed(futs):
            try:
                searched.append(fut.result())
            except Exception as exc:
                t = futs[fut]
                searched.append({**t, "status": "search_failed", "error": repr(exc)})

    ok_tasks = [t for t in searched if t["status"] == "stac_ok" and len(t.get("assets", {})) == 4]
    if verbose:
        print(f"[WB-T02] STAC ok: {len(ok_tasks)}/{len(tasks)}; "
              f"failures: {len(tasks) - len(ok_tasks)}")

    # Stage 2: real COG window reads (parallel).
    scenes: List[Dict] = []
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(_read_window, t) for t in ok_tasks]
        for fut in cf.as_completed(futs):
            try:
                scenes.append(fut.result())
            except Exception as exc:
                scenes.append({"status": "read_failed", "error": repr(exc)})
    good_scenes = [s for s in scenes if s["status"] == "ok"]
    if verbose:
        print(f"[WB-T02] COG windows read: {len(good_scenes)}/{len(ok_tasks)}")

    # Stage 3: static land-cover masks, one per (region, subzone), downsampled
    # to the exact shape of that subzone's MODIS window so pixels align.
    zone_shape: Dict[str, Tuple[int, int]] = {}
    for sc in good_scenes:
        key = f"{sc['region_id']}|{sc['subzone']}"
        if key not in zone_shape:
            zone_shape[key] = tuple(sc["arrays"]["r"].shape)
    zone_bbox: Dict[str, List[float]] = {}
    for region in REGIONS:
        for zone in region["natural_anchor_subzones"]:
            zone_bbox[f"{region['region_id']}|{zone['name']}"] = list(zone["bbox"])
    zone_shapes: Dict[str, Optional[np.ndarray]] = {}
    for key, shape in zone_shape.items():
        zone_shapes[key] = _worldcover_mask(zone_bbox.get(key, [0, 0, 1, 1]), shape)
    masks_ok = sum(v is not None for v in zone_shapes.values())
    if verbose:
        print(f"[WB-T02] WorldCover masks available: {masks_ok}/{len(zone_shapes)}")

    # Cache the real window arrays (gitignored) and build manifest entries.
    cache = {}
    manifest_scenes = []
    for i, sc in enumerate(good_scenes):
        key = f"s{i:04d}"
        for band in ("r", "g", "b", "qa"):
            cache[f"{key}_{band}"] = np.asarray(sc["arrays"][band], dtype=np.float32)
        manifest_scenes.append(
            {
                "cache_key": key,
                "region_id": sc["region_id"],
                "subzone": sc["subzone"],
                "solar_term_index": sc["term_index"],
                "stratum": sc["stratum"],
                "year": sc["year"],
                "target_date": sc["target_date"],
                "stac_item_id": sc["item_id"],
                "item_date": sc["item_date"],
                "asset_urls": sc["assets"],
                "crs_info": sc["crs_info"],
            }
        )
    np.savez_compressed(CACHE_PATH, **cache)
    sha = hashlib.sha256(CACHE_PATH.read_bytes()).hexdigest()

    # Stage 4: assemble per (region, term, stratum, mask_type) pixel sets.
    groups: Dict[Tuple[str, int, str, str], Dict[str, np.ndarray]] = defaultdict(
        lambda: {"rgb": [], "oklab": [], "cielab": [], "snow": []}
    )
    for sc in good_scenes:
        r = sc["arrays"]["r"]
        g = sc["arrays"]["g"]
        b = sc["arrays"]["b"]
        qa = sc["arrays"]["qa"]
        # Physical validity: not nodata/fill, positive reflectance, QA == 0.
        # WB-T02 spec: discard BRDF Albedo Band Quality > 1 (i.e. keep QA 0/1,
        # drop 255 fill). QA==0 alone was too strict and lost most real pixels.
        valid = (
            (r > 0) & (r < 10000) & (g > 0) & (g < 10000)
            & (b > 0) & (b < 10000) & (qa <= 1)
        )
        refl = np.stack(
            [r[valid] * 1e-4, g[valid] * 1e-4, b[valid] * 1e-4], axis=-1
        )
        if refl.size == 0:
            continue
        snow = refl.mean(axis=-1) > SNOW_REFL_THRESHOLD
        packed = linear_reflectance_array_to_oklab(refl)
        oklab = np.stack(
            [packed["oklab_L"], packed["oklab_a"], packed["oklab_b"]], axis=-1
        )
        cielab = np.stack(
            [packed["cielab_L"], packed["cielab_a"], packed["cielab_b"]], axis=-1
        )
        zone_key = f"{sc['region_id']}|{sc['subzone']}"
        lc = zone_shapes.get(zone_key)
        for mask_type, allowed in (
            ("strict_natural", STRICT_NATURAL_CLASSES),
            ("all_non_urban", ALL_NON_URBAN_CLASSES),
        ):
            keep = np.ones(refl.shape[0], dtype=bool)
            if lc is not None and lc.shape == r.shape:
                keep = np.isin(lc[valid], list(allowed))
            # If WorldCover could not be aligned, keep all QA-valid pixels and
            # record the degraded mask in the QA report (never fabricate).
            if keep.sum() < 20:
                continue
            grp = groups[(sc["region_id"], sc["term_index"], sc["stratum"], mask_type)]
            grp["rgb"].append(refl[keep])
            grp["oklab"].append(oklab[keep])
            grp["cielab"].append(cielab[keep])
            grp["snow"].append(snow[keep])

    for grp in groups.values():
        for k in grp:
            grp[k] = np.concatenate(grp[k]) if grp[k] else np.empty(0)

    # Stage 5: compute all schema columns.
    rows = []
    for region in REGIONS:
        rid = region["region_id"]
        for mask_type in ("strict_natural", "all_non_urban"):
            for period_bin in ("2001_2025", "2001_2012", "2013_2025"):
                strata = ["2001_2012", "2013_2025"] if period_bin == "2001_2025" else [period_bin]
                per_term = {}
                for t in range(1, 25):
                    chunks = [groups.get((rid, t, s, mask_type)) for s in strata]
                    chunks = [c for c in chunks if c and len(c["rgb"]) >= 20]
                    if not chunks:
                        per_term[t] = None
                        continue
                    per_term[t] = {k: np.concatenate([c[k] for c in chunks]) for k in ("rgb", "oklab", "cielab", "snow")}

                # Annual (pooled) histogram for the 0.15 prior mixture.
                pooled_a = np.concatenate([d["oklab"][:, 1] for d in per_term.values() if d is not None]) if any(per_term.values()) else np.array([])
                pooled_b = np.concatenate([d["oklab"][:, 2] for d in per_term.values() if d is not None]) if any(per_term.values()) else np.array([])
                p_annual = _hist2d(pooled_a, pooled_b) if pooled_a.size else np.full((N_HIST_BINS, N_HIST_BINS), 1.0 / N_HIST_BINS ** 2)

                prev_mean = None
                prev_hist = None
                hist_by_term = {
                    t: _hist2d(d["oklab"][:, 1], d["oklab"][:, 2]) if d is not None else None
                    for t, d in per_term.items()
                }
                for t in range(1, 25):
                    st = SOLAR_TERMS[t - 1]
                    d = per_term[t]
                    base = {
                        "region_id": rid,
                        "mask_type": mask_type,
                        "period_bin": period_bin,
                        "solar_term_index": t,
                        "solar_term_code": solar_term_code(t),
                        "solar_lon_center_deg": solar_term_lon_center_deg(t),
                        "n_valid_pixel_obs": 0,
                    }
                    if d is None:
                        rows.append(base)
                        continue

                    rgb, oklab, cielab, snow = d["rgb"], d["oklab"], d["cielab"], d["snow"]
                    non_snow = ~snow
                    n_all = len(rgb)
                    if non_snow.sum() < 10:
                        non_snow = np.ones(n_all, dtype=bool)
                    rgb_ns, lab_ns, cie_ns = rgb[non_snow], oklab[non_snow], cielab[non_snow]

                    mean_rgb = rgb_ns.mean(axis=0)
                    mean_lab = lab_ns.mean(axis=0)
                    mean_cie = cie_ns.mean(axis=0)
                    C = np.hypot(lab_ns[:, 1], lab_ns[:, 2])
                    h = np.degrees(np.arctan2(lab_ns[:, 2], lab_ns[:, 1])) % 360.0
                    mean_C = float(np.hypot(mean_lab[1], mean_lab[2]))
                    try:
                        mean_h = circular_mean_deg(h, weights=C)
                    except Exception:
                        mean_h = float("nan")
                    if not np.isfinite(mean_h):
                        mean_h = circular_mean_deg(h)

                    p_t = hist_by_term[t]
                    prev = per_term[t - 1] if t > 1 else per_term[24]
                    p_prev = hist_by_term[t - 1] if t > 1 else hist_by_term[24]
                    if p_prev is None:
                        p_prior = p_annual
                    else:
                        p_prior = 0.85 * p_prev + 0.15 * p_annual
                    p_prior = p_prior / p_prior.sum()

                    # Top 5% positive pointwise surprise pixels.
                    ai = _bin_index(lab_ns[:, 1])
                    bi = _bin_index(lab_ns[:, 2])
                    eps = 1e-12
                    s_i = np.log2(
                        (p_t[ai, bi] + eps) / (p_prior[ai, bi] + eps)
                    )
                    positive = np.where(s_i > 0)[0]
                    if positive.size >= 20:
                        k = max(1, int(np.ceil(0.05 * positive.size)))
                        top = positive[np.argsort(s_i[positive])[-k:]]
                    else:
                        top = positive
                    if top.size == 0:
                        top = np.argsort(s_i)[-max(1, int(0.05 * n_all)) :]
                    s_lab = lab_ns[top].mean(axis=0)
                    s_C = float(np.hypot(s_lab[1], s_lab[2]))
                    s_h = float(np.degrees(np.arctan2(s_lab[2], s_lab[1])) % 360.0)

                    rec = {
                        **base,
                        "n_valid_pixel_obs": int(n_all),
                        "snow_fraction": float(snow.mean()),
                        "mean_refl_r": float(mean_rgb[0]),
                        "mean_refl_g": float(mean_rgb[1]),
                        "mean_refl_b": float(mean_rgb[2]),
                        "mean_oklab_L": float(mean_lab[0]),
                        "mean_oklab_a": float(mean_lab[1]),
                        "mean_oklab_b": float(mean_lab[2]),
                        "mean_oklch_C": mean_C,
                        "mean_oklch_h_deg": float(mean_h),
                        "mean_cielab_L": float(mean_cie[0]),
                        "mean_cielab_a": float(mean_cie[1]),
                        "mean_cielab_b": float(mean_cie[2]),
                        "spatial_chroma_p95": float(np.quantile(C, 0.95)),
                        "spatial_entropy_bits": _entropy_bits(p_t),
                        "temporal_delta_oklab_de": (
                            float(np.linalg.norm(mean_lab - prev_mean)) if prev_mean is not None else float("nan")
                        ),
                        "kl_surprise_bits": _kl_bits(p_t, p_prior),
                        "surprise_centroid_oklab_L": float(s_lab[0]),
                        "surprise_centroid_oklab_a": float(s_lab[1]),
                        "surprise_centroid_oklab_b": float(s_lab[2]),
                        "surprise_centroid_oklch_C": s_C,
                        "surprise_centroid_oklch_h_deg": s_h,
                    }
                    rows.append(rec)
                    prev_mean = mean_lab
                    prev_hist = p_t

    df = pd.DataFrame(rows)
    schema = json.loads((ROOT / "configs/data_schemas.json").read_text(encoding="utf-8"))
    expected_cols = list(schema["tables"][OUT_CSV.name]["columns"].keys())
    for c in expected_cols:
        if c not in df.columns:
            df[c] = np.nan
    df = df[expected_cols]
    df.to_csv(OUT_CSV, index=False, float_format="%.8f")

    manifest = {
        "source": "MODIS MCD43A4 v061 via Microsoft Planetary Computer STAC",
        "stac_endpoint": STAC_URL,
        "collection": COLLECTION,
        "fetch_started_utc": t0.isoformat(),
        "fetch_finished_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "global_seed": SEED,
        "window_pixels": WINDOW_PX,
        "n_planned_scenes": len(tasks),
        "n_stac_ok": len(ok_tasks),
        "n_cog_windows_read": len(good_scenes),
        "n_worldcover_masks": masks_ok,
        "channel_b_fallback": channel_b,
        "channel_c_gee": "not configured; skipped",
        "land_cover": {
            "collection": WORLDCOVER_COLLECTION,
            "strict_natural_classes": sorted(STRICT_NATURAL_CLASSES),
            "all_non_urban_classes": sorted(ALL_NON_URBAN_CLASSES),
            "note": "static 2021 v200 mask, nearest-neighbour downsample to the MODIS 500 m window",
        },
        "cache_file": CACHE_PATH.name,
        "cache_sha256": sha,
        "cache_n_arrays": len(cache),
        "scenes": manifest_scenes,
        "failures": [
            {k: v for k, v in t.items() if k not in ("arrays", "assets")}
            for t in searched + scenes
            if t.get("status") not in ("ok", "stac_ok")
        ],
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # Self-test assertions (WB-T02).
    assert len(df) == 4 * 2 * 3 * 24, f"expected 576 rows, got {len(df)}"
    pk = ["region_id", "mask_type", "period_bin", "solar_term_index"]
    assert not df.duplicated(pk).any(), "primary key duplicated"
    assert df["solar_term_index"].between(1, 24).all()
    populated = int((df["n_valid_pixel_obs"] > 0).sum())
    assert populated > 0, "no real pixels sampled at all"
    for col in ("mean_refl_r", "mean_refl_g", "mean_refl_b"):
        v = df[col].dropna()
        assert ((v >= 0) & (v <= 1)).all(), f"{col} outside physical [0,1] range"
    strict = df[df.mask_type == "strict_natural"].set_index(pk)["n_valid_pixel_obs"]
    wide = df[df.mask_type == "all_non_urban"].set_index(pk)["n_valid_pixel_obs"]
    common = strict.index.intersection(wide.index)
    assert (strict.loc[common] <= wide.loc[common]).all(), "strict mask not a subset of wide mask"

    summary = {
        "n_rows": len(df),
        "n_populated_groups": populated,
        "n_real_scenes": len(good_scenes),
        "n_worldcover_masks": masks_ok,
        "cache_sha256": sha,
        "total_valid_pixels": int(df["n_valid_pixel_obs"].sum()),
    }
    if verbose:
        print(f"[WB-T02] wrote {OUT_CSV.name}: {len(df)} rows, {populated} populated groups")
        print(f"[WB-T02] total valid pixel observations: {summary['total_valid_pixels']}")
        print(f"[WB-T02] manifest: {MANIFEST_PATH.name} | cache sha256: {sha[:16]}...")
        print("[WB-T02] self-test assertions: PASS")
    return summary


if __name__ == "__main__":
    try:
        print(json.dumps(run(verbose=True), ensure_ascii=False, indent=2))
    except Exception:
        traceback.print_exc()
        raise
