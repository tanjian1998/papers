#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WB-R2-T01 | MODIS MCD43A4 v2: FIXED spatial support + multi-tile mosaic + multi-date composite.

Forensic-audit root cause #1 (R1) fixed here:
  * R1 used ``zones[(term-1) % len(zones)]`` and ``years[(term-1) % len(years)]``,
    so adjacent solar terms compared DIFFERENT mountains and DIFFERENT years.
  * R1 kept only STAC ``items[0]``; Qinling North Slope straddles h26v05/h27v05,
    so 8 Yellow-River terms fell out of bounds (col_off = -306) and read fill.

R2 invariants (configs/study_regions_and_solar_terms.json v1.1.0):
  1. For every ST01..ST24 in a region, use the EXACT SAME union of ALL
     natural_anchor_subzones (fixed support Omega_r). No term-index rotation.
  2. Iterate EVERY STAC item whose raster window actually intersects a subzone;
     clip the window to the tile (kills the negative col_off fill bug).
  3. Composite >= 4 dates per era stratum (12 dates for 2001_2025).
  4. ESA WorldCover reprojected with rasterio.warp.reproject onto the MODIS
     sinusoidal window grid (not an axis-aligned lon/lat resize).

Channel A only: Microsoft Planetary Computer STAC REST + SAS token (no
pystac-client / planetary-computer dependency). All R1 v1 outputs untouched.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import os
import pickle
import re
import sys
import threading

# GDAL/VSI HTTP reads have no built-in deadline; one stalled COG request can
# block a whole ThreadPoolExecutor group forever.  Bound every request.
os.environ.setdefault("GDAL_HTTP_TIMEOUT", "25")
os.environ.setdefault("GDAL_HTTP_CONNECTTIMEOUT", "15")
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "2")
os.environ.setdefault("GDAL_HTTP_RETRY_DELAY", "1")
import time
import urllib.request
from urllib.parse import urlparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from affine import Affine
from rasterio.crs import CRS
from rasterio.enums import Resampling
from rasterio.warp import reproject, transform_bounds, transform as warp_transform
from rasterio.windows import Window, from_bounds, transform as window_transform

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "00_utils"))
from s01_color_space_transforms import linear_rgb_to_xyz_d65, xyz_to_all  # noqa: E402
from s02_solar_longitude_24st import find_solar_term_instant  # noqa: E402

CFG = ROOT / "configs" / "study_regions_and_solar_terms.json"
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
OUT_CSV = PROCESSED_DIR / "env_modis_mcd43a4_24st_by_region_v2.csv"
MANIFEST = RAW_DIR / "modis_mcd43a4_round2_manifest.json"
SCENE_CACHE = RAW_DIR / "modis_r2_scene_meta.json"
COMMON_CACHE = RAW_DIR / "modis_r2_common_mask_cache.pkl"

STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
SAS_URL = "https://planetarycomputer.microsoft.com/api/sas/v1/token"
COLLECTION = "modis-43A4-061"
WORLDCOVER_COLLECTION = "esa-worldcover"
SAS_COLLECTION = "modis-43A4-061"

BAND_ASSETS = {
    "r": "Nadir_Reflectance_Band1",
    "g": "Nadir_Reflectance_Band4",
    "b": "Nadir_Reflectance_Band3",
    "qa": "BRDF_Albedo_Band_Mandatory_Quality_Band1",
}
# 3 era strata x 4 representative years = 12 dates; 2001_2025 pools all 12.
ERA_STRATA = {
    "2001_2008": [2001, 2003, 2005, 2007],
    "2009_2016": [2009, 2011, 2013, 2015],
    "2017_2025": [2017, 2019, 2021, 2023],
}
ALL_YEARS = sorted({y for v in ERA_STRATA.values() for y in v})
PERIOD_BINS = list(ERA_STRATA) + ["2001_2025"]
PERIOD_YEARS = {**ERA_STRATA, "2001_2025": ALL_YEARS}

N_HIST_BINS = 32
HIST_RANGE = (-0.25, 0.25)
LAPLACE_ALPHA = 1e-6
SNOW_REFL_THRESHOLD = 0.35
NATURAL_CLASSES = {10, 20, 30, 90}
MAX_WORKERS = 32
SEED = 20261202

_SAS_LOCK = threading.Lock()
_SAS = {"tokens": {}}   # (account/container) -> (token, timestamp)
_WC_LOCK = threading.Lock()
_WC_HREF = {"by_bbox": {}}
_WC_MASK_CACHE = {}   # geometry key -> (mask, n_sheets) | None


# ---------------------------------------------------------------------------
# network helpers
# ---------------------------------------------------------------------------
def _sign(href: str) -> str:
    """Sign a Planetary Computer blob URL.

    Tokens are scoped per ``{storage_account}/{container}``; a token fetched for
    the collection id ``modis-43A4-061`` returns HTTP 403 for the real COG host
    ``modiseuwest.blob.core.windows.net/modis-061-cogs``.  Derive the scope from
    the URL itself and cache each scope independently (WorldCover has its own).
    """
    p = urlparse(href)
    account = p.netloc.split(".")[0]
    container = p.path.strip("/").split("/")[0]
    key = f"{account}/{container}"
    with _SAS_LOCK:
        ent = _SAS["tokens"].get(key)
        if ent is None or time.time() - ent[1] > 540:
            req = urllib.request.Request(
                f"{SAS_URL}/{key}",
                headers={"User-Agent": "WorkBuddy"},
            )
            with urllib.request.urlopen(req, timeout=40) as r:
                tok = json.load(r)["token"]
            _SAS["tokens"][key] = (tok, time.time())
        tok = _SAS["tokens"][key][0]
    return f"{href}{'&' if '?' in href else '?'}{tok}"


def _stac_post(body: dict) -> dict:
    req = urllib.request.Request(
        STAC_URL + "/search",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "WorkBuddy"},
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=70) as r:
                return json.load(r)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(1.5 * (attempt + 1))
    return {}


def _term_target_date(year: int, term: dict) -> dt.date:
    # bin centre, safely away from the 15-degree boundaries
    lon = float(term["lon_start_deg"]) + 7.5
    return find_solar_term_instant(year, lon).date() + dt.timedelta(days=0)


def _pick_date_items(region_bbox, target: dt.date) -> list[dict]:
    """Search a +/-8 day window, then OURSELVES pick the closest real date.

    The PC STAC endpoint broadens datetime ranges for MCD43A4 (16-day rolling
    product), so relying on server-side filtering would silently return the
    wrong day.  We keep EVERY item of the chosen date (all sinusoidal tiles).
    """
    t0 = (target - dt.timedelta(days=8)).isoformat()
    t1 = (target + dt.timedelta(days=8)).isoformat()
    body = {
        "collections": [COLLECTION],
        "bbox": list(region_bbox),
        "datetime": f"{t0}/{t1}",
        "limit": 120,
    }
    j = _stac_post(body)
    feats = j.get("features", [])
    by_day = defaultdict(list)
    for f in feats:
        d = str(f.get("properties", {}).get("datetime", ""))[:10]
        if d:
            by_day[d].append(f)
    if not by_day:
        return []
    target_s = target.isoformat()
    best_day = min(by_day, key=lambda d: abs((dt.date.fromisoformat(d) - target).days))
    if abs((dt.date.fromisoformat(best_day) - dt.date.fromisoformat(target_s)).days) > 9:
        return []
    items = by_day[best_day]
    out = []
    for f in items:
        assets = f.get("assets", {})
        hrefs = {k: assets[v]["href"] for k, v in BAND_ASSETS.items() if v in assets}
        if len(hrefs) == 4:
            out.append({"id": f["id"], "date": best_day, "hrefs": hrefs})
    return out


def _worldcover_hrefs(lonlat_bbox) -> list[str]:
    """Return EVERY WorldCover 3x3-degree sheet intersecting ``lonlat_bbox``.

    Early-R2 bug (found by coordinate diagnosis): searching by the *subzone*
    bbox and taking ``features[0]`` selected sheet N33E105 (105-108E) for a
    MODIS h26v05 window that actually spans 108.31-110.19E, so source and
    destination had ZERO geographic overlap and ``reproject`` silently returned
    an all-zero mask.  The bbox passed here is derived from the DESTINATION
    MODIS grid corners (see ``_worldcover_reproject``), which guarantees
    overlap.  Multiple sheets are kept because a sinusoidal window can straddle
    more than one 3-degree sheet.
    """
    key = tuple(round(float(x), 3) for x in lonlat_bbox)
    with _WC_LOCK:
        if key in _WC_HREF["by_bbox"]:
            return _WC_HREF["by_bbox"][key]
        hrefs: list[str] = []
        try:
            j = _stac_post({
                "collections": [WORLDCOVER_COLLECTION],
                "bbox": list(lonlat_bbox),
                "limit": 50,
            })
            cand = [f for f in j.get("features", []) if "map" in f.get("assets", {})]
            # prefer the 2021 v200 release, then stable id order
            cand.sort(key=lambda f: (0 if "2021" in f["id"] else 1, f["id"]))
            seen = set()
            for f in cand:
                u = f["assets"]["map"]["href"]
                base = u.rsplit("/", 1)[-1]
                m = re.search(r"_([NS]\d+[EW]\d+)_", base)
                grid = m.group(1) if m else base
                if grid in seen:
                    continue
                seen.add(grid)
                hrefs.append(u)
        except Exception as exc:
            print(f"[warn] worldcover STAC failed for {lonlat_bbox}: {exc}")
        _WC_HREF["by_bbox"][key] = hrefs
        return hrefs


def _worldcover_reproject(dst_shape, dst_transform, dst_crs):
    """Invariant 3: EPSG:4326 WorldCover -> MODIS sinusoidal grid, exact.

    The destination lon/lat envelope is recovered from the MODIS grid corners
    via ``rasterio.warp.transform`` (NOT from the subzone bbox, which no longer
    describes the window once the sinusoidal tile clips it).  Every intersecting
    WorldCover sheet is reprojected separately onto the SAME destination grid
    and merged first-nonzero-wins, i.e. a destination-driven nearest-neighbour
    resampling of the mosaic rather than an axis-aligned lon/lat resize.
    """
    dtr = dst_transform if isinstance(dst_transform, Affine) else Affine(*dst_transform)
    dc = CRS.from_user_input(dst_crs)
    h, w = int(dst_shape[0]), int(dst_shape[1])
    cc = np.array([0.5, w - 0.5], dtype=float)
    rr = np.array([0.5, h - 0.5], dtype=float)
    xs = (dtr.c + dtr.a * cc[None, :] + dtr.b * rr[:, None]).ravel()
    ys = (dtr.f + dtr.d * cc[None, :] + dtr.e * rr[:, None]).ravel()
    lo, la = warp_transform(dc, "EPSG:4326", xs.tolist(), ys.tolist())
    sbbox = [float(min(lo)) - 0.02, float(min(la)) - 0.02,
             float(max(lo)) + 0.02, float(max(la)) + 0.02]
    # Many (region, zone, date-tile) keys share the SAME MODIS window geometry.
    # Cache the reprojected mask by geometry: stage2b then performs ~30 real
    # reprojections instead of one per scene (~3168), with identical results.
    cache_key = (h, w, tuple(round(float(x), 3) for x in list(dtr)[:6]),
                 tuple(round(float(x), 3) for x in sbbox))
    if cache_key in _WC_MASK_CACHE:
        return _WC_MASK_CACHE[cache_key]
    hrefs = _worldcover_hrefs(sbbox)
    if not hrefs:
        _WC_MASK_CACHE[cache_key] = None
        return None
    merged = np.zeros((h, w), dtype=np.uint8)
    n_sheets = 0
    for href in hrefs:
        try:
            with rasterio.open(_sign(href)) as wsrc:
                native = from_bounds(*sbbox, transform=wsrc.transform)
                c0 = max(0, int(math.floor(native.col_off)))
                r0 = max(0, int(math.floor(native.row_off)))
                c1 = min(wsrc.width, int(math.ceil(native.col_off + native.width)))
                r1 = min(wsrc.height, int(math.ceil(native.row_off + native.height)))
                if c1 <= c0 or r1 <= r0:
                    continue
                win = Window(c0, r0, c1 - c0, r1 - r0)
                out_h = min(1200, max(1, h * 4))
                out_w = min(1200, max(1, w * 4))
                arr = wsrc.read(1, window=win, out_shape=(out_h, out_w),
                                resampling=Resampling.nearest)
                wt = wsrc.window_transform(win)
                wt2 = Affine(wt.a * (win.width / out_w), wt.b, wt.c,
                             wt.d, wt.e * (win.height / out_h), wt.f)
                tmp = np.zeros((h, w), dtype=np.uint8)
                reproject(source=arr, destination=tmp, src_transform=wt2,
                          src_crs=wsrc.crs, dst_transform=dtr, dst_crs=dc,
                          resampling=Resampling.nearest)
                merged = np.where(merged == 0, tmp, merged)
                n_sheets += 1
        except Exception as exc:
            print(f"[warn] worldcover sheet reproject failed: {exc}")
    mask = np.isin(merged, list(NATURAL_CLASSES))
    # A zero-coverage mosaic means no sheet represented this window.  Degrade
    # to QA-only rather than silently killing every pixel; counted in manifest.
    if not mask.any():
        print(f"[warn] worldcover empty after reproject for {sbbox}; degraded")
        result = None
    else:
        result = (mask, n_sheets)
    _WC_MASK_CACHE[cache_key] = result
    return result


# ---------------------------------------------------------------------------
# scene preparation (one task per region/term/year)
# ---------------------------------------------------------------------------
def _prepare(region: dict, term_idx: int, year: int) -> list[dict]:
    term = SOLAR_TERMS[term_idx - 1]
    target = _term_target_date(year, term)
    items = _pick_date_items(region["bbox_wgs84"], target)
    if not items:
        return []
    scenes = []
    for it in items:
        # open the red band once to get geometry for this tile
        try:
            with rasterio.open(_sign(it["hrefs"]["r"])) as src:
                crs = src.crs
                tr = src.transform
                width, height = src.width, src.height
        except Exception:
            continue
        for zi, zone in enumerate(region["natural_anchor_subzones"]):
            bbox = list(zone["bbox"])
            native = transform_bounds("EPSG:4326", crs, *bbox)
            raw = from_bounds(*native, transform=tr)
            c0 = max(0, int(math.floor(raw.col_off)))
            r0 = max(0, int(math.floor(raw.row_off)))
            c1 = min(width, int(math.ceil(raw.col_off + raw.width)))
            r1 = min(height, int(math.ceil(raw.row_off + raw.height)))
            # skip tiles with NO real intersection (R1 read fill here)
            if c1 <= c0 or r1 <= r0:
                continue
            win = Window(c0, r0, c1 - c0, r1 - r0)
            scenes.append({
                "region_id": region["region_id"], "term": term_idx, "year": year,
                "date": it["date"], "tile": it["id"], "zone_idx": zi,
                "zone_name": zone["name"], "bbox": bbox,
                "win": [int(win.col_off), int(win.row_off), int(win.width), int(win.height)],
                "hrefs": it["hrefs"],
                "crs": str(crs), "transform": list(tr)[:6],
                "dst_transform": list(window_transform(win, tr))[:6],
            })
    return scenes


def _read_band(hrefs_key: str, scene: dict):
    col, row, w, h = scene["win"]
    win = Window(col, row, w, h)
    with rasterio.open(_sign(scene["hrefs"][hrefs_key])) as src:
        return src.read(1, window=win)


def _qa_ok(scene: dict):
    qa = _read_band("qa", scene)
    # BRDF mandatory quality 0/1 are good; >1 (incl. 255 fill) are not.
    return qa <= 1


def _rgb_ok(scene: dict):
    r = _read_band("r", scene).astype(np.float64)
    g = _read_band("g", scene).astype(np.float64)
    b = _read_band("b", scene).astype(np.float64)
    good = (r > 0) & (r < 10000) & (g > 0) & (g < 10000) & (b > 0) & (b < 10000)
    return r, g, b, good


def _read_band_window(hrefs: dict, band_key: str, win_tuple):
    """Read ONE band of a UNION window from a single COG.

    stage3 groups scenes by unique COG href; the union window covers every
    subzone window of that file, so one open() serves up to 3 scenes.
    """
    col, row, w, h = win_tuple
    last = None
    for attempt in range(3):
        try:
            with rasterio.open(_sign(hrefs[band_key])) as src:
                return src.read(1, window=Window(col, row, w, h))
        except Exception as exc:
            last = exc
            time.sleep(1.0 * (attempt + 1))
    raise last


# ---------------------------------------------------------------------------
# statistics
# ---------------------------------------------------------------------------
def _hist2d(a, b):
    counts, _, _ = np.histogram2d(a, b, bins=N_HIST_BINS, range=[HIST_RANGE, HIST_RANGE])
    p = counts.astype(np.float64) + LAPLACE_ALPHA
    return p / p.sum()


def _entropy_bits(p):
    q = p[p > 0]
    return float(-np.sum(q * np.log2(q)))


def _kl_bits(p, q):
    return float(np.sum(p * np.log2(np.maximum(p, 1e-300) / np.maximum(q, 1e-300))))


def _pos_surprise_centroid(p_t, p_prev):
    delta = np.maximum(0.0, p_t - p_prev)
    s = delta.sum()
    if s <= 0:
        return None
    edges = np.linspace(HIST_RANGE[0], HIST_RANGE[1], N_HIST_BINS + 1)
    centres = 0.5 * (edges[:-1] + edges[1:])
    wa = (delta.sum(axis=1) @ centres) / s  # marginal over b
    wb = (delta.sum(axis=0) @ centres) / s  # marginal over a
    return float(wa), float(wb)


def _summarise(rgb_stack, prev_hist=None):
    """rgb_stack: (N,3) LINEAR reflectance in [0,1]."""
    lab = xyz_to_all(linear_rgb_to_xyz_d65(rgb_stack))
    L, a, b = lab["oklab_L"], lab["oklab_a"], lab["oklab_b"]
    C, h = lab["oklch_C"], lab["oklch_h_deg"]
    p = _hist2d(a, b)
    out = {
        "n_valid_pixel_obs": int(rgb_stack.shape[0]),
        "mean_refl_r": float(rgb_stack[:, 0].mean()),
        "mean_refl_g": float(rgb_stack[:, 1].mean()),
        "mean_refl_b": float(rgb_stack[:, 2].mean()),
        "mean_oklab_L": float(L.mean()), "mean_oklab_a": float(a.mean()),
        "mean_oklab_b": float(b.mean()),
        "mean_oklch_C": float(C.mean()),
        "mean_oklch_h_deg": float((np.degrees(np.arctan2(b.mean(), a.mean())) % 360.0)),
        "mean_cielab_L": float(lab["cielab_L"].mean()),
        "mean_cielab_a": float(lab["cielab_a"].mean()),
        "mean_cielab_b": float(lab["cielab_b"].mean()),
        "spatial_chroma_p95": float(np.percentile(C, 95)),
        "spatial_entropy_bits": _entropy_bits(p),
        "kl_surprise_bits": _kl_bits(p, prev_hist) if prev_hist is not None else np.nan,
        "snow_fraction": float(np.mean(rgb_stack.mean(axis=1) > SNOW_REFL_THRESHOLD)),
        "snow_white_pixel_share": float(np.mean((L > 0.65) & (C < 0.03))),
        "_hist": p,
    }
    if prev_hist is not None:
        cent = _pos_surprise_centroid(p, prev_hist)
        if cent:
            ca, cb = cent
            out.update({
                "pos_surprise_oklab_a": ca, "pos_surprise_oklab_b": cb,
                "pos_surprise_oklab_L": float(L.mean()),
                "pos_surprise_chroma_C": float(math.hypot(ca, cb)),
                "pos_surprise_hue_deg": float(math.degrees(math.atan2(cb, ca)) % 360.0),
            })
    return out


def run(verbose=True):
    global SOLAR_TERMS
    cfg = json.loads(CFG.read_text(encoding="utf-8"))
    assert cfg["metadata"]["version"] == "1.1.0"
    REGIONS = cfg["study_regions"]
    SOLAR_TERMS = cfg["solar_terms"]
    for d in (RAW_DIR, PROCESSED_DIR):
        d.mkdir(parents=True, exist_ok=True)

    jobs = [(r, t, y) for r in REGIONS for t in range(1, 25) for y in ALL_YEARS]
    resume = os.environ.get("R2_RESUME") == "1" and SCENE_CACHE.exists()

    # ---- stage 1: STAC + window geometry ---------------------------------
    scenes = []
    failed_jobs = []
    if resume:
        cached = json.loads(SCENE_CACHE.read_text(encoding="utf-8"))
        scenes = cached["scenes"]
        print(f"[R2-T01] RESUMED {len(scenes)} scenes from {SCENE_CACHE.name}; "
              f"stage1 STAC skipped", flush=True)
    else:
        print(f"[R2-T01] preparing {len(jobs)} (region,term,year) jobs, "
              f"{MAX_WORKERS} workers", flush=True)
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
            futs = {ex.submit(_prepare, r, t, y): (r["region_id"], t, y)
                    for r, t, y in jobs}
            for i, fut in enumerate(as_completed(futs), 1):
                key = futs[fut]
                try:
                    sc = fut.result()
                    if sc:
                        scenes.extend(sc)
                    else:
                        failed_jobs.append(key)
                except Exception as exc:
                    failed_jobs.append((*key, repr(exc)))
                if i % 200 == 0:
                    print(f"[R2-T01] prepared {i}/{len(jobs)} jobs, "
                          f"scenes={len(scenes)}", flush=True)
        print(f"[R2-T01] stage1 done: {len(scenes)} intersecting tile windows, "
              f"{len(failed_jobs)} jobs with no STAC date", flush=True)
        SCENE_CACHE.write_text(json.dumps({
            "n_scenes": len(scenes), "n_failed_jobs": len(failed_jobs),
            "failed_jobs": [list(map(str, x)) for x in failed_jobs[:200]],
            "scenes": scenes,
        }, ensure_ascii=False), encoding="utf-8")
    assert scenes, "no MODIS scenes prepared"

    # ---- stage 2 / 2b: QA + WorldCover fixed support (cacheable) --------
    # key = (region_id, zone_idx, tile) -> boolean array, identical window
    if resume and COMMON_CACHE.exists():
        with COMMON_CACHE.open("rb") as f:
            common, support_keys, wc_ok, wc_fail, wc_sheets = pickle.load(f)
        print(f"[R2-T01] RESUMED fixed support: {len(common)} grids from "
              f"{COMMON_CACHE.name} (QA+WorldCover skipped)", flush=True)
    else:
        common = {}
        support_keys = {}
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
            futs = {ex.submit(_qa_ok, s): i for i, s in enumerate(scenes)}
            for i, fut in enumerate(as_completed(futs), 1):
                idx = futs[fut]
                s = scenes[idx]
                key = (s["region_id"], s["zone_idx"], s["tile"])
                try:
                    ok = fut.result()
                except Exception:
                    ok = np.zeros((s["win"][3], s["win"][2]), dtype=bool)
                if key not in common:
                    common[key] = ok.copy()
                    support_keys[key] = s
                else:
                    if common[key].shape == ok.shape:
                        common[key] &= ok
                if i % 500 == 0:
                    print(f"[R2-T01] QA pass {i}/{len(scenes)}", flush=True)

        # stage 2b: WorldCover reprojection onto each MODIS window
        wc_ok = 0
        wc_fail = 0
        wc_sheets = 0
        for key, s in support_keys.items():
            col, row, w, h = s["win"]
            res = _worldcover_reproject((h, w), Affine(*s["dst_transform"]), s["crs"])
            if res is not None:
                mask, n_sheets = res
                if mask.shape == common[key].shape:
                    common[key] &= mask
                    wc_ok += 1
                    wc_sheets += n_sheets
                    continue
            wc_fail += 1
        print(f"[R2-T01] fixed support: {len(common)} (zone,tile) grids; "
              f"WorldCover reproject OK={wc_ok} degraded={wc_fail} "
              f"sheets_used={wc_sheets}", flush=True)
        with COMMON_CACHE.open("wb") as f:
            pickle.dump((common, support_keys, wc_ok, wc_fail, wc_sheets), f,
                        protocol=pickle.HIGHEST_PROTOCOL)
        print(f"[R2-T01] fixed support cache written: {COMMON_CACHE.name}", flush=True)

    # ---- stage 3: reflectance download + composite + statistics ----------
    by_rt = defaultdict(list)
    for s in scenes:
        by_rt[(s["region_id"], s["term"])].append(s)

    # A single COG file serves up to 3 subzone windows of the SAME
    # (region, term) group: 3168 scenes -> 1728 unique r-hrefs.  Read the
    # UNION window once per band and slice per subzone rather than opening the
    # same COG three times.  Measured union <= 977 px (never the 2400 px tile).
    def _href_meta(members):
        c0 = min(s["win"][0] for s in members)
        r0 = min(s["win"][1] for s in members)
        c1 = max(s["win"][0] + s["win"][2] for s in members)
        r1 = max(s["win"][1] + s["win"][3] for s in members)
        return (c0, r0, c1 - c0, r1 - r0)

    rows = []
    hists_cache = {}
    skipped_low_quality = 0
    band_read_failures = 0
    group_pool = ThreadPoolExecutor(max_workers=MAX_WORKERS)
    for ri, (rkey, slist) in enumerate(sorted(by_rt.items()), 1):
        region_id, term = rkey
        # pool valid pixels per YEAR (multi-date composite)
        by_href = defaultdict(list)
        for s in slist:
            by_href[s["hrefs"]["r"]].append(s)
        href_wins = {h: _href_meta(ms) for h, ms in by_href.items()}
        # flatten (href, band) reads into ONE bounded pool: R/G/B now concurrent
        futs = {}
        for h, ms in by_href.items():
            win = href_wins[h]
            for band in ("r", "g", "b"):
                futs[group_pool.submit(_read_band_window, ms[0]["hrefs"], band, win)] = (h, band)
        bands = {}
        for fut in as_completed(futs):
            h, band = futs[fut]
            try:
                bands[(h, band)] = fut.result()
            except Exception:
                bands[(h, band)] = None
                band_read_failures += 1
        pool_by_year = defaultdict(list)
        for h, ms in by_href.items():
            rr, gg, bb = (bands.get((h, k)) for k in ("r", "g", "b"))
            if rr is None or gg is None or bb is None:
                continue
            c0, r0, _, _ = href_wins[h]
            for s in ms:
                mask = common.get((s["region_id"], s["zone_idx"], s["tile"]))
                if mask is None:
                    continue
                col, row, w, hh = s["win"]
                sl = (slice(row - r0, row - r0 + hh),
                      slice(col - c0, col - c0 + w))
                R = rr[sl].astype(np.float64)
                G = gg[sl].astype(np.float64)
                B = bb[sl].astype(np.float64)
                if R.shape != mask.shape:
                    continue
                good = ((R > 0) & (R < 10000) & (G > 0) & (G < 10000)
                        & (B > 0) & (B < 10000))
                valid = mask & good
                if valid.sum() < 0.15 * mask.sum():
                    skipped_low_quality += 1
                    continue
                rgb = np.stack([R[valid], G[valid], B[valid]], axis=-1) / 10000.0
                pool_by_year[s["year"]].append(rgb)
        for period in PERIOD_BINS:
            pools = [np.concatenate(v) for y, v in pool_by_year.items()
                     if y in PERIOD_YEARS[period] and v]
            if not pools:
                rows.append({
                    "region_id": region_id, "mask_type": "strict_natural",
                    "period_bin": period, "solar_term_index": term,
                    "solar_term_code": f"ST{term:02d}",
                    "solar_lon_center_deg": float(SOLAR_TERMS[term - 1]["lon_start_deg"]) + 7.5,
                    "n_valid_pixel_obs": 0, "n_dates_composited": 0,
                })
                continue
            arr = np.concatenate(pools, axis=0)
            st = _summarise(arr)
            hists_cache[(region_id, period, term)] = st.pop("_hist", None)
            st.update({
                "region_id": region_id, "mask_type": "strict_natural",
                "period_bin": period, "solar_term_index": term,
                "solar_term_code": f"ST{term:02d}",
                "solar_lon_center_deg": float(SOLAR_TERMS[term - 1]["lon_start_deg"]) + 7.5,
                "n_dates_composited": len(pools),
            })
            rows.append(st)
        if ri % 6 == 0:
            print(f"[R2-T01] stats {ri}/{len(by_rt)} region-term groups "
                  f"(band_read_failures={band_read_failures}, "
                  f"low_quality_skipped={skipped_low_quality})", flush=True)

    group_pool.shutdown(wait=True)
    df = pd.DataFrame(rows)
    # ---- derivative / positive-surprise columns (per region x period) ----
    deriv_cols = ["greenness_index", "delta_greenness_fwd", "d_greenness_dt",
                  "greenup_velocity", "senescence_velocity",
                  "pos_surprise_oklab_L", "pos_surprise_oklab_a",
                  "pos_surprise_oklab_b", "pos_surprise_chroma_C",
                  "pos_surprise_hue_deg", "temporal_delta_oklab_de"]
    for c in deriv_cols:
        if c not in df.columns:
            df[c] = np.nan
    df["greenness_index"] = -df["mean_oklab_a"]
    for (rid, pb), g in df.groupby(["region_id", "period_bin"]):
        g = g.sort_values("solar_term_index")
        idx = g.index
        G = df.loc[idx, "greenness_index"].to_numpy(dtype=float)
        prev = np.roll(G, 1)
        nxt = np.roll(G, -1)
        d_fwd = G - prev
        d_ctr = (nxt - prev) / 2.0
        df.loc[idx, "delta_greenness_fwd"] = d_fwd
        df.loc[idx, "d_greenness_dt"] = d_ctr
        df.loc[idx, "greenup_velocity"] = np.maximum(0.0, d_fwd)
        df.loc[idx, "senescence_velocity"] = np.maximum(0.0, -d_fwd)
        # positive-increment surprise centroid from consecutive (a,b) histograms
        hists = []
        for i in idx:
            h = hists_cache.get((rid, pb, int(df.loc[i, "solar_term_index"])))
            hists.append(h)
        for j, i in enumerate(idx):
            p_prev = hists[j - 1] if j > 0 else hists[-1]
            if p_prev is None or hists[j] is None:
                continue
            cent = _pos_surprise_centroid(hists[j], p_prev)
            if cent:
                ca, cb = cent
                df.loc[i, "pos_surprise_oklab_a"] = ca
                df.loc[i, "pos_surprise_oklab_b"] = cb
                df.loc[i, "pos_surprise_oklab_L"] = df.loc[i, "mean_oklab_L"]
                df.loc[i, "pos_surprise_chroma_C"] = math.hypot(ca, cb)
                df.loc[i, "pos_surprise_hue_deg"] = math.degrees(math.atan2(cb, ca)) % 360.0
                df.loc[i, "kl_surprise_bits"] = _kl_bits(hists[j], p_prev)
                # v1 legacy columns: same R2 positive-increment centroid
                # (replaces the R1 top-5% pixel definition, documented in manifest)
                df.loc[i, "surprise_centroid_oklab_L"] = df.loc[i, "mean_oklab_L"]
                df.loc[i, "surprise_centroid_oklab_a"] = ca
                df.loc[i, "surprise_centroid_oklab_b"] = cb
                df.loc[i, "surprise_centroid_oklch_C"] = math.hypot(ca, cb)
                df.loc[i, "surprise_centroid_oklch_h_deg"] = math.degrees(math.atan2(cb, ca)) % 360.0
        # temporal OKLab delta
        L = df.loc[idx, "mean_oklab_L"].to_numpy(float)
        a = df.loc[idx, "mean_oklab_a"].to_numpy(float)
        b = df.loc[idx, "mean_oklab_b"].to_numpy(float)
        de = np.sqrt((L - np.roll(L, 1)) ** 2 + (a - np.roll(a, 1)) ** 2
                     + (b - np.roll(b, 1)) ** 2)
        df.loc[idx, "temporal_delta_oklab_de"] = de

    # column order: v1 core columns first, then R2 additions
    core = ["region_id", "mask_type", "period_bin", "solar_term_index",
            "solar_term_code", "solar_lon_center_deg", "n_valid_pixel_obs",
            "snow_fraction", "mean_refl_r", "mean_refl_g", "mean_refl_b",
            "mean_oklab_L", "mean_oklab_a", "mean_oklab_b", "mean_oklch_C",
            "mean_oklch_h_deg", "mean_cielab_L", "mean_cielab_a", "mean_cielab_b",
            "spatial_chroma_p95", "spatial_entropy_bits", "temporal_delta_oklab_de",
            "kl_surprise_bits", "surprise_centroid_oklab_L", "surprise_centroid_oklab_a",
            "surprise_centroid_oklab_b", "surprise_centroid_oklch_C",
            "surprise_centroid_oklch_h_deg"]
    extra = ["greenness_index", "delta_greenness_fwd", "d_greenness_dt",
             "greenup_velocity", "senescence_velocity",
             "pos_surprise_oklab_L", "pos_surprise_oklab_a", "pos_surprise_oklab_b",
             "pos_surprise_chroma_C", "pos_surprise_hue_deg",
             "snow_white_pixel_share", "n_dates_composited"]
    for c in core:
        if c not in df.columns:
            df[c] = np.nan
    # legacy surprise-centroid columns are superseded by pos_surprise_*; keep NaN
    df = df[core + extra]
    df.to_csv(OUT_CSV, index=False, float_format="%.8f")

    manifest = {
        "ticket": "WB-R2-T01",
        "source": "MODIS MCD43A4 v061 via Planetary Computer STAC REST + SAS token",
        "invariants": cfg["sampling_invariants_v2"],
        "n_region_term_year_jobs": len(jobs),
        "n_intersecting_tile_windows": len(scenes),
        "n_jobs_without_stac_date": len(failed_jobs),
        "n_fixed_support_grids": len(common),
        "worldcover_reproject_ok": wc_ok,
        "worldcover_reproject_degraded": wc_fail,
        "worldcover_sheets_used": wc_sheets,
        "n_low_quality_scenes_skipped": skipped_low_quality,
        "n_band_read_failures": band_read_failures,
        "era_strata": ERA_STRATA,
        "all_years": ALL_YEARS,
        "n_rows": len(df),
        "coverage_24_24": {rid: int(((df.region_id == rid) &
                            (df.period_bin == "2001_2025") &
                            (df.n_valid_pixel_obs > 0)).sum())
                           for rid in [r["region_id"] for r in REGIONS]},
        "output_sha256": hashlib.sha256(OUT_CSV.read_bytes()).hexdigest(),
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- self-tests -------------------------------------------------------
    assert len(df) == 4 * 24 * len(PERIOD_BINS), f"unexpected row count {len(df)}"
    cov = manifest["coverage_24_24"]
    assert all(v == 24 for v in cov.values()), f"24/24 coverage NOT met: {cov}"
    assert df["greenup_velocity"].dropna().ge(0).all()
    assert df["senescence_velocity"].dropna().ge(0).all()
    assert df["snow_white_pixel_share"].dropna().between(0, 1).all()

    summary = {
        "ticket": "WB-R2-T01", "output_csv": str(OUT_CSV.relative_to(ROOT)),
        "n_rows": len(df), "n_scenes": len(scenes),
        "coverage_24_24": cov,
        "worldcover_reproject_ok": wc_ok, "worldcover_degraded": wc_fail,
        "n_low_quality_scenes_skipped": skipped_low_quality,
        "n_band_read_failures": band_read_failures,
        "total_valid_pixels": int(df[df.period_bin == "2001_2025"].n_valid_pixel_obs.sum()),
        "self_test": "PASS",
    }
    if verbose:
        print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return summary


if __name__ == "__main__":
    print(json.dumps(run(verbose=True), ensure_ascii=False, indent=2))
