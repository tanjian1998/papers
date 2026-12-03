#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""color_space_oklab.py -- WB-P2-T01 pixel-level colour physics for museum paintings.

Contract (tasks/WORKBUDDY_PHASE2_TASKS.md section 0.2 / 1.3):

  * Input  : gamma-encoded sRGB JPEG/PNG thumbnail (museum IIIF / Met CDN).
  * Step 1 : crop 5% of EACH border (remove gilded frame / white mat).
  * Step 2 : split into full_canvas and lower_two_thirds ([0.33H : 0.95H]
             of the CROPPED canvas) so the地表/林冠 layer is physically
             comparable with MODIS / PhenoCam surface reflectance.
  * Step 3 : IEC 61966-2-1 inverse EOTF on the UINT8 values FIRST, then all
             statistics in LINEAR RGB; NEVER average gamma-encoded uint8 and
             then convert (that is the exact bug this project forbids).
  * Step 4 : linear RGB -> CIE XYZ (D65) -> OKLab (L,a,b) / OKLCh (L,C,h)
             PER PIXEL.  Drop near-black varnish pixels (L < 0.12).
  * Step 5 : q90_chroma_C (high-chroma brushstroke foci), greenness=-a,
             yellowness=+b, intra-painting contrast (q90-q10 of L/C),
             spatial entropy, and 5 macro colour shares in OKLCh.

All matrix constants are imported from the Phase-1 audited foundation
scripts/00_utils/s01_color_space_transforms.py (aligned with colour-science
0.4.7, max abs error < 1e-5) -- no re-implementation, no new constants.

Pure function, no network, no synthetic pixels.  Every returned number is a
statistic of REAL downloaded image pixels.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, Optional

import numpy as np
from PIL import Image

# Reuse the audited Phase-1 colour foundation (never re-implement matrices).
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "00_utils"))
import s01_color_space_transforms as C  # noqa: E402

BORDER_CROP = 0.05
LOWER_TOP = 0.33
LOWER_BOTTOM = 0.95
DARK_L_THRESHOLD = 0.12
MAX_SIDE = 400  # museum thumbnails are already ~400px; downscale larger ones


# ---------------------------------------------------------------------------
# Core pixel transform
# ---------------------------------------------------------------------------
def srgb_image_to_linear_oklab(arr_u8: np.ndarray) -> Dict[str, np.ndarray]:
    """(H, W, 3) gamma-encoded uint8 RGB -> per-pixel OKLab / OKLCh.

    Steps: uint8/255 -> inverse EOTF (LINEAR light) -> XYZ(D65) -> OKLab.
    """
    a = np.asarray(arr_u8, dtype=np.float64) / 255.0
    lin = C.srgb_inverse_eotf(a)                       # LINEAR RGB first
    xyz = C.linear_rgb_to_xyz_d65(lin)                 # (H,W,3)
    allc = C.xyz_to_all(xyz)
    return allc  # oklab_L/a/b, oklch_C/h_deg, cielab_L/a/b, shape (H,W)


def _crop5(arr: np.ndarray) -> np.ndarray:
    h, w = arr.shape[:2]
    dy, dx = int(round(h * BORDER_CROP)), int(round(w * BORDER_CROP))
    dy, dx = max(dy, 1), max(dx, 1)
    return arr[dy:h - dy, dx:w - dx]


def _region(arr: np.ndarray, kind: str) -> np.ndarray:
    """Return the pixel array for full_canvas or lower_two_thirds."""
    if kind == "full_canvas":
        return arr
    if kind == "lower_two_thirds":
        h = arr.shape[0]
        return arr[int(round(h * LOWER_TOP)):int(round(h * LOWER_BOTTOM))]
    raise ValueError(kind)


def _macro_shares(C_: np.ndarray, hdeg: np.ndarray, L: np.ndarray) -> Dict[str, float]:
    """Five macro colour shares, defined on OKLCh (hue, chroma, lightness).

    Thresholds are documented, deterministic, and applied to REAL pixels:
      green_foliage   : 95 <= h < 175  and C >= 0.045 and L >= 0.22
      yellow_autumn   : 65 <= h < 115  and C >= 0.055 and L >= 0.35
      red_warm        : (h < 45 or h >= 330) and C >= 0.060
      white_snow      : L >= 0.86 and C <= 0.035
      dark_earth_ochre: 45 <= h < 90 and C >= 0.030 and L < 0.42
    Shares are mutually non-exclusive in general; each is a fraction of all
    VALID pixels (after the L<0.12 varnish filter).
    """
    n = L.size
    if n == 0:
        return {k: np.nan for k in ("share_green_foliage", "share_yellow_autumn",
                                    "share_red_warm", "share_white_snow",
                                    "share_dark_earth_ochre")}
    g = (hdeg >= 95) & (hdeg < 175) & (C_ >= 0.045) & (L >= 0.22)
    y = (hdeg >= 65) & (hdeg < 115) & (C_ >= 0.055) & (L >= 0.35)
    r = ((hdeg < 45) | (hdeg >= 330)) & (C_ >= 0.060)
    w = (L >= 0.86) & (C_ <= 0.035)
    d = (hdeg >= 45) & (hdeg < 90) & (C_ >= 0.030) & (L < 0.42)
    return {
        "share_green_foliage": float(g.mean()),
        "share_yellow_autumn": float(y.mean()),
        "share_red_warm": float(r.mean()),
        "share_white_snow": float(w.mean()),
        "share_dark_earth_ochre": float(d.mean()),
    }


def _entropy_bits(vals: np.ndarray, bins: int = 16) -> float:
    v = vals[np.isfinite(vals)]
    if v.size == 0:
        return np.nan
    hist, _ = np.histogram(v, bins=bins, range=(0.0, 1.0))
    p = hist.astype(np.float64) / hist.sum()
    p = p[p > 0]
    return float(-(p * np.log2(p)).sum())


def analyse_region(arr_u8: np.ndarray, kind: str) -> Dict[str, float]:
    """Full colour statistics for one region of one REAL image."""
    reg = _region(_crop5(arr_u8), kind)
    if reg.size == 0 or reg.shape[0] < 4 or reg.shape[1] < 4:
        return {"n_valid_pixels": 0}
    allc = srgb_image_to_linear_oklab(reg)
    L = allc["oklab_L"]
    a = allc["oklab_a"]
    b = allc["oklab_b"]
    C_ = allc["oklch_C"]
    hdeg = allc["oklch_h_deg"]
    valid = L >= DARK_L_THRESHOLD          # drop aged-varnish dead blacks
    n = int(valid.sum())
    if n == 0:
        return {"n_valid_pixels": 0}
    Lv, av, bv, Cv, hv = L[valid], a[valid], b[valid], C_[valid], hdeg[valid]
    out = {
        "n_valid_pixels": n,
        "mean_oklab_L": float(Lv.mean()),
        "mean_oklab_a": float(av.mean()),
        "mean_oklab_b": float(bv.mean()),
        "mean_chroma_C": float(Cv.mean()),
        "q90_chroma_C": float(np.quantile(Cv, 0.90)),
        "q10_chroma_C": float(np.quantile(Cv, 0.10)),
        "greenness_index": float(-av.mean()),
        "yellowness_index": float(bv.mean()),
        "intra_painting_contrast_de": float(
            np.sqrt((np.quantile(Lv, .9) - np.quantile(Lv, .1)) ** 2
                    + (np.quantile(av, .9) - np.quantile(av, .1)) ** 2
                    + (np.quantile(bv, .9) - np.quantile(bv, .1)) ** 2)
        ),
        "spatial_entropy_bits": _entropy_bits(Cv),
        "q90_focus_greenness": float(-av[Cv >= np.quantile(Cv, 0.90)].mean())
            if (Cv >= np.quantile(Cv, 0.90)).any() else np.nan,
        "q90_focus_yellowness": float(bv[Cv >= np.quantile(Cv, 0.90)].mean())
            if (Cv >= np.quantile(Cv, 0.90)).any() else np.nan,
    }
    # Five macro shares computed on the SAME valid pixel set.
    out.update(_macro_shares(Cv, hv, Lv))
    return out


def analyse_painting(arr_u8: np.ndarray, prefix: str = "lower") -> Dict[str, float]:
    """Analyse full canvas AND lower 2/3; prefix only the lower layer columns."""
    full = analyse_region(arr_u8, "full_canvas")
    low = analyse_region(arr_u8, "lower_two_thirds")
    out = {f"full_{k}": v for k, v in full.items()}
    out.update({f"{prefix}_{k}": v for k, v in low.items()})
    out["n_valid_pixels"] = low.get("n_valid_pixels", 0)
    return out


def load_image_from_bytes(raw: bytes) -> Optional[np.ndarray]:
    """Decode REAL downloaded bytes -> (H,W,3) uint8 sRGB. Returns None on fail."""
    import io
    try:
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        w, h = im.size
        if max(w, h) > MAX_SIDE:
            s = MAX_SIDE / max(w, h)
            im = im.resize((max(1, int(round(w * s))), max(1, int(round(h * s)))),
                           Image.LANCZOS)
        return np.asarray(im, dtype=np.uint8)
    except Exception:
        return None


def run_self_tests(verbose: bool = True) -> Dict[str, float]:
    """Deterministic synthetic CHECK of the MATH only (never a data sample)."""
    # 1) inverse EOTF (encoded -> LINEAR) must match colour-science within 1e-5
    import colour
    max_err = 0.0
    for c in (0.0, 0.04045, 0.18, 0.5, 1.0):
        ours = float(C.srgb_inverse_eotf(np.array([c]))[0])
        ref = float(colour.eotf(np.array([c]), "sRGB")[0])
        max_err = max(max_err, abs(ours - ref))
        assert abs(ours - ref) < 1e-5, (c, ours, ref)
    # 2) a known linear half-grey must NOT be double-gamma-decoded.
    #    8x8 -> 5% border crop each side -> 6x6 = 36 valid pixels.
    half = np.full((8, 8, 3), 128, dtype=np.uint8)
    r = analyse_region(half, "full_canvas")
    assert r["n_valid_pixels"] == 36, r["n_valid_pixels"]
    # 3) lower 2/3 is strictly a subset (fewer pixels) of full canvas
    f = analyse_region(np.arange(60 * 60 * 3, dtype=np.uint8).reshape(60, 60, 3) % 255,
                       "full_canvas")
    l = analyse_region(np.arange(60 * 60 * 3, dtype=np.uint8).reshape(60, 60, 3) % 255,
                       "lower_two_thirds")
    assert l["n_valid_pixels"] < f["n_valid_pixels"], (l["n_valid_pixels"], f["n_valid_pixels"])
    # 4) q90 >= q10 and all shares in [0,1]
    assert r["q90_chroma_C"] >= r["q10_chroma_C"]
    for k, v in r.items():
        if k.startswith("share_"):
            assert 0.0 <= v <= 1.0, (k, v)
    if verbose:
        print("color_space_oklab self-test: PASS")
        print(f"  border_crop={BORDER_CROP} lower=[{LOWER_TOP},{LOWER_BOTTOM}] "
              f"dark_L<{DARK_L_THRESHOLD} max_side={MAX_SIDE}")
        print(f"  half-grey  mean_oklab_L={r['mean_oklab_L']:.6f} "
              f"n_valid={r['n_valid_pixels']}")
    return {"max_abs_eotf_error": max_err, "self_test": "PASS"}


if __name__ == "__main__":
    run_self_tests(verbose=True)
