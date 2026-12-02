#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""s01_color_space_transforms.py -- WB-T01 / M1.1 colorimetric foundation.

Two strictly separated input channels (FILE_CONVENTIONS.md section 3):

  Channel A  linear_reflectance_to_oklab_cielab(r_lin, g_lin, b_lin)
             Input = LINEAR physical surface reflectance in [0, 1]
             (MODIS MCD43A4 NBAR Band1/4/3 after the 0.0001 scale factor).
             NO inverse-gamma / EOTF is applied: reflectance is a linear
             radiometric quantity, not gamma-encoded sRGB.  It is mapped
             directly with the linear sRGB/Rec.709 (D65) primaries to CIE XYZ.

  Channel B  srgb_hex_to_oklab_cielab(hex_str)
             Input = gamma-encoded sRGB (traditional dye cards, paintings).
             Standard IEC 61966-2-1 inverse EOTF first, then the SAME
             XYZ -> OKLab / OKLCh / CIELAB pipeline.

All matrix constants are aligned with colour-science 0.4.7 so that the
self-test compares against the official library implementation with a
max-abs error < 1e-5.  The 4-decimal sRGB matrix is used deliberately:
it is exactly RGB_COLOURSPACES['sRGB'].matrix_RGB_to_XYZ in that library,
which makes the whole chain bit-comparable.  A higher-precision Rec.709
matrix is also provided for exposure/spectral sensitivity tests.

Global seed: SEED = 20261202.
"""
from __future__ import annotations

from typing import Dict, Iterable, Union

import numpy as np

SEED = 20261202

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
# colour-science 0.4.7 RGB_COLOURSPACES['sRGB'].matrix_RGB_to_XYZ (D65, 2 deg)
MATRIX_RGB_TO_XYZ_D65 = np.array(
    [
        [0.4124, 0.3576, 0.1805],
        [0.2126, 0.7152, 0.0722],
        [0.0193, 0.1192, 0.9505],
    ],
    dtype=np.float64,
)

# High-precision Rec.709 / sRGB linear primaries (sensitivity runs only).
MATRIX_RGB_TO_XYZ_D65_PRECISE = np.array(
    [
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ],
    dtype=np.float64,
)

# colour-science 0.4.7 colour.models.oklab (Ottosson 2020 fit)
MATRIX_1_XYZ_TO_LMS = np.array(
    [
        [0.8189330101, 0.3618667424, -0.1288597137],
        [0.0329845436, 0.9293118715, 0.0361456387],
        [0.0482003018, 0.2643662691, 0.6338517070],
    ],
    dtype=np.float64,
)
MATRIX_2_LMS_TO_LAB = np.array(
    [
        [0.2104542553, 0.7936177850, -0.0040720468],
        [1.9779984951, -2.4285922050, 0.4505937099],
        [0.0259040371, 0.7827717662, -0.8086757660],
    ],
    dtype=np.float64,
)

# D65 whitepoint XYZ from xy = (0.3127, 0.329): colour.xy_to_XYZ(...)
D65_WHITE_XYZ = np.array([0.95045593, 1.0, 1.08905775], dtype=np.float64)
D65_WHITE_XY = np.array([0.3127, 0.329], dtype=np.float64)

_CIE_DELTA = 6.0 / 29.0
_CIE_EPS = _CIE_DELTA ** 3
_CIE_DENOM = 3.0 * _CIE_DELTA ** 2


# ---------------------------------------------------------------------------
# Core transforms
# ---------------------------------------------------------------------------
def linear_rgb_to_xyz_d65(rgb_lin, matrix: np.ndarray | None = None) -> np.ndarray:
    """Linear (gamma-free) RGB -> CIE XYZ (D65). Accepts (3,) or (N, 3)."""
    rgb = np.asarray(rgb_lin, dtype=np.float64)
    mat = MATRIX_RGB_TO_XYZ_D65 if matrix is None else np.asarray(matrix, dtype=np.float64)
    return rgb @ mat.T


def srgb_inverse_eotf(encoded: Union[float, np.ndarray]) -> np.ndarray:
    """IEC 61966-2-1 sRGB inverse EOTF: gamma-encoded -> linear light."""
    c = np.asarray(encoded, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def srgb_forward_eotf(linear: Union[float, np.ndarray]) -> np.ndarray:
    """IEC 61966-2-1 sRGB forward EOTF: linear light -> gamma-encoded."""
    c = np.asarray(linear, dtype=np.float64)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1.0 / 2.4) - 0.055)


def xyz_to_oklab(xyz) -> np.ndarray:
    """CIE XYZ (D65) -> OKLab (L, a, b), shape (..., 3)."""
    arr = np.asarray(xyz, dtype=np.float64)
    lms = arr @ MATRIX_1_XYZ_TO_LMS.T
    # Signed cube root matches colour.algebra.spow(x, 1/3) for negative LMS.
    lms_cbrt = np.cbrt(lms)
    return lms_cbrt @ MATRIX_2_LMS_TO_LAB.T


def xyz_to_cielab(xyz) -> np.ndarray:
    """CIE XYZ (D65, 2 deg) -> CIELAB (L*, a*, b*), shape (..., 3)."""
    arr = np.asarray(xyz, dtype=np.float64)
    t = arr / D65_WHITE_XYZ
    f = np.where(t > _CIE_EPS, np.cbrt(t), t / _CIE_DENOM + 4.0 / 29.0)
    L = 116.0 * f[..., 1] - 16.0
    a = 500.0 * (f[..., 0] - f[..., 1])
    b = 200.0 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], axis=-1)


def oklab_to_oklch(lab) -> np.ndarray:
    """OKLab -> OKLCh (L, C, h_deg in [0, 360)), shape (..., 3)."""
    arr = np.asarray(lab, dtype=np.float64)
    L, a, b = arr[..., 0], arr[..., 1], arr[..., 2]
    C = np.hypot(a, b)
    h = np.degrees(np.arctan2(b, a)) % 360.0
    return np.stack([L, C, h], axis=-1)


def xyz_to_all(xyz) -> Dict[str, np.ndarray]:
    """Vectorised summary of one or many XYZ values (for downstream tickets)."""
    arr = np.asarray(xyz, dtype=np.float64)
    oklab = xyz_to_oklab(arr)
    oklch = oklab_to_oklch(oklab)
    cielab = xyz_to_cielab(arr)
    return {
        "oklab_L": oklab[..., 0],
        "oklab_a": oklab[..., 1],
        "oklab_b": oklab[..., 2],
        "oklch_C": oklch[..., 1],
        "oklch_h_deg": oklch[..., 2],
        "cielab_L": cielab[..., 0],
        "cielab_a": cielab[..., 1],
        "cielab_b": cielab[..., 2],
    }


def _scalar_summary(xyz: np.ndarray) -> Dict[str, float]:
    packed = xyz_to_all(np.asarray(xyz, dtype=np.float64).reshape(1, 3))
    return {k: float(np.asarray(v).reshape(-1)[0]) for k, v in packed.items()}


# ---------------------------------------------------------------------------
# Public dual-channel interfaces (required by WB-T01)
# ---------------------------------------------------------------------------
def linear_reflectance_to_oklab_cielab(
    r_lin: float, g_lin: float, b_lin: float, exposure_scale: float = 1.0
) -> Dict[str, float]:
    """Channel A: LINEAR surface reflectance -> OKLab / OKLCh / CIELAB.

    Parameters
    ----------
    r_lin, g_lin, b_lin : float
        Linear reflectance in [0, 1] (MODIS Band1 Red / Band4 Green / Band3
        Blue after multiplying by the 0.0001 scale factor).
    exposure_scale : float
        Multiplicative white-balance / P99 adaptation factor. Applied to the
        LINEAR reflectance BEFORE the XYZ matrix; never gamma-corrected.

    Returns
    -------
    dict with oklab_L/a/b, oklch_C/h_deg, cielab_L/a/b.
    """
    rgb = np.array([r_lin, g_lin, b_lin], dtype=np.float64) * float(exposure_scale)
    xyz = linear_rgb_to_xyz_d65(rgb)
    return _scalar_summary(xyz)


def srgb_hex_to_oklab_cielab(hex_str: str) -> Dict[str, float]:
    """Channel B: gamma-encoded sRGB HEX -> OKLab / OKLCh / CIELAB."""
    s = str(hex_str).strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) != 6:
        raise ValueError(f"invalid sRGB hex: {hex_str!r}")
    encoded = np.array([int(s[i : i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float64)
    linear = srgb_inverse_eotf(encoded)
    xyz = linear_rgb_to_xyz_d65(linear)
    return _scalar_summary(xyz)


# ---------------------------------------------------------------------------
# Vectorised helpers used by WB-T02 / WB-T03 / WB-T05
# ---------------------------------------------------------------------------
def linear_reflectance_array_to_oklab(
    rgb_array, exposure_scale: float = 1.0
) -> Dict[str, np.ndarray]:
    """(N, 3) linear reflectance -> arrays of OKLab/OKLCh/CIELAB values."""
    xyz = linear_rgb_to_xyz_d65(np.asarray(rgb_array, dtype=np.float64) * float(exposure_scale))
    return xyz_to_all(xyz)


def srgb_hex_array_to_oklab(hex_iterable: Iterable[str]) -> Dict[str, np.ndarray]:
    """Iterable of sRGB HEX strings -> arrays of OKLab/OKLCh/CIELAB values."""
    rows = []
    for hex_str in hex_iterable:
        s = str(hex_str).strip().lstrip("#")
        if len(s) == 3:
            s = "".join(ch * 2 for ch in s)
        rows.append([int(s[i : i + 2], 16) / 255.0 for i in (0, 2, 4)])
    encoded = np.asarray(rows, dtype=np.float64)
    xyz = linear_rgb_to_xyz_d65(srgb_inverse_eotf(encoded))
    return xyz_to_all(xyz)


def oklab_delta_e(lab_a, lab_b) -> float:
    """Euclidean OKLab distance (used for pair_contrast_oklab_de)."""
    a = np.asarray(lab_a, dtype=np.float64)
    b = np.asarray(lab_b, dtype=np.float64)
    return float(np.linalg.norm(a - b))


# ---------------------------------------------------------------------------
# Self-test (WB-T01 assertion gate)
# ---------------------------------------------------------------------------
def _colour_reference_xyz_from_hex(hex_str: str) -> np.ndarray:
    import colour

    s = hex_str.lstrip("#")
    encoded = np.array([int(s[i : i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=float)
    return np.asarray(colour.sRGB_to_XYZ(encoded), dtype=float)


def _colour_reference_from_xyz(xyz: np.ndarray) -> Dict[str, float]:
    import colour

    oklab = np.asarray(colour.XYZ_to_Oklab(xyz), dtype=float)
    oklch = np.asarray(colour.Oklab_to_Oklch(oklab), dtype=float)
    cielab = np.asarray(colour.XYZ_to_Lab(xyz, illuminant=D65_WHITE_XY), dtype=float)
    return {
        "oklab_L": float(oklab[0]),
        "oklab_a": float(oklab[1]),
        "oklab_b": float(oklab[2]),
        "oklch_C": float(oklch[1]),
        "oklch_h_deg": float(oklch[2] % 360.0),
        "cielab_L": float(cielab[0]),
        "cielab_a": float(cielab[1]),
        "cielab_b": float(cielab[2]),
    }


def run_self_tests(verbose: bool = True) -> Dict[str, float]:
    """Assert OKLab / OKLCh / CIELAB agree with colour-science 0.4.7 (< 1e-5).

    Cases required by WB-T01: pure white #FFFFFF, standard red #FF0000,
    and neutral grey linear reflectance (0.18, 0.18, 0.18).
    """
    tol = 1e-5
    cases = [
        ("white_hex_FFFFFF", srgb_hex_to_oklab_cielab("#FFFFFF"),
         _colour_reference_xyz_from_hex("#FFFFFF")),
        ("red_hex_FF0000", srgb_hex_to_oklab_cielab("#FF0000"),
         _colour_reference_xyz_from_hex("#FF0000")),
        ("grey_linear_018", linear_reflectance_to_oklab_cielab(0.18, 0.18, 0.18),
         linear_rgb_to_xyz_d65(np.array([0.18, 0.18, 0.18]))),
    ]
    # Extra cases strengthen the gate without weakening the required three.
    cases.append(
        ("linear_reflectance_leaf", linear_reflectance_to_oklab_cielab(0.05, 0.12, 0.04),
         linear_rgb_to_xyz_d65(np.array([0.05, 0.12, 0.04])))
    )

    errors: Dict[str, float] = {}
    max_err = 0.0
    for name, got, xyz_ref in cases:
        ref = _colour_reference_from_xyz(np.asarray(xyz_ref, dtype=float))
        # Hue is undefined at (near-)zero chroma: compare C and a/b instead.
        for key, value in ref.items():
            if key == "oklch_h_deg" and float(ref["oklch_C"]) < 1e-8:
                continue
            err = abs(float(got[key]) - value)
            errors[f"{name}.{key}"] = err
            max_err = max(max_err, err)

    # Channel separation: linear reflectance MUST NOT be gamma-decoded.
    lin = linear_reflectance_to_oklab_cielab(0.18, 0.18, 0.18)
    gamma_wrong = _scalar_summary(
        linear_rgb_to_xyz_d65(srgb_inverse_eotf(np.array([0.18, 0.18, 0.18])))
    )
    channel_gap = abs(lin["oklab_L"] - gamma_wrong["oklab_L"])
    assert channel_gap > 0.20, (
        "linear reflectance channel appears to have been gamma-decoded: "
        f"delta L = {channel_gap:.6f}"
    )

    assert max_err < tol, f"colour-science cross-check failed: max abs error = {max_err:.3e}"
    if verbose:
        print("s01_color_space_transforms self-test")
        print(f"  cases                 : {len(cases)}")
        print(f"  max abs error vs colour-science 0.4.7 : {max_err:.3e}  (< {tol:.0e})")
        print(f"  linear-vs-gamma channel separation (dL): {channel_gap:.6f}")
        for name, got, _ in cases:
            print(f"  {name:26s} OKLab=({got['oklab_L']:.6f}, {got['oklab_a']:+.6f}, "
                  f"{got['oklab_b']:+.6f})  CIELAB L*={got['cielab_L']:.4f}")
    errors["max_abs_error"] = max_err
    errors["channel_separation_dL"] = channel_gap
    return errors


if __name__ == "__main__":
    run_self_tests(verbose=True)
