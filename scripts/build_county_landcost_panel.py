#!/usr/bin/env python3
"""Build data/county_landcost_panel_tx.csv: Texas county x year farmland value.

Output: one row per (county_fips, year) for 2002-2025 with the estimated market
value of agricultural land and buildings, $ per acre.

How the values are made
-----------------------
* Census years (2002, 2007, 2012, 2017, 2022): the county's own value from the
  USDA NASS Census of Agriculture (``method = census``).
* Every year: the Texas statewide value from the annual USDA NASS Land Values
  survey (``tx_state_value_per_acre_usd``), same Quick Stats item at state level.
* Years between two census years: the county/state ratio is interpolated
  linearly between the two census years and multiplied by that year's state
  value (``method = interpolated``). This keeps each county's relative level
  from the census while following the statewide year-to-year trend.
* Years after the last census (2023-2025) or a county with no value in a
  census year: the nearest census ratio is held constant and multiplied by the
  state value (``method = extrapolated``).

``is_interpolated`` is 1 for every value that is not a direct census number.

Data access: streams the NASS Quick Stats bulk files (no key), or uses the
Quick Stats API when ``NASS_API_KEY`` is set. Standard library only.
    python scripts/build_county_landcost_panel.py
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

STATE_ALPHA = "TX"
STATE_FIPS = "48"
SHORT_DESC = "AG LAND, INCL BUILDINGS - ASSET VALUE, MEASURED IN $ / ACRE"
CENSUS_YEARS = [2002, 2007, 2012, 2017, 2022]
DATASETS_PAGE = "https://www.nass.usda.gov/datasets"
BULK_BASE = "https://www.nass.usda.gov/sites/default/files/datasets/"
QS_API_URL = "https://quickstats.nass.usda.gov/api/api_GET/"
UA = {"User-Agent": "cs143-datacenter-siting/1.0 (python urllib)"}
SUPPRESSED_CODES = {"(D)", "(S)"}

OUT_COLUMNS = [
    "county_fips",
    "county_name",
    "year",
    "ag_land_bldg_value_per_acre_usd",
    "tx_state_value_per_acre_usd",
    "county_to_state_ratio",
    "method",
    "is_interpolated",
    "prev_census_year",
    "next_census_year",
    "census_value_raw",
]


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def urlopen(url: str, timeout: int = 600):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout)


def num(raw: str) -> float | None:
    try:
        return float(raw.replace(",", ""))
    except (ValueError, AttributeError):
        return None


# ---------------------------------------------------------------- fetching ---

def stream_bulk(url: str, want) -> list[dict]:
    """Stream a gzipped Quick Stats bulk file, return rows where want(row)."""
    log(f"GET {url} (streaming; can take several minutes)")
    keep = []
    with urlopen(url) as resp:
        lines = io.TextIOWrapper(gzip.GzipFile(fileobj=resp), encoding="utf-8", errors="replace")
        header = [h.strip().lower() for h in next(lines).rstrip("\n").split("\t")]
        for line in lines:
            if SHORT_DESC not in line or "\tTX\t" not in line:
                continue
            r = dict(zip(header, (v.strip() for v in line.rstrip("\n").split("\t"))))
            if want(r):
                keep.append(r)
    return keep


def find_economics_file() -> str:
    """The economics bulk file name carries a date, so read it off the page."""
    with urlopen(DATASETS_PAGE, timeout=120) as r:
        html = r.read().decode("utf-8", "replace")
    names = sorted(set(re.findall(r"qs\.economics_\d{8}\.txt\.gz", html)))
    if not names:
        raise RuntimeError(f"no qs.economics_*.txt.gz link found on {DATASETS_PAGE}")
    return BULK_BASE + names[-1]


def api_rows(**params) -> list[dict]:
    q = {"key": os.environ["NASS_API_KEY"], "short_desc": SHORT_DESC, "domain_desc": "TOTAL",
         "state_alpha": STATE_ALPHA, "format": "JSON", **params}
    url = QS_API_URL + "?" + urllib.parse.urlencode(q)
    log(f"GET {QS_API_URL} {params}")
    with urlopen(url, timeout=300) as r:
        data = json.loads(r.read())
    return [{k.lower(): str(v) for k, v in row.items()} for row in data.get("data", [])]


def is_county_census(r: dict) -> bool:
    return (r.get("short_desc") == SHORT_DESC and r.get("domain_desc") == "TOTAL"
            and r.get("agg_level_desc") == "COUNTY" and r.get("state_alpha") == STATE_ALPHA
            and r.get("source_desc") == "CENSUS")


def is_state_survey(r: dict) -> bool:
    return (r.get("short_desc") == SHORT_DESC and r.get("domain_desc") == "TOTAL"
            and r.get("agg_level_desc") == "STATE" and r.get("state_alpha") == STATE_ALPHA
            and r.get("source_desc") == "SURVEY" and r.get("reference_period_desc") == "YEAR")


def cached(path: Path, fn):
    if path.exists():
        return json.loads(path.read_text())
    rows = fn()
    if rows:  # never cache an empty result (e.g. after a 404), so a rerun retries
        path.write_text(json.dumps(rows))
    return rows


def load_county_census(cache: Path) -> dict[tuple[str, int], str]:
    """{(fips, year): raw value} for every census year found."""
    use_api = bool(os.environ.get("NASS_API_KEY"))
    out: dict[tuple[str, int], str] = {}
    for y in CENSUS_YEARS:
        def get(y=y):
            if use_api:
                return api_rows(source_desc="CENSUS", agg_level_desc="COUNTY", year=str(y))
            try:
                return stream_bulk(f"{BULK_BASE}qs.census{y}.txt.gz", is_county_census)
            except urllib.error.HTTPError as e:
                log(f"  qs.census{y}: HTTP {e.code}, skipping (other census files may carry {y})")
                return []
        rows = cached(cache / f"qs_census{y}_tx_county_landvalue.json", get)
        for r in rows:
            if not is_county_census(r):
                continue
            cc = r.get("county_ansi") or r.get("county_code") or ""
            if not cc.isdigit() or cc == "998":
                continue
            yr = int(r["year"])
            if yr not in CENSUS_YEARS:
                continue
            out.setdefault((STATE_FIPS + cc.zfill(3), yr), r["value"].strip())
    return out


def load_state_annual(cache: Path) -> dict[int, float]:
    def get():
        if os.environ.get("NASS_API_KEY"):
            return api_rows(source_desc="SURVEY", agg_level_desc="STATE")
        try:
            return stream_bulk(find_economics_file(), is_state_survey)
        except urllib.error.HTTPError as e:
            sys.exit(f"Statewide land values: NASS bulk file returned HTTP {e.code}. "
                     "Set NASS_API_KEY (free at https://quickstats.nass.usda.gov/api) and rerun.")
    rows = cached(cache / "qs_economics_tx_state_landvalue.json", get)
    out = {}
    for r in rows:
        v = num(r["value"])
        if is_state_survey(r) and v is not None:
            out[int(r["year"])] = v
    return out


# ------------------------------------------------------------------- build ---

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", type=int, default=2002)
    ap.add_argument("--end", type=int, default=2025)
    ap.add_argument("--geo", default="data/county_geo_landcost_tx.csv", help="county list / names")
    ap.add_argument("--out", default="data/county_landcost_panel_tx.csv")
    ap.add_argument("--cache", default="data/raw")
    a = ap.parse_args()
    cache = Path(a.cache)
    cache.mkdir(parents=True, exist_ok=True)

    with open(a.geo, newline="", encoding="utf-8") as f:
        names = {r["county_fips"]: r["county_name"] for r in csv.DictReader(f)}

    census = load_county_census(cache)
    state = load_state_annual(cache)
    years = list(range(a.start, a.end + 1))
    missing_state = [y for y in years if y not in state]
    if missing_state:
        log(f"warning: no Texas state value for {missing_state}; those rows are left blank")
    found_years = sorted({y for _, y in census})
    log(f"county census years found: {found_years}; state years: {min(state)}-{max(state)}")

    rows = []
    for fips in sorted(names):
        # anchor ratios at census years with a real number and a state value
        anchors = {}
        for y in found_years:
            v = num(census.get((fips, y), ""))
            if v is not None and y in state:
                anchors[y] = v / state[y]
        ay = sorted(anchors)
        for y in years:
            raw = census.get((fips, y), "")
            prev = max((c for c in ay if c <= y), default=None)
            nxt = min((c for c in ay if c >= y), default=None)
            s = state.get(y)
            if not ay or s is None:
                val, ratio, method = None, None, "missing"
            elif prev == y:
                ratio, method = anchors[y], "census"
                val = num(raw)
            elif prev is not None and nxt is not None:
                w = (y - prev) / (nxt - prev)
                ratio = anchors[prev] + w * (anchors[nxt] - anchors[prev])
                val, method = ratio * s, "interpolated"
            else:
                ratio = anchors[prev if prev is not None else nxt]
                val, method = ratio * s, "extrapolated"
            rows.append({
                "county_fips": fips,
                "county_name": names[fips],
                "year": y,
                "ag_land_bldg_value_per_acre_usd": "" if val is None else round(val),
                "tx_state_value_per_acre_usd": "" if s is None else round(s),
                "county_to_state_ratio": "" if ratio is None else round(ratio, 4),
                "method": method,
                "is_interpolated": int(method != "census"),
                "prev_census_year": prev or "",
                "next_census_year": nxt or "",
                "census_value_raw": raw,
            })

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=OUT_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    counts = {}
    for r in rows:
        counts[r["method"]] = counts.get(r["method"], 0) + 1
    supp = sum(1 for (f_, y), v in census.items() if v in SUPPRESSED_CODES)
    log(f"wrote {a.out}: {len(rows)} rows ({len(names)} counties x {len(years)} years); "
        f"methods {counts}; suppressed census cells {supp}")


if __name__ == "__main__":
    main()
