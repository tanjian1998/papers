#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the Phase-2 global review bundle (lightweight, upload-safe ZIP).

Includes everything a reviewer needs to audit WB-P2-T01..T04:
  repo-root .gitignore + README, FILE_CONVENTIONS, configs, docs (incl. 05),
  task books + STATUS_BOARD, ALL scripts, processed tables (v1/v2/v3),
  interim audit samples, small manifests, and ALL of results/phase2_global/.

Deliberately EXCLUDES data/raw heavy caches (94MB chinese-poetry tarball,
museum thumbnail JPEG cache, COG/pkl caches), __pycache__, .pyc, .log and
any smoke/stand-in dirs.  _PACKAGE_INVENTORY.csv carries per-file SHA256 +
CRC32; every text file is scanned for leaked credentials.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import zipfile
from datetime import datetime
from pathlib import Path

REPO = Path(r"D:/2027 色彩24节气/papers-cursor-solar-terms-chromatic-aesthetics-32d5")
PROJ = REPO / "seasonal-chromatic-aesthetics"
STAMP = datetime.now().strftime("%Y%m%d")
OUT = Path(fr"D:/2027 色彩24节气/seasonal-chromatic-aesthetics_phase2_global_bundle_{STAMP}.zip")

SECRET_RE = re.compile(
    r"(github_pat_[A-Za-z0-9_]{20,}|ghp_[A-Za-z0-9]{20,}|"
    r"gho_[A-Za-z0-9]{20,}|ghu_[A-Za-z0-9]{20,})")

INCLUDE_GLOBS = [
    (REPO, ".gitignore"),
    (REPO, "README*"),
    (PROJ, "README*"),
    (PROJ, "FILE_CONVENTIONS.md"),
    (PROJ, "configs/*.json"),
    (PROJ, "docs/*.md"),
    (PROJ, "tasks/*.md"),
    (PROJ, "scripts/**/*.py"),
    (PROJ, "data/processed/*.csv"),
    (PROJ, "data/interim/*audit*.csv"),
    (PROJ, "data/interim/*_v3.csv"),
    (PROJ, "data/interim/western_painting_artwork_level_v1.csv"),
    (PROJ, "data/raw/*manifest*.json"),
    (PROJ, "data/raw/western_painting_manifest.json"),
    (PROJ, "data/raw/chinese_poetry_phase2_v3_manifest.json"),
    (PROJ, "data/raw/wikidata_season_landscape_candidates.json"),
    (PROJ, "results/phase2_global/**/*"),
    # --- redline self-containment: the 48 locked files + their SHA baseline ---
    # Reviewers must be able to independently verify "v1/v2/phase1_* untouched"
    # without access to our local working tree.  These are small (5.9 MB total)
    # and are NOT data/raw heavy caches.
    (REPO, "_p2_remote/locked_baseline.json"),
    (PROJ, "results/phase1_mvp/**/*"),
    (PROJ, "results/phase1_r2/**/*"),
]
EXCLUDE_PARTS = {"__pycache__", "_r2_smoke", "_p2_smoke", "_p2_fig_smoke",
                 ".git", "node_modules", "western_paintings_cache"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo", ".log", ".jpg", ".jpeg", ".png.bak",
                    ".tif", ".tiff", ".pkl", ".npz", ".tar.gz"}

REQUIRED = [
    "seasonal-chromatic-aesthetics/tasks/STATUS_BOARD.md",
    "seasonal-chromatic-aesthetics/tasks/WORKBUDDY_PHASE2_TASKS.md",
    "seasonal-chromatic-aesthetics/docs/05_round2_audit_verdict_and_phase2_plan.md",
    "seasonal-chromatic-aesthetics/data/processed/cul_western_painting_seasonal_v1.csv",
    "seasonal-chromatic-aesthetics/data/processed/cul_tang_song_poetry_seasonal_colors_v3.csv",
    "seasonal-chromatic-aesthetics/data/interim/western_painting_artwork_level_v1.csv",
    "seasonal-chromatic-aesthetics/data/interim/poetry_color_audit_sample_200_v3.csv",
    "seasonal-chromatic-aesthetics/data/raw/western_painting_manifest.json",
    "_p2_remote/locked_baseline.json",
    "seasonal-chromatic-aesthetics/results/phase2_global/diagnostics/qa_phase2_global_audit_report.md",
    "seasonal-chromatic-aesthetics/results/phase2_global/tables/stat_p2_three_civ_model_competition.csv",
    "seasonal-chromatic-aesthetics/results/phase2_global/tables/stat_p2_biogeographic_specificity_matrix.csv",
    "seasonal-chromatic-aesthetics/results/phase2_global/tables/stat_p2_tang_song_physical_alpha.csv",
    "seasonal-chromatic-aesthetics/results/phase2_global/tables/stat_p2_palette_variance_decomposition.csv",
] + [f"seasonal-chromatic-aesthetics/results/phase2_global/figures/"
     f"fig_main_0{i}_{s}{suf}"
     for i, s in enumerate([
         "mean_mire_and_chromatic_surprise",
         "media_hierarchy_and_model_competition",
         "cross_civilization_winter_compensation",
         "tang_song_ecological_plasticity_vs_imprint",
         "modern_solar_term_palette_genealogy"], 1)
     for suf in (".png", ".pdf")]


def _ok(path: Path) -> bool:
    if any(part in EXCLUDE_PARTS for part in path.parts):
        return False
    n = path.name.lower()
    for s in EXCLUDE_SUFFIXES:
        if n.endswith(s):
            return False
    if "_SMOKE" in path.name or "STANDIN" in path.name.upper():
        return False
    return path.is_file()


def main():
    seen: dict[str, Path] = {}
    for base, pattern in INCLUDE_GLOBS:
        for p in base.glob(pattern):
            if not _ok(p):
                continue
            rel = p.relative_to(REPO).as_posix()
            seen.setdefault(rel, p)
    files = sorted(seen.items())
    print(f"[P2-BUNDLE] files to include: {len(files)}")

    # hard requirement check
    missing = [r for r in REQUIRED if r not in seen]
    if missing:
        print("[P2-BUNDLE] MISSING REQUIRED:")
        for m in missing:
            print("   -", m)
    assert not missing, f"{len(missing)} required deliverables missing"

    # --- redline self-verification: every one of the 48 locked files must be
    # present in the bundle AND match its recorded SHA256 prefix, so a third
    # party can re-run the same check after extracting the ZIP. ---
    base_rel = "_p2_remote/locked_baseline.json"
    if base_rel in seen:
        baseline = json.loads(seen[base_rel].read_text(encoding="utf-8"))
        redline_bad = []
        for rel, h in baseline.items():
            if rel not in seen:
                redline_bad.append(("MISSING", rel))
            elif hashlib.sha256(seen[rel].read_bytes()).hexdigest()[:12] != h:
                redline_bad.append(("SHA_MISMATCH", rel))
        print(f"[P2-BUNDLE] redline self-check: {len(baseline)} locked files, "
              f"violations={len(redline_bad)}")
        for kind, rel in redline_bad[:10]:
            print(f"   {kind}: {rel}")
        assert not redline_bad, "redline files missing/changed -- refuse to package"
    else:
        print("[P2-BUNDLE] WARNING: locked_baseline.json not in bundle")

    # credential scan on text files
    leaks = []
    for rel, p in files:
        if p.suffix.lower() in (".py", ".md", ".json", ".csv", ".txt", ".gitignore"):
            try:
                txt = p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            # Ignore the detector's OWN regex definition (not a real secret).
            for m in SECRET_RE.finditer(txt):
                ctx = txt[max(0, m.start() - 90):m.start()]
                if "SECRET_RE" in ctx or "re.compile" in ctx:
                    continue
                leaks.append((rel, m.group()[:12] + "..."))
    print(f"[P2-BUNDLE] secret scan: {'CLEAN' if not leaks else 'LEAK ' + str(leaks)}")
    assert not leaks, "credential leak detected -- refuse to package"

    rows = []
    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=6) as z:
        for rel, p in files:
            data = p.read_bytes()
            z.writestr(rel, data)
            rows.append({
                "relative_path": rel, "size_bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "crc32": f"{zipfile.crc32(data) & 0xffffffff:08x}",
            })
        inv = "_PACKAGE_INVENTORY.csv"
        import io
        sio = io.StringIO()
        w2 = csv.DictWriter(sio, fieldnames=list(rows[0].keys()))
        w2.writeheader()
        for r in rows:
            w2.writerow(r)
        z.writestr(inv, sio.getvalue())
    print(f"[P2-BUNDLE] wrote {OUT.name}  {OUT.stat().st_size} B")

    # verify
    with zipfile.ZipFile(OUT) as z:
        bad = z.testzip()
        names = z.namelist()
        mism = 0
        invrows = list(csv.DictReader(z.read("_PACKAGE_INVENTORY.csv").decode("utf-8").splitlines()))
        for r in invrows:
            if r["relative_path"] in names:
                if hashlib.sha256(z.read(r["relative_path"])).hexdigest() != r["sha256"]:
                    mism += 1
        print(f"[P2-BUNDLE] entries={len(names)} crc_bad={bad} sha_mismatch={mism}")
        print(f"[P2-BUNDLE] heavy raw images present? "
              f"{[n for n in names if 'western_paintings_cache' in n or n.endswith('.jpg')][:3]}")
        assert bad is None and mism == 0
    print("[P2-BUNDLE] VERIFY OK")
    return OUT


if __name__ == "__main__":
    main()
