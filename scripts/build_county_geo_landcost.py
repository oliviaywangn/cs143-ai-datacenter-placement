#!/usr/bin/env python3
"""Build data/county_geo_landcost_tx.csv: Texas county geography + farmland value.

One row per Texas county, keyed by a 5-digit, zero-padded ``county_fips`` string
(state FIPS "48" + 3-digit county code) so it merges with the other team CSVs.

Sources (both public, no login needed):
  * U.S. Census Bureau, Gazetteer Files, counties (land area, internal point
    lat/lon, name).
    https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html
  * USDA NASS, Census of Agriculture via Quick Stats, item
    "AG LAND, INCL BUILDINGS - ASSET VALUE, MEASURED IN $ / ACRE"
    (estimated market value of land and buildings, average per acre).
    https://quickstats.nass.usda.gov/
    By default the script streams the Quick Stats bulk file for the census year
    (no key). If NASS_API_KEY is set, it uses the Quick Stats API instead,
    which is much faster. Get a free key at https://quickstats.nass.usda.gov/api

Uses only the Python standard library. Run from the repo root:
    python scripts/build_county_geo_landcost.py
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import os
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

STATE_FIPS = "48"
STATE_ALPHA = "TX"
GAZ_YEAR = 2024
CENSUS_YEAR = 2022
SHORT_DESC = "AG LAND, INCL BUILDINGS - ASSET VALUE, MEASURED IN $ / ACRE"

GAZ_URL = (
    "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/"
    "{y}_Gazetteer/{y}_Gaz_counties_national.zip"
)
QS_BULK_URL = "https://www.nass.usda.gov/sites/default/files/datasets/qs.census{y}.txt.gz"
QS_API_URL = "https://quickstats.nass.usda.gov/api/api_GET/"

# Quick Stats special values. (D) = withheld to avoid disclosing individual
# operations; (Z) = less than half the unit shown; (NA) = not available;
# (X) = not applicable; (S) = insufficient reports / suppressed.
SUPPRESSED_CODES = {"(D)", "(S)"}

UA = {"User-Agent": "cs143-datacenter-siting/1.0 (python urllib)"}

OUT_COLUMNS = [
    "county_fips",
    "county_name",
    "state_abbr",
    "land_area_sqmi",
    "water_area_sqmi",
    "latitude",
    "longitude",
    "geography_year",
    "ag_land_bldg_value_per_acre_usd",
    "land_value_year",
    "land_value_raw",
    "land_value_missing",
    "land_value_suppressed",
    "land_value_source",
]


def fetch(url: str) -> bytes:
    print(f"GET {url}", file=sys.stderr)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
        return r.read()


def load_gazetteer(year: int, cache: Path) -> dict[str, dict]:
    path = cache / f"{year}_Gaz_counties_national.zip"
    if not path.exists():
        path.write_bytes(fetch(GAZ_URL.format(y=year)))
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if n.endswith(".txt"))
        text = z.read(name).decode("latin-1")
    rows = csv.DictReader(io.StringIO(text), delimiter="\t")
    rows.fieldnames = [f.strip() for f in rows.fieldnames]  # last header has trailing spaces
    out = {}
    for r in rows:
        r = {k: (v or "").strip() for k, v in r.items()}
        if r["USPS"] != STATE_ALPHA:
            continue
        fips = r["GEOID"].zfill(5)
        out[fips] = {
            "county_fips": fips,
            "county_name": r["NAME"],
            "state_abbr": r["USPS"],
            "land_area_sqmi": r["ALAND_SQMI"],
            "water_area_sqmi": r["AWATER_SQMI"],
            "latitude": r["INTPTLAT"],
            "longitude": r["INTPTLONG"],
            "geography_year": year,
        }
    return out


def _keep(r: dict) -> bool:
    return (
        r.get("short_desc") == SHORT_DESC
        and r.get("domain_desc") == "TOTAL"
        and r.get("agg_level_desc") == "COUNTY"
        and r.get("state_alpha") == STATE_ALPHA
        and r.get("source_desc") == "CENSUS"
    )


def _qs_rows_api(year: int, key: str) -> list[dict]:
    params = {
        "key": key,
        "source_desc": "CENSUS",
        "short_desc": SHORT_DESC,
        "domain_desc": "TOTAL",
        "agg_level_desc": "COUNTY",
        "state_alpha": STATE_ALPHA,
        "year": str(year),
        "format": "JSON",
    }
    data = json.loads(fetch(QS_API_URL + "?" + urllib.parse.urlencode(params)))
    return [{k.lower(): str(v) for k, v in r.items()} for r in data["data"]]


def _qs_rows_bulk(year: int, cache: Path) -> list[dict]:
    """Stream the (large) bulk file and keep only the rows we need.

    The filtered rows are cached so the bulk file is read only once.
    """
    small = cache / f"qs_census{year}_tx_landvalue.json"
    if small.exists():
        return json.loads(small.read_text())
    url = QS_BULK_URL.format(y=year)
    print(f"GET {url} (large file, streaming; this can take several minutes)", file=sys.stderr)
    req = urllib.request.Request(url, headers=UA)
    keep = []
    with urllib.request.urlopen(req, timeout=600) as resp:
        lines = io.TextIOWrapper(gzip.GzipFile(fileobj=resp), encoding="utf-8", errors="replace")
        header = [h.strip().lower() for h in next(lines).rstrip("\n").split("\t")]
        for line in lines:
            # cheap prefilter before splitting
            if SHORT_DESC not in line or "\tTX\t" not in line:
                continue
            r = dict(zip(header, (v.strip() for v in line.rstrip("\n").split("\t"))))
            if _keep(r):
                keep.append(r)
    small.write_text(json.dumps(keep))
    return keep


def load_land_value(year: int, cache: Path) -> tuple[dict[str, dict], str]:
    key = os.environ.get("NASS_API_KEY")
    if key:
        rows, how = _qs_rows_api(year, key), "Quick Stats API"
    else:
        rows, how = _qs_rows_bulk(year, cache), "Quick Stats bulk file"
    rows = [r for r in rows if _keep(r)]
    out = {}
    for r in rows:
        cc = r.get("county_ansi") or r.get("county_code") or ""
        if not cc.isdigit() or cc == "998":  # 998 = "other (combined) counties"
            continue
        fips = r["state_fips_code"].zfill(2) + cc.zfill(3)
        out[fips] = {"raw": r["value"].strip(), "year": int(r["year"])}
    print(f"land value: {len(out)} TX county rows from {how} ({year})", file=sys.stderr)
    return out, f"USDA NASS Census of Agriculture {year} ({how})"


def parse_value(raw: str) -> str:
    try:
        return str(int(float(raw.replace(",", ""))))
    except ValueError:
        return ""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gazetteer-year", type=int, default=GAZ_YEAR)
    ap.add_argument("--census-year", type=int, default=CENSUS_YEAR)
    ap.add_argument("--out", default="data/county_geo_landcost_tx.csv")
    ap.add_argument("--cache", default="data/raw", help="where downloads are cached (gitignored)")
    a = ap.parse_args()

    cache = Path(a.cache)
    cache.mkdir(parents=True, exist_ok=True)
    geo = load_gazetteer(a.gazetteer_year, cache)
    land, source = load_land_value(a.census_year, cache)

    out_rows = []
    for fips in sorted(geo):
        row = dict(geo[fips])
        lv = land.get(fips)
        raw = lv["raw"] if lv else ""
        val = parse_value(raw) if lv else ""
        row.update(
            ag_land_bldg_value_per_acre_usd=val,
            land_value_year=lv["year"] if lv else a.census_year,
            land_value_raw=raw,
            land_value_missing=int(val == ""),
            land_value_suppressed=int(raw in SUPPRESSED_CODES),
            land_value_source=source,
        )
        out_rows.append(row)

    extra = sorted(set(land) - set(geo))
    if extra:
        print(f"warning: land-value FIPS not in gazetteer: {extra}", file=sys.stderr)

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=OUT_COLUMNS)
        w.writeheader()
        w.writerows(out_rows)
    n_miss = sum(r["land_value_missing"] for r in out_rows)
    n_sup = sum(r["land_value_suppressed"] for r in out_rows)
    print(f"wrote {a.out}: {len(out_rows)} counties, {n_miss} missing land value ({n_sup} suppressed)", file=sys.stderr)


if __name__ == "__main__":
    main()
