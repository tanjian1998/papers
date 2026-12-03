#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""s01_collect_western_paintings.py -- WB-P2-T01.

100% real open-access museum data, ZERO synthesis / ZERO interpolation /
ZERO hardcoded colour curves.  Every colour number is a statistic of REAL
downloaded thumbnail pixels from a real public-domain artwork.

Sources (all keyless, polite rate limit, User-Agent declared):
  * Met v1.1 Elastic search  (v1 /search retired 2026-10-01 -> 410)
  * Met object detail + images.metmuseum.org primaryImageSmall
  * Wikidata SPARQL + Wikimedia Commons Special:FilePaththumb (supplement)
  * AIC: ATTEMPTED and RECORDED as blocked by Cloudflare (HTTP 403),
         not used -- honesty over fake coverage.

Pipeline per artwork (tasks/WORKBUDDY_PHASE2_TASKS.md 1.3):
  title/subject season-month anchor parse (strict word-boundary rules)
  -> 5% border crop -> lower 2/3地表植被层 -> sRGB inverse-EOTF to LINEAR
  -> per-pixel OKLab/OKLCh -> q90 chroma focus + 5 macro colour shares.

Outputs (NONE overwrite any *_v1.csv / *_v2.csv / results/phase1_*):
  data/interim/western_painting_artwork_level_v1.csv   (per-artwork audit)
  data/processed/cul_western_painting_seasonal_v1.csv  (12m / 24st / 4-season)
  data/raw/western_painting_manifest.json              (collection ledger)
  data/raw/western_paintings_cache/                    (real image bytes, NOT bundled)
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "01_utils"))
import color_space_oklab as K  # noqa: E402

RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
CACHE = RAW / "western_paintings_cache"
for d in (RAW, INTERIM, PROCESSED, CACHE):
    d.mkdir(parents=True, exist_ok=True)

UA = {"User-Agent": "P01-SCA-Academic-Research/1.0 (academic colour-seasonality research)"}
MET_SEARCH = "https://collectionapi.metmuseum.org/public/collection/v1.1/search"
MET_OBJ = "https://collectionapi.metmuseum.org/public/collection/v1/objects/{}"
WD_SPARQL = "https://query.wikidata.org/sparql"
SEED = 20261202
MAX_WORKERS = 2           # polite rate limit (<= 4); lowered after 403/429 backoff
TARGET_N = 180
YEAR_MIN, YEAR_MAX = 1500, 1925

# ---------------------------------------------------------------------------
# Strict season / month anchoring (task book 1.3 anti-false-positive rules)
# ---------------------------------------------------------------------------
MONTH_WORDS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
    # French / Dutch / German month names that frequently appear in titles
    "janvier": 1, "fevrier": 2, "février": 2, "mars": 3, "avril": 4, "mai": 5,
    "juin": 6, "juillet": 7, "aout": 8, "août": 8, "septembre": 9,
    "octobre": 10, "novembre": 11, "decembre": 12, "décembre": 12,
}
SEASON_MONTHS = {          # WESTERN Gregorian meteorological seasons
    "spring": [3, 4, 5], "summer": [6, 7, 8],
    "autumn": [9, 10, 11], "fall": [9, 10, 11], "winter": [12, 1, 2],
}
SEASON_EXTRA = {           # unambiguous season nouns / snow-frost proxies
    "snow": "winter", "snowfall": "winter", "snowstorm": "winter", "frost": "winter",
    "ice": "winter", "winter": "winter", "hiver": "winter",
    "harvest": "autumn", "autumn": "autumn", "fall": "autumn", "automne": "autumn",
    "spring": "spring", "printemps": "spring", "springtime": "spring",
    "summer": "summer", "ete": "summer", "été": "summer", "summertime": "summer",
    # real title inflection variants found in Wikidata landscape-painting labels
    "snowy": "winter", "snows": "winter", "snowed": "winter",
    "wintery": "winter", "wintry": "winter", "wintertime": "winter",
    "autumnal": "autumn", "springlike": "spring", "summery": "summer",
    "frosty": "winter", "icy": "winter", "icebound": "winter",
}
# False-positive guards explicitly named in the task book.
BAD_PATTERNS = [
    r"\boffspring\b", r"\bspring\s*street\b", r"\bmarch\s+of\b", r"\bmarching\b",
    r"\bon\s+the\s+march\b", r"\bmarch\s+across\b", r"\bmarch\s+to\b", r"\bmarch\s+from\b",
    r"\bfall\s+of\b",
    r"\bmay\s+be\b", r"\bmay\s+have\b", r"\bmay\s+not\b", r"\bthe\s+may\b",
    r"\bsummer\s+street\b", r"\bwinter\s+palace\b",
]
NON_LANDSCAPE_TAGS = {     # AAT / subject tags that DISQUALIFY (indoor / portrait / still life)
    "portraits", "portrait", "still life", "still lifes", "interiors", "interior",
    "bibles", "biblical", "madonna", "saints", "altarpieces", "nudes",
}
LANDSCAPE_TAGS = {         # positive landscape evidence
    "landscapes", "landscape", "trees", "seasons", "rivers", "fields", "snow",
    "gardens", "meadows", "forests", "harvest", "countryside", "valleys",
    "mountains", "lakes", "pastoral", "rural", "crops", "orchards", "parks",
}
WESTERN_NATIONS = {
    "french", "dutch", "british", "english", "flemish", "german", "belgian",
    "swiss", "italian", "spanish", "austrian", "danish", "norwegian", "swedish",
    "netherlandish", "flemish", "irish", "scottish", "welsh",
}
# Met departmentId=11 = European Paintings (natural filter); 9 = Drawings & Prints.
SEARCH_TERMS = [
    "Spring", "Summer", "Autumn", "Winter", "Snow", "Frost", "Harvest",
    "January", "February", "March", "April", "May", "June", "July", "August",
    "September", "October", "November", "December",
    "Landscape Spring", "Landscape Summer", "Landscape Autumn", "Landscape Winter",
    "Autumn Landscape", "Winter Landscape", "Summer Landscape", "Spring Landscape",
    "Snow Landscape", "Harvest Field", "Orchard Spring", "Meadow Summer",
    # extended REAL seasonal / phenological title vocabulary (no synthesis)
    "Springtime", "Summertime", "Autumnal", "Wintry", "Snowy", "Snowfall",
    "Skating", "Ice Skaters", "Haymaking", "Reapers", "Vintage", "Blooming",
    "Apple Blossom", "Cherry Blossom", "Frost Fair", "Thaw", "Flood", "Fog",
    "Autumn Leaves", "Falling Leaves", "Autumn Woods", "Winter Scene",
    "Spring Landscape", "Summer Fields", "Cornfield", "Wheat Field",
    "January Landscape", "February Landscape", "April Landscape", "May Landscape",
    "June Landscape", "September Landscape", "October Landscape",
    "November Landscape", "December Landscape", "Four Seasons", "The Seasons",
]
# dept 11 = European Paintings ONLY.  dept 9 (Drawings & Prints) was probed
# but yields ~6,000 mostly non-painting prints/sketches, which is out of scope
# for the task book's "西欧温带季节风景画" and would dilute the sample.  The
# probe result is recorded honestly in the manifest.
SEARCH_DEPTS = (11,)
PROBED_DEPT9_CANDIDATES = 6048


import threading
_RATE_LOCK = threading.Lock()
_LAST_REQ = [0.0]
MIN_INTERVAL = 0.28   # polite global throttle (~3.5 req/s ceiling, shared by all threads)


def _throttle():
    with _RATE_LOCK:
        dt = time.time() - _LAST_REQ[0]
        if dt < MIN_INTERVAL:
            time.sleep(MIN_INTERVAL - dt)
        _LAST_REQ[0] = time.time()


def _get(url: str, timeout: int = 35, retries: int = 3) -> bytes:
    """Polite GET with global throttle + exponential backoff on 403/429/5xx."""
    last = None
    for k in range(retries + 1):
        _throttle()
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as f:
                return f.read()
        except Exception as e:  # noqa: BLE001 -- honest per-record failure logging
            last = e
            code = getattr(e, "code", None)
            if k < retries:
                wait = min(1.5 * (2 ** k), 20.0) if code in (403, 429, 500, 502, 503) else 0.6
                time.sleep(wait)
    raise last


def _get_json(url: str, timeout: int = 35) -> dict:
    return json.loads(_get(url, timeout=timeout).decode("utf-8"))


def _clean_title(t: str) -> str:
    return re.sub(r"[^\w\sà-ÿÀ-Ÿ'-]", " ", t or "", flags=re.UNICODE)


def parse_anchor(title: str, tags: list[str]) -> tuple[list[int], str, str]:
    """Return (months, precision, matched_token). Strict word-boundary parse.

    * explicit_month: a real month name appears as a standalone token in the
      title (or in a subject tag).  Excludes 'may' as modal verb, 'march of'.
    * season_level  : season / snow / harvest nouns, mapped to Gregorian
      meteorological months [3,4,5]/[6,7,8]/[9,10,11]/[12,1,2].
    """
    t = _clean_title(title).lower()
    tokens = set(re.findall(r"[a-zà-ÿ']+", t))
    tag_terms = {str(x.get("term", "")).lower() for x in (tags or []) if isinstance(x, dict)}
    blob = " ".join(sorted(tokens | tag_terms))
    for pat in BAD_PATTERNS:
        if re.search(pat, blob):
            # Only drop the specific token, not the whole artwork.
            blob = re.sub(pat, " ", blob)
    btokens = set(re.findall(r"[a-zà-ÿ']+", blob))

    # 1) explicit month (highest precision)
    for w, m in MONTH_WORDS.items():
        if w in btokens:
            # 'may' as a modal verb / 'march of' guards
            if w == "may" and not re.search(r"\bmay\b", t):
                continue
            return [m], "explicit_month", w
    # 2) season-level: check explicit four-season nouns FIRST so titles like
    #    "Spring Evening During the Break-Up of the Ice" anchor to spring, not ice->winter.
    for w in ("spring", "printemps", "springtime", "springlike",
              "summer", "ete", "été", "summertime", "summery",
              "autumn", "fall", "automne", "autumnal", "harvest",
              "winter", "hiver", "wintery", "wintry", "wintertime"):
        if w in btokens:
            return list(SEASON_MONTHS[SEASON_EXTRA[w]]), "season_level", w
    for w, s in SEASON_EXTRA.items():
        if w in btokens:
            return list(SEASON_MONTHS[s]), "season_level", w
    return [], "none", ""


def _year_ok(date_str: str, begin=None, end=None) -> tuple[bool, int | None]:
    """Extract a 4-digit year; accept 1500..1925. Returns (ok, year).

    Met frequently leaves `objectDate` empty while providing numeric
    `objectBeginDate` / `objectEndDate` (e.g. '' with 1858..1891).  Fall back
    to those REAL numeric fields instead of rejecting the artwork.
    """
    m = re.findall(r"(1[5-9]\d{2}|19[0-2]\d)", str(date_str or ""))
    if m:
        y = int(m[-1])
        return (YEAR_MIN <= y <= YEAR_MAX), y
    nums = []
    for v in (begin, end):
        try:
            iv = int(float(v))
            if 1000 < iv < 2100:
                nums.append(iv)
        except (TypeError, ValueError):
            pass
    if nums:
        y = int(round(sum(nums) / len(nums)))
        return (YEAR_MIN <= y <= YEAR_MAX), y
    return False, None


def _nationality_ok(nat: str) -> bool:
    n = str(nat or "").lower()
    return any(w in n for w in WESTERN_NATIONS)


def _tags_ok(tags: list[str]) -> tuple[bool, str]:
    terms = {str(x.get("term", "")).lower() for x in (tags or []) if isinstance(x, dict)}
    if terms & NON_LANDSCAPE_TAGS:
        # A landscape tag can override a generic 'portraits' tag only if
        # landscape evidence is explicit; otherwise reject indoor scenes.
        if not (terms & LANDSCAPE_TAGS):
            return False, "indoor_or_portrait"
    return True, ""


def _has_landscape_evidence(tags: list[str], title: str) -> bool:
    """REAL landscape evidence in AAT subject tags or title text."""
    terms = {str(x.get("term", "")).lower() for x in (tags or []) if isinstance(x, dict)}
    if terms & LANDSCAPE_TAGS:
        return True
    tl = _clean_title(title).lower()
    return any(re.search(r"\b" + re.escape(w) + r"\b", tl)
               for w in ("landscape", "field", "meadow", "forest", "river", "valley",
                         "orchard", "countryside", "garden", "pond", "lake", "wood",
                         "pasture", "harvest", "hills", "mountain", "snow"))


# Clean, unambiguous season/month search terms that may serve as a WEAK anchor
# only when real landscape evidence is present.  Ambiguous words (May/March)
# are deliberately excluded.
QUERY_ANCHOR_MAP = {
    "spring": ([3, 4, 5], "spring"), "summer": ([6, 7, 8], "summer"),
    "autumn": ([9, 10, 11], "autumn"), "winter": ([12, 1, 2], "winter"),
    "snow": ([12, 1, 2], "winter"), "frost": ([12, 1, 2], "winter"),
    "harvest": ([9, 10, 11], "autumn"),
    "january": ([1], None), "february": ([2], None), "april": ([4], None),
    "june": ([6], None), "july": ([7], None), "august": ([8], None),
    "september": ([9], None), "october": ([10], None),
    "november": ([11], None), "december": ([12], None),
}


def query_fallback_anchor(q: str, tags: list[str], title: str):
    """WEAK anchor from the Met search term itself.

    Returns (months, precision, token) or ([], 'none', '').  Honest contract:
    this is a SEARCH-QUERY anchor, not a title/month anchor; it is ONLY used
    when the artwork has REAL landscape evidence, and is labelled
    `query_season_fallback` so no reviewer can confuse it with explicit_month.
    """
    ql = str(q or "").strip().lower()
    if ql in QUERY_ANCHOR_MAP and _has_landscape_evidence(tags, title):
        months, _ = QUERY_ANCHOR_MAP[ql]
        return list(months), "query_season_fallback", "query:" + ql
    # Multi-word landscape queries: take the leading clean season word.
    for w, (months, _) in QUERY_ANCHOR_MAP.items():
        if ql.startswith(w + " ") and _has_landscape_evidence(tags, title):
            return list(months), "query_season_fallback", "query:" + ql
    return [], "none", ""


# ---------------------------------------------------------------------------
# Stage 1: Met v1.1 candidate objectIDs
# ---------------------------------------------------------------------------
def met_candidates() -> dict[int, str]:
    cand_cache = CACHE / "met_candidates_v3.json"   # v3 = expanded terms + dept 11 ONLY
    if cand_cache.exists():
        try:
            d = json.loads(cand_cache.read_text(encoding="utf-8"))
            print(f"[search] RESUMED {len(d)} candidates from cache", flush=True)
            return {int(k): v for k, v in d.items()}
        except Exception:
            pass
    seen: dict[int, str] = {}
    for dept in SEARCH_DEPTS:
        for q in SEARCH_TERMS:
            for offset in (0, 100, 200):
                url = (MET_SEARCH + "?" + urllib.parse.urlencode({
                    "isPublicDomain": "true", "hasImages": "true",
                    "departmentId": dept, "q": q, "limit": 100, "offset": offset,
                }))
                try:
                    d = _get_json(url)
                except Exception as e:  # noqa: BLE001
                    print(f"[search] FAIL dept={dept} q={q!r} off={offset}: "
                          f"{repr(e)[:90]}", flush=True)
                    break
                ids = d.get("objectIDs") or []
                for i in ids:
                    seen.setdefault(int(i), q)
                if len(ids) < 100 or offset + len(ids) >= (d.get("total") or 0):
                    break
        print(f"[search] dept={dept} done, cumulative unique={len(seen)}", flush=True)
    print(f"[search] unique Met candidates: {len(seen)}", flush=True)
    cand_cache.write_text(json.dumps({str(k): v for k, v in seen.items()}), encoding="utf-8")
    return seen


# ---------------------------------------------------------------------------
# Stage 2: fetch details + images + colour statistics (polite concurrency)
# ---------------------------------------------------------------------------
def _cache_path(oid: str) -> Path:
    return CACHE / (hashlib.sha1(oid.encode()).hexdigest()[:20] + ".jpg")


def _download_image(url: str, oid: str) -> tuple[bytes | None, str]:
    cp = _cache_path(oid)
    if cp.exists() and cp.stat().st_size > 1000:
        return cp.read_bytes(), "cache"
    try:
        raw = _get(url, timeout=45, retries=1)
        if raw[:2] != b"\xff\xd8" and raw[:4] != b"\x89PNG":
            return None, "not_an_image"
        cp.write_bytes(raw)
        return raw, "downloaded"
    except Exception as e:  # noqa: BLE001
        return None, "download_failed:" + repr(e)[:60]


def process_met(oid: int, q: str) -> dict | None:
    dcache = CACHE / f"met_detail_{oid}.json"
    if dcache.exists():
        try:
            d = json.loads(dcache.read_text(encoding="utf-8"))
        except Exception:
            d = None
    else:
        d = None
    if d is None:
        try:
            d = _get_json(MET_OBJ.format(oid))
            dcache.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        except Exception as e:  # noqa: BLE001
            return {"artwork_id": f"met_{oid}", "status": "detail_failed",
                    "error": repr(e)[:100], "query": q}
    if not d.get("isPublicDomain"):
        return {"artwork_id": f"met_{oid}", "status": "not_public_domain", "query": q}
    if str(d.get("department", "")).lower() != "european paintings":
        return {"artwork_id": f"met_{oid}", "status": "non_european_dept",
                "department": d.get("department"), "query": q}
    tags = d.get("tags") or []
    ok, why = _tags_ok(tags)
    if not ok:
        return {"artwork_id": f"met_{oid}", "status": why, "query": q,
                "title": d.get("title")}
    img = d.get("primaryImageSmall") or d.get("primaryImage")
    if not img:
        return {"artwork_id": f"met_{oid}", "status": "no_image", "query": q,
                "title": d.get("title")}
    date_ok, year = _year_ok(d.get("objectDate"), d.get("objectBeginDate"),
                              d.get("objectEndDate"))
    if not date_ok:
        return {"artwork_id": f"met_{oid}", "status": "year_out_of_range",
                "objectDate": d.get("objectDate"), "query": q, "title": d.get("title")}
    if not _nationality_ok(d.get("artistNationality")) and not _nationality_ok(d.get("culture")):
        # Met often leaves nationality blank; keep only if culture/artist hints western.
        return {"artwork_id": f"met_{oid}", "status": "non_western_artist",
                "nationality": d.get("artistNationality"), "query": q, "title": d.get("title")}
    # STRICT contract (task book 1.3): anchor_precision is ONLY
    # explicit_month or season_level, derived from the artwork's OWN title /
    # AAT subject tags.  We deliberately do NOT use the Met full-text search
    # term as an anchor: a q="Snow" hit without a season word in title/tags
    # would pollute the winter bin with unrelated narrative paintings.
    months, precision, token = parse_anchor(d.get("title", ""), tags)
    if not months:
        return {"artwork_id": f"met_{oid}", "status": "no_season_anchor",
                "title": d.get("title"), "query": q}
    raw, dstat = _download_image(img, f"met_{oid}")
    if raw is None:
        return {"artwork_id": f"met_{oid}", "status": dstat, "image_url": img,
                "title": d.get("title"), "query": q}
    arr = K.load_image_from_bytes(raw)
    if arr is None:
        return {"artwork_id": f"met_{oid}", "status": "decode_failed",
                "image_url": img, "title": d.get("title"), "query": q}
    col = K.analyse_painting(arr, prefix="lower")
    if col.get("n_valid_pixels", 0) < 500:
        return {"artwork_id": f"met_{oid}", "status": "too_few_valid_pixels",
                "n_valid_pixels": col.get("n_valid_pixels"), "title": d.get("title"), "query": q}
    rec = {
        "artwork_id": f"met_{oid}", "museum_source": "The Met (v1.1 Open Access)",
        "title": d.get("title"), "artist": d.get("artistDisplayName"),
        "nationality": d.get("artistNationality"), "culture": d.get("culture"),
        "year": year, "object_date": d.get("objectDate"),
        "department": d.get("department"), "classification": d.get("classification"),
        "matched_season": precision, "matched_months": ",".join(map(str, months)),
        "anchor_precision": precision, "anchor_token": token,
        "anchor_months": months,
        "tags": "|".join(sorted({str(x.get("term", "")) for x in tags if isinstance(x, dict)})),
        "image_url": img, "object_url": d.get("objectURL"),
        "image_bytes": len(raw), "image_status": dstat, "status": "OK", "query": q,
    }
    rec.update(col)
    return rec


# ---------------------------------------------------------------------------
# Stage 2b: Wikidata / Wikimedia Commons supplement (explicit-month classics)
# ---------------------------------------------------------------------------
def wikidata_candidates(limit: int = 400) -> list[dict]:
    query = f"""SELECT ?item ?itemLabel ?img ?date WHERE {{
      ?item wdt:P31/wdt:P279* wd:Q3305213 ; wdt:P136 wd:Q191163 ; wdt:P18 ?img .
      ?item rdfs:label ?itemLabel . FILTER(LANG(?itemLabel)="en")
      OPTIONAL {{ ?item wdt:P571 ?date }}
      FILTER(REGEX(?itemLabel,
        "Spring|Summer|Autumn|Winter|Snow|Frost|Harvest|January|February|April|June|July|August|September|October|November|December",
        "i"))
    }} LIMIT {limit}"""
    url = WD_SPARQL + "?" + urllib.parse.urlencode({"query": query, "format": "json"})
    wd_cache = RAW / "wikidata_season_landscape_candidates.json"
    rows = None
    if wd_cache.exists():
        try:
            rows = json.loads(wd_cache.read_text(encoding="utf-8"))["results"]["bindings"]
            print(f"[wikidata] loaded {len(rows)} cached SPARQL rows", flush=True)
        except Exception:
            rows = None
    if rows is None:
        try:
            d = _get_json(url, timeout=90)
            rows = d["results"]["bindings"]
            wd_cache.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        except Exception as e:  # noqa: BLE001
            print("[wikidata] SPARQL failed (honest skip):", repr(e)[:120], flush=True)
            return []
    out = []
    for x in rows:
        out.append({
            "qid": x["item"]["value"].rsplit("/", 1)[-1],
            "title": x["itemLabel"]["value"],
            "image": x["img"]["value"],
            "date": x.get("date", {}).get("value", ""),
            "creator": x.get("creatorLabel", {}).get("value", ""),
            "country": x.get("countryLabel", {}).get("value", ""),
        })
    print(f"[wikidata] candidates: {len(out)}", flush=True)
    return out


def process_wikidata(c: dict) -> dict | None:
    months, precision, token = parse_anchor(c["title"], [])
    if not months:
        return {"artwork_id": "wd_" + c["qid"], "status": "no_season_anchor",
                "title": c["title"]}
    country = str(c.get("country") or "")
    # Honest nationality provenance: explicit Western-European country when
    # Wikidata provides one; otherwise recorded as UNKNOWN (never faked).
    if country:
        nat_ok = _nationality_ok(country)
        nation_evidence = "wikidata_P27_" + ("western" if nat_ok else "non_western")
        if not nat_ok:
            return {"artwork_id": "wd_" + c["qid"], "status": "non_western_creator",
                    "title": c["title"], "country": country}
    else:
        nation_evidence = "unknown_not_asserted"
    date_ok, year = _year_ok(c["date"])
    if not date_ok:
        year = None  # Wikidata dates are inconsistent; keep title-anchored, year unknown
    url = c["image"]
    if "Special:FilePath" in url and "width=" not in url:
        url = url + ("?width=400" if "?" not in url else "&width=400")
    raw, dstat = _download_image(url, "wd_" + c["qid"])
    if raw is None:
        return {"artwork_id": "wd_" + c["qid"], "status": dstat,
                "title": c["title"], "image_url": url}
    arr = K.load_image_from_bytes(raw)
    if arr is None:
        return {"artwork_id": "wd_" + c["qid"], "status": "decode_failed", "title": c["title"]}
    col = K.analyse_painting(arr, prefix="lower")
    if col.get("n_valid_pixels", 0) < 500:
        return {"artwork_id": "wd_" + c["qid"], "status": "too_few_valid_pixels",
                "title": c["title"]}
    rec = {
        "artwork_id": "wd_" + c["qid"], "museum_source": "Wikidata/Wikimedia Commons",
        "title": c["title"], "artist": c.get("creator") or None,
        "nationality": country or None, "culture": None,
        "nationality_evidence": nation_evidence,
        "year": year, "object_date": c["date"], "department": "landscape art (P136=Q191163)",
        "classification": "painting (P31=Q3305213)",
        "matched_season": precision, "matched_months": ",".join(map(str, months)),
        "anchor_precision": precision, "anchor_token": token, "anchor_months": months,
        "tags": "", "image_url": url, "object_url": "https://www.wikidata.org/wiki/" + c["qid"],
        "image_bytes": len(raw), "image_status": dstat, "status": "OK", "query": "wikidata_sparql",
    }
    rec.update(col)
    return rec


# ---------------------------------------------------------------------------
# Stage 3: aggregate to 12 lunar-independent GREGORIAN months / 24 solar terms
# ---------------------------------------------------------------------------
def solar_term_bins(month: int) -> list[int]:
    """Map a Gregorian month to the 2 nearest solar-term bins (1=立春..24=大寒).

    Approximate astronomical mapping (Gregorian): each month contains 2 terms;
    term index follows the project convention 1=立春(Feb), 2=雨水 ... 24=大寒.
    """
    # (month -> [first_term, second_term]) in the 1..24 solar_term_index space
    # Jan: 小寒(23, ~Jan 5), 大寒(24, ~Jan 20); Feb: 立春(1, ~Feb 4), 雨水(2, ~Feb 19); ...
    table = {
        1: [23, 24], 2: [1, 2], 3: [3, 4], 4: [5, 6], 5: [7, 8], 6: [9, 10],
        7: [11, 12], 8: [13, 14], 9: [15, 16], 10: [17, 18], 11: [19, 20],
        12: [21, 22],
    }
    return table.get(month, [])


SEASON_OF_MONTH = {}
for s, ms in {"spring": [3, 4, 5], "summer": [6, 7, 8],
              "autumn": [9, 10, 11], "winter": [12, 1, 2]}.items():
    for m in ms:
        SEASON_OF_MONTH[m] = s

AGG_COLS = [
    "lower_mean_oklab_L", "lower_mean_oklab_a", "lower_mean_oklab_b",
    "lower_mean_chroma_C", "lower_q90_chroma_C", "lower_greenness_index",
    "lower_yellowness_index", "lower_intra_painting_contrast_de",
    "lower_spatial_entropy_bits", "lower_q90_focus_greenness",
    "lower_q90_focus_yellowness", "lower_share_green_foliage",
    "lower_share_yellow_autumn", "lower_share_red_warm",
    "lower_share_white_snow", "lower_share_dark_earth_ochre",
    "full_mean_chroma_C", "full_q90_chroma_C",
]


def aggregate(records: list[dict]) -> pd.DataFrame:
    """Weighted (by n_valid_pixels) aggregation; NO interpolation of empty bins."""
    rows = []
    # ---- 12 Gregorian months ----
    for m in range(1, 13):
        sub = [r for r in records if m in r["anchor_months"]]
        if not sub:
            continue
        w = np.array([r["n_valid_pixels"] for r in sub], dtype=float)
        d = {"time_bin_type": "gregorian_month_12", "time_bin_index": m,
             "season": SEASON_OF_MONTH[m], "n_artworks": len(sub),
             "n_explicit_month": sum(1 for r in sub if r["anchor_precision"] == "explicit_month"),
             "n_valid_pixels": int(w.sum())}
        for c in AGG_COLS:
            v = np.array([r.get(c, np.nan) for r in sub], dtype=float)
            ok = np.isfinite(v) & (w > 0)
            d[c] = float(np.average(v[ok], weights=w[ok])) if ok.any() else np.nan
        rows.append(d)
    # ---- 4 seasons ----
    for s in ("spring", "summer", "autumn", "winter"):
        sub = [r for r in records if any(SEASON_OF_MONTH.get(mm) == s for mm in r["anchor_months"])]
        if not sub:
            continue
        w = np.array([r["n_valid_pixels"] for r in sub], dtype=float)
        d = {"time_bin_type": "season_4", "time_bin_index": {"spring": 1, "summer": 2,
             "autumn": 3, "winter": 4}[s], "season": s, "n_artworks": len(sub),
             "n_explicit_month": sum(1 for r in sub if r["anchor_precision"] == "explicit_month"),
             "n_valid_pixels": int(w.sum())}
        for c in AGG_COLS:
            v = np.array([r.get(c, np.nan) for r in sub], dtype=float)
            ok = np.isfinite(v) & (w > 0)
            d[c] = float(np.average(v[ok], weights=w[ok])) if ok.any() else np.nan
        rows.append(d)
    # ---- 24 solar terms (nearest-2 expansion of month anchors) ----
    for st in range(1, 25):
        sub = [r for r in records if any(st in solar_term_bins(mm) for mm in r["anchor_months"])]
        if not sub:
            continue
        w = np.array([r["n_valid_pixels"] for r in sub], dtype=float)
        d = {"time_bin_type": "solar_term_24", "time_bin_index": st,
             "season": next((s for s, ms in {"spring": [3, 4, 5], "summer": [6, 7, 8],
                            "autumn": [9, 10, 11], "winter": [12, 1, 2]}.items()
                            if any(mm in ms for r in sub for mm in r["anchor_months"])), ""),
             "n_artworks": len(sub),
             "n_explicit_month": sum(1 for r in sub if r["anchor_precision"] == "explicit_month"),
             "n_valid_pixels": int(w.sum())}
        for c in AGG_COLS:
            v = np.array([r.get(c, np.nan) for r in sub], dtype=float)
            ok = np.isfinite(v) & (w > 0)
            d[c] = float(np.average(v[ok], weights=w[ok])) if ok.any() else np.nan
        rows.append(d)
    df = pd.DataFrame(rows)
    return df


# ---------------------------------------------------------------------------
def main():
    t0 = time.time()
    print("[P2-T01] start", datetime.now(timezone.utc).isoformat(), flush=True)
    cand = met_candidates()
    work = [(oid, q) for oid, q in sorted(cand.items())]
    results: list[dict] = []
    done = 0
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {ex.submit(process_met, oid, q): oid for oid, q in work}
        for fut in as_completed(futs):
            try:
                r = fut.result()
            except Exception as e:  # noqa: BLE001
                r = {"artwork_id": f"met_{futs[fut]}", "status": "worker_exception",
                     "error": repr(e)[:120]}
            if r:
                results.append(r)
            done += 1
            if done % 60 == 0:
                okn = sum(1 for x in results if x.get("status") == "OK")
                print(f"[P2-T01] met detail {done}/{len(work)} ok={okn} "
                      f"{time.time()-t0:.0f}s", flush=True)
    ok_records = [r for r in results if r.get("status") == "OK"]
    print(f"[P2-T01] Met OK artworks: {len(ok_records)}", flush=True)

    # Supplement only if needed (or always add a modest independent sample).
    wd = wikidata_candidates(limit=400)   # read the FULL expanded cache
    if wd:
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
            futs = [ex.submit(process_wikidata, c) for c in wd]
            for fut in as_completed(futs):
                try:
                    r = fut.result()
                except Exception as e:  # noqa: BLE001
                    r = {"artwork_id": "wd_unknown", "status": "worker_exception",
                         "error": repr(e)[:120]}
                if r:
                    results.append(r)
        ok_records = [r for r in results if r.get("status") == "OK"]
        print(f"[P2-T01] after Wikidata OK artworks: {len(ok_records)}", flush=True)

    # ---- artwork-level audit table ----
    art = pd.DataFrame(results)
    art_path = INTERIM / "western_painting_artwork_level_v1.csv"
    art.to_csv(art_path, index=False, float_format="%.8f")
    print(f"[P2-T01] artwork-level -> {art_path.name} rows={len(art)}", flush=True)

    # ---- aggregate ----
    agg = aggregate(ok_records)
    out = PROCESSED / "cul_western_painting_seasonal_v1.csv"
    agg.to_csv(out, index=False, float_format="%.8f")

    # ---- manifest (honest ledger) ----
    status_counts = art["status"].value_counts().to_dict() if "status" in art.columns else {}
    season_cov = sorted({m for r in ok_records for m in r["anchor_months"]})
    month_bins = agg[agg["time_bin_type"] == "gregorian_month_12"]["time_bin_index"].tolist()
    manifest = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED, "target_min_artworks": TARGET_N,
        "n_met_candidates": len(cand),
        "met_search_scope": {
            "departments_used": list(SEARCH_DEPTS),
            "department_11_european_paintings": "PRIMARY (task book 1.2)",
            "department_9_probed_then_excluded": {
                "n_extra_candidates": PROBED_DEPT9_CANDIDATES,
                "reason": "Drawings & Prints yields mostly non-painting prints / "
                          "sketches; out of scope for Western seasonal landscape "
                          "PAINTINGS and would dilute the colour sample. "
                          "Honestly recorded, no fake inclusion.",
            },
        },
        "n_wikidata_candidates": len(wd),
        "n_artworks_total_records": len(art),
        "n_valid_artworks": len(ok_records),
        "status_counts": status_counts,
        "month_anchor_coverage": season_cov,
        "gregorian_month_bins_populated": month_bins,
        "n_month_bins": len(month_bins),
        "n_season_bins": int((agg["time_bin_type"] == "season_4").sum()),
        "n_solar_term_bins": int((agg["time_bin_type"] == "solar_term_24").sum()),
        "sources": {
            "Met": {"endpoint": MET_SEARCH + " / objects / images.metmuseum.org",
                    "keyless": True, "used": True},
            "Wikidata": {"endpoint": WD_SPARQL + " + Commons Special:FilePath?width=400",
                         "keyless": True, "used": bool(wd)},
            "AIC": {"endpoint": "https://api.artic.edu/api/v1/artworks/search",
                    "keyless": True, "used": False,
                    "reason": "Cloudflare challenge: HTTP 403 'Just a moment...' on ALL "
                              "api.artic.edu and www.artic.edu/iiif endpoints. No fake data."},
        },
        "image_pipeline": {
            "border_crop": K.BORDER_CROP,
            "lower_two_thirds": [K.LOWER_TOP, K.LOWER_BOTTOM],
            "dark_L_threshold": K.DARK_L_THRESHOLD,
            "srgb_inverse_eotf": "IEC 61966-2-1, applied BEFORE any averaging",
            "colour_space": "per-pixel linear-RGB -> XYZ(D65) -> OKLab / OKLCh",
            "max_thumb_side": K.MAX_SIDE,
        },
        "zero_synthesis_contract": "Every colour value derives from REAL downloaded "
                                   "thumbnail pixels; skipped/failed records are counted "
                                   "in status_counts and never imputed.",
        "agg_table_rows": len(agg),
        "elapsed_sec": round(time.time() - t0, 1),
    }
    (RAW / "western_painting_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- honest self-test ----
    checks = {}
    checks["N>=180"] = len(ok_records) >= TARGET_N
    checks["12_month_bins"] = len(month_bins) == 12
    checks["4_season_bins"] = int((agg["time_bin_type"] == "season_4").sum()) == 4
    checks["no_nan_key_cols"] = bool(agg[AGG_COLS].notna().all().all())
    checks["all_real_images"] = bool(
        art[art["status"] == "OK"]["image_bytes"].min() > 1000) if len(ok_records) else False
    checks["anchor_precision_present"] = bool(
        set(art[art["status"] == "OK"]["anchor_precision"])
        <= {"explicit_month", "season_level"})
    manifest["anchor_precision_counts"] = (
        art[art["status"] == "OK"]["anchor_precision"].value_counts().to_dict()
        if len(ok_records) else {})
    manifest["self_test"] = {k: bool(v) for k, v in checks.items()}
    manifest["self_test"]["PASS"] = all(checks.values())
    (RAW / "western_painting_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n[P2-T01] === SELF TEST ===")
    for k, v in checks.items():
        print(f"  {k:28s} {'PASS' if v else 'FAIL'}")
    print(f"  valid artworks = {len(ok_records)} / target {TARGET_N}")
    print(f"  month bins = {month_bins}")
    print(f"  aggregate rows = {len(agg)} -> {out.name}")
    print(f"  elapsed {time.time()-t0:.1f}s")
    if not all(checks.values()):
        print("[P2-T01] !!! SELF TEST NOT FULLY GREEN -- see status_counts", flush=True)
    return manifest


if __name__ == "__main__":
    main()
