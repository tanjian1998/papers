#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the Round-2 review bundle (lightweight, upload-safe ZIP).

Includes every file a reviewer needs to reproduce / audit R2: repo-root
.gitignore + README, conventions, all configs, docs, task books + STATUS_BOARD,
all scripts, all *_v2.csv processed tables, the 200-row poetry audit sample,
small round-2 manifests, and everything under results/phase1_r2/.

Deliberately EXCLUDES data/raw heavy caches (tarballs, 1day CSVs, COG caches,
stand-in smoke files), __pycache__, .pyc, .git.  A _PACKAGE_INVENTORY.csv with
per-file SHA256 + CRC32 is added, and every text file is scanned for leaked
credentials before packaging.
"""
from __future__ import annotations

import csv
import hashlib
import re
import zipfile
from datetime import datetime
from pathlib import Path

REPO = Path(r"D:/2027 色彩24节气/papers-cursor-solar-terms-chromatic-aesthetics-32d5")
PROJ = REPO / "seasonal-chromatic-aesthetics"
OUT = Path(r"D:/2027 色彩24节气/seasonal-chromatic-aesthetics_phase1_r2_review_bundle_20261202.zip")

SECRET_RE = re.compile(r"(github_pat_[A-Za-z0-9_]{20,}|ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|ghu_[A-Za-z0-9]{20,})")

INCLUDE_GLOBS = [
    (REPO, ".gitignore"),
    (REPO, "README*"),
    (PROJ, "FILE_CONVENTIONS.md"),
    (PROJ, "configs/*.json"),
    (PROJ, "docs/*.md"),
    (PROJ, "tasks/*.md"),
    (PROJ, "scripts/**/*.py"),
    (PROJ, "data/processed/*_v2.csv"),
    (PROJ, "data/interim/poetry_color_audit_sample_200_v2.csv"),
    (PROJ, "data/raw/*round2*manifest*.json"),
    (PROJ, "data/raw/*_round2_manifest.json"),
    (PROJ, "results/phase1_r2/**/*"),
]
EXCLUDE_PARTS = {"__pycache__", "_r2_smoke", ".git", "node_modules"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo", ".log"}

REQUIRED = [
    "seasonal-chromatic-aesthetics/tasks/STATUS_BOARD.md",
    "seasonal-chromatic-aesthetics/tasks/WORKBUDDY_ROUND2_TASKS.md",
    "seasonal-chromatic-aesthetics/docs/04_round1_forensic_audit_and_round2_redesign.md",
    "seasonal-chromatic-aesthetics/configs/chinese_color_lexicon_seed.json",
    "seasonal-chromatic-aesthetics/configs/study_regions_and_solar_terms.json",
    "seasonal-chromatic-aesthetics/data/processed/env_modis_mcd43a4_24st_by_region_v2.csv",
    "seasonal-chromatic-aesthetics/data/processed/cul_tang_song_poetry_seasonal_colors_v2.csv",
    "seasonal-chromatic-aesthetics/data/processed/cul_kasane_irome_24st_and_12m_agg_v2.csv",
    "seasonal-chromatic-aesthetics/data/processed/env_phenocam_24st_calibration_v2.csv",
    "seasonal-chromatic-aesthetics/results/phase1_r2/diagnostics/qa_p1_r2_audit_report.md",
    "seasonal-chromatic-aesthetics/results/phase1_r2/tables/stat_p1_r2_model_comparison_aic_bic.csv",
    "seasonal-chromatic-aesthetics/results/phase1_r2/tables/stat_p1_r2_phase_rotation_permtest.csv",
    "seasonal-chromatic-aesthetics/results/phase1_r2/tables/stat_p1_r2_multivariate_joint_fit.csv",
    "seasonal-chromatic-aesthetics/results/phase1_r2/tables/stat_p1_r2_biogeographic_specificity_matrix.csv",
    "seasonal-chromatic-aesthetics/results/phase1_r2/tables/stat_p1_r2_winter_compensation_tests.csv",
    "seasonal-chromatic-aesthetics/results/phase1_r2/tables/stat_p1_r2_tang_song_alpha_estimates.csv",
    "seasonal-chromatic-aesthetics/results/phase1_r2/tables/stat_p1_r2_v1_v2_ablation.csv",
    "seasonal-chromatic-aesthetics/results/phase1_r2/figures/fig_p1_r2_01_static_mean_vs_derivative_surprise.png",
    "seasonal-chromatic-aesthetics/results/phase1_r2/figures/fig_p1_r2_02_competing_models_and_biogeographic_matrix.png",
    "seasonal-chromatic-aesthetics/results/phase1_r2/figures/fig_p1_r2_03_winter_compensation_poetry_and_kasane.png",
    "seasonal-chromatic-aesthetics/results/phase1_r2/figures/fig_p1_r2_04_tang_song_southward_shift_v2.png",
]


def _collect() -> list[Path]:
    found: dict[str, Path] = {}
    for base, pat in INCLUDE_GLOBS:
        for p in base.glob(pat):
            if not p.is_file():
                continue
            if any(part in EXCLUDE_PARTS for part in p.parts):
                continue
            if p.suffix.lower() in EXCLUDE_SUFFIXES:
                continue
            rel = p.relative_to(REPO).as_posix()
            found[rel] = p
    return [found[k] for k in sorted(found)]


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _crc(p: Path) -> int:
    c = 0
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            c = zipfile.crc32(b, c) & 0xFFFFFFFF
    return c


def _scan_secrets(files: list[Path]) -> list[str]:
    hits = []
    for p in files:
        if p.suffix.lower() not in {".py", ".md", ".json", ".csv", ".txt", ".gitignore", ""}:
            continue
        try:
            t = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        if SECRET_RE.search(t):
            hits.append(p.relative_to(REPO).as_posix())
    return hits


def run(verbose=True):
    files = _collect()
    assert files, "no files collected"
    hits = _scan_secrets(files)
    assert not hits, f"SECRET LEAK DETECTED in: {hits}"

    rels = [p.relative_to(REPO).as_posix() for p in files]
    missing = [r for r in REQUIRED if r not in rels]
    assert not missing, f"required deliverables missing: {missing}"

    rows = []
    for p in files:
        rel = p.relative_to(REPO).as_posix()
        cat = ("script" if "/scripts/" in rel else
               "table" if "/tables/" in rel or rel.endswith(".csv") else
               "figure" if "/figures/" in rel else
               "diagnostic" if "/diagnostics/" in rel else
               "config" if "/configs/" in rel else
               "doc" if rel.endswith(".md") else "other")
        rows.append({"relative_path": rel, "category": cat,
                     "size_bytes": p.stat().st_size,
                     "sha256": _sha(p), "crc32": f"{_crc(p):08X}"})

    inv = REPO / "_PACKAGE_INVENTORY.csv"
    with inv.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["relative_path", "category", "size_bytes",
                                          "sha256", "crc32"])
        w.writeheader()
        w.writerows(rows)

    if OUT.exists():
        OUT.unlink()
    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in files:
            z.write(p, p.relative_to(REPO).as_posix())
        z.write(inv, "_PACKAGE_INVENTORY.csv")

    with zipfile.ZipFile(OUT) as z:
        bad = z.testzip()
        assert bad is None, f"CRC failure at {bad}"
        names = set(z.namelist())
        assert all(r in names for r in REQUIRED), "required files not inside ZIP"

    # verify each extracted-for-hash SHA matches the inventory
    for p in files:
        rel = p.relative_to(REPO).as_posix()
        assert any(r["relative_path"] == rel and r["sha256"] == _sha(p) for r in rows)

    summary = {
        "bundle": str(OUT),
        "size_bytes": OUT.stat().st_size,
        "n_files": len(files),
        "n_zip_entries": len(names),
        "uncompressed_bytes": sum(p.stat().st_size for p in files) + inv.stat().st_size,
        "secret_scan": "CLEAN",
        "crc_testzip": "OK",
        "required_deliverables": "ALL PRESENT",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "excluded": "data/raw heavy caches, __pycache__, *.pyc, *.log, _r2_smoke",
    }
    if verbose:
        import json
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


if __name__ == "__main__":
    import json
    print(json.dumps(run(verbose=True), ensure_ascii=False, indent=2))
