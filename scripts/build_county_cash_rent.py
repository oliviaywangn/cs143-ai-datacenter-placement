#!/usr/bin/env python3
"""Build data/county_cash_rent_tx_2025.csv from a USDA NASS Quick Stats export.

Input: a Quick Stats "Spreadsheet" download of the county Cash Rents survey
(Program SURVEY, Geo Level COUNTY, State TEXAS, Data Items "RENT, CASH, ...
MEASURED IN $ / ACRE"), saved at data/source/nass_quickstats_cash_rent_tx_county_2025.csv.

Output: one row per Texas county (all 254, from county_geo_landcost_tx.csv),
keyed by 5-digit county_fips, with the three rent types as columns.
NASS only publishes a county when it has enough survey responses; counties
without a published value are blank with *_missing = 1. NASS also publishes
one combined "OTHER COUNTIES" value per item for the unpublished counties,
kept in *_other_counties_usd so models can use it as a fallback.

    python scripts/build_county_cash_rent.py
"""
import argparse
import csv

ITEMS = {
    "RENT, CASH, PASTURELAND - EXPENSE, MEASURED IN $ / ACRE": "rent_pasture",
    "RENT, CASH, CROPLAND, NON-IRRIGATED - EXPENSE, MEASURED IN $ / ACRE": "rent_cropland_nonirrigated",
    "RENT, CASH, CROPLAND, IRRIGATED - EXPENSE, MEASURED IN $ / ACRE": "rent_cropland_irrigated",
}


def num(v):
    try:
        return float(v.replace(",", ""))
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="data/source/nass_quickstats_cash_rent_tx_county_2025.csv")
    ap.add_argument("--geo", default="data/county_geo_landcost_tx.csv")
    ap.add_argument("--out", default="data/county_cash_rent_tx_2025.csv")
    a = ap.parse_args()

    with open(a.geo, newline="", encoding="utf-8") as f:
        counties = {r["county_fips"]: r["county_name"] for r in csv.DictReader(f)}

    vals, other, district, years = {}, {}, {}, set()
    with open(a.src, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            col = ITEMS.get(r["Data Item"])
            if not col or r["Geo Level"] != "COUNTY" or r["Domain"] != "TOTAL":
                continue
            years.add(r["Year"])
            v = num(r["Value"])
            if not r["County ANSI"]:  # "OTHER COUNTIES" combined value
                other[col] = v
                continue
            fips = r["State ANSI"].zfill(2) + r["County ANSI"].zfill(3)
            vals[(fips, col)] = (v, r["Value"], r["CV (%)"])
            district[fips] = (r["Ag District"], r["Ag District Code"])
    if len(years) != 1:
        raise SystemExit(f"expected one year in {a.src}, found {sorted(years)}")
    year = years.pop()

    cols = ["county_fips", "county_name", "year", "ag_district", "ag_district_code"]
    for c in ITEMS.values():
        cols += [f"{c}_usd_per_acre", f"{c}_cv_pct", f"{c}_missing", f"{c}_other_counties_usd"]
    cols.append("source")

    rows = []
    for fips in sorted(counties):
        d = district.get(fips, ("", ""))
        row = {"county_fips": fips, "county_name": counties[fips], "year": year,
               "ag_district": d[0].title(), "ag_district_code": d[1],
               "source": f"USDA NASS Quick Stats, Cash Rents survey {year}, county level"}
        for c in ITEMS.values():
            v = vals.get((fips, c))
            row[f"{c}_usd_per_acre"] = "" if not v or v[0] is None else v[0]
            row[f"{c}_cv_pct"] = v[2] if v else ""
            row[f"{c}_missing"] = int(row[f"{c}_usd_per_acre"] == "")
            row[f"{c}_other_counties_usd"] = "" if other.get(c) is None else other[c]
        rows.append(row)

    extra = sorted({f for f, _ in vals} - set(counties))
    if extra:
        print(f"warning: FIPS not in county list: {extra}")
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    for c in ITEMS.values():
        n = sum(1 for r in rows if not r[f"{c}_missing"])
        print(f"{c}: {n}/{len(rows)} counties have a value")
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
