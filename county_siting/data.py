"""Immutable-source ingestion, explicit joins, and provenance audit."""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
from .config import resolve, write_json

HAZARDS = ["inland_flood", "tornado", "ice_storm", "wildfire"]
EXTRA_HAZARDS = ["hurricane", "coastal_flood"]
BOOL = {"true": True, "false": False, "1": True, "0": False}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def boolean(s):
    if pd.api.types.is_bool_dtype(s):
        return s.astype("boolean")
    v = s.astype("string").str.lower().str.strip()
    invalid = v.notna() & ~v.isin(BOOL)
    if invalid.any():
        raise ValueError(f"Unrecognized Boolean values in {s.name}: {v[invalid].tolist()}")
    return v.map(BOOL).astype("boolean")


def read_source(path):
    d = pd.read_csv(path, dtype={"county_fips": "string", "COUNTY_FIPS": "string"})
    d = d.rename(columns={"COUNTY_FIPS": "county_fips"})
    if "county_fips" not in d or not d.county_fips.str.fullmatch(r"48\d{3}").fillna(False).all():
        raise ValueError(f"Invalid Texas county FIPS in {path}")
    for col in d:
        if col.startswith(("has_", "proxy_state_fallback", "proxy_candidate_coverage", "proxy_single_", "proxy_facility_", "proxy_has_imputed")) or col in ["price_imputed", "unmet_flag", "needs_manual_review"]:
            d[col] = boolean(d[col])
    return d


def load_inputs(c):
    audit = {"sources": {}, "warnings": [], "missing_optional": []}
    frames = {}
    for name, rel in c["sources"].items():
        path = resolve(rel)
        if not path.exists():
            if name == "electricity":
                raise FileNotFoundError(f"Restore canonical county source at {path}")
            audit["missing_optional"].append({"source": name, "restore": rel})
            continue
        raw = read_source(path)
        entry = {"path": str(rel), "sha256": sha(path), "rows": len(raw),
                 "types": {k: str(v) for k, v in raw.dtypes.items()},
                 "missing": {k: int(v) for k, v in raw.isna().sum().items()}, "years": {}}
        for col in ["year", "temp_year", "population_year", "price_year", "report_month", "method"]:
            if col in raw:
                entry["years"][col] = {str(k): int(v) for k, v in raw[col].value_counts(dropna=False).items()}
        if name == "land":
            if raw.duplicated(["county_fips", "year"]).any():
                raise ValueError("Duplicate land county/year")
            raw = raw.loc[raw.year == c["year"]].copy()
        for col in (["year"] if name in ["electricity", "rent"] else ["temp_year"] if name == "weather" else []):
            if col in raw and not raw[col].eq(c["year"]).all():
                raise ValueError(f"{name} {col} does not match analysis year {c['year']}; matching-year data required")
        if raw.county_fips.duplicated().any():
            raise ValueError(f"Duplicate county FIPS in {name}")
        audit["sources"][name] = entry
        frames[name] = raw
    d = frames.pop("electricity").sort_values("county_fips").reset_index(drop=True)
    canonical = set(d.county_fips)
    audit["canonical_counties"] = len(d)
    for name, other in frames.items():
        audit["sources"][name]["missing_keys"] = sorted(canonical - set(other.county_fips))
        audit["sources"][name]["extra_keys"] = sorted(set(other.county_fips) - canonical)
        rename = {col: f"{name}__{col}" for col in other if col != "county_fips" and col in d}
        d = d.merge(other.rename(columns=rename), on="county_fips", how="left", validate="one_to_one")
    for col in ["ag_land_bldg_value_per_acre_usd", "rent_pasture_usd_per_acre", "price_per_kgal", "short_med_2030", "dist_nearest_mapped_km", "days_tmax_above_35c", "gridmet_2025_days_county_mean_daily_max_rh_above_80pct"]:
        if col not in d:
            d[col] = np.nan
    if "price_imputed" not in d:
        d["price_imputed"] = pd.Series(pd.NA,index=d.index,dtype="boolean")
    if "price_year" not in d:
        d["price_year"] = "unavailable"
    for col in ["proxy_price_min_usd_per_mwh", "proxy_price_max_usd_per_mwh", "ag_land_bldg_value_per_acre_usd", "price_per_kgal", "dist_nearest_mapped_km"]:
        values = pd.to_numeric(d[col], errors="raise")
        if np.isinf(values).any() or (values.dropna() < 0).any():
            raise ValueError(f"Diagnose invalid/negative {col}; no clipping policy authorized")
    if (d.proxy_price_min_usd_per_mwh > d.proxy_price_max_usd_per_mwh).any():
        raise ValueError("Electricity minimum exceeds maximum")
    for col in ["short_med_2030", "short_mfg_2030", "short_med_2050"]:
        if col in d and not d[col].dropna().between(0, 100).all():
            raise ValueError(f"Expected shortage percentage [0,100]: {col}")
    for col in ["days_tmax_above_35c", "gridmet_2025_days_county_mean_daily_max_rh_above_80pct"]:
        if not d[col].dropna().between(0, 366).all():
            raise ValueError(f"Invalid day counts: {col}")
    for col in ["gen_queue_median_yrs_waiting", "gen_queue_median_yrs_request_to_cod"]:
        if col in d and (d[col].dropna() < 0).any():
            audit["warnings"].append(f"{int((d[col] < 0).sum())} negative {col}: retained contextual source anomaly; not a model input")
    # Source's original total-facility 100 MW convention, not new IT/PUE convention.
    for end in ["min", "max"]:
        expected = d[f"proxy_price_{end}_usd_per_mwh"] * d.proxy_annual_energy_mwh_100mw
        observed = d[f"proxy_annual_expenditure_{end}_100mw_usd"]
        if not np.allclose(expected, observed, atol=0.02, rtol=1e-10, equal_nan=True):
            raise ValueError("Original electricity expenditure reconciliation failed")
    audit["source_electricity_reconciliation"] = "passed at original 100 MW total-facility basis"
    audit["flags"] = {col: int(d[col].fillna(False).sum()) for col in d if col.startswith("proxy_") and pd.api.types.is_bool_dtype(d[col])}
    audit["warnings"] += [
        "Water prices are effective 50,000-gallon commercial bills divided by 50, including base charge; not pure volumetric tariffs. WUE billing compatibility is unverified; all water bills are proxies.",
        "Water price years include 2026/mixed/imputed; no completed 2026 annual CPI. Baseline retains source-year water prices and is NOT harmonized 2025 dollars.",
        "short_med_2030 is an unweighted median of 2027 State Water Plan WUG shortage percentages; multi-county groups copied to counties; not a volume-weighted county water balance.",
        "Land 2025 values are extrapolated agricultural land-and-building proxies; no residual value is assumed in annualization.",
        "ec facility inventory definition/vintage unresolved in available documentation; metrics labeled unaudited inventory, never verified data-center labels.",
        "Water region E imputations use one observed county; water source contains suspicious low bills retained by original collector.",
        "README references obsolete land filenames. Weather hazard vintages and large-load inventory vintage are unresolved; generator queue is 2026-10 context only.",
    ]
    return d, audit


def variable_decisions(d, c):
    rows = []
    for col in d:
        role, unit, meaning, vintage = "context/source metadata", "source-defined", col.replace("_", " "), "see source audit"
        if col.startswith("proxy_price_") and col.endswith("per_mwh"):
            role, unit = "electricity-cost proxy", "USD/MWh"
        elif col in ["ag_land_bldg_value_per_acre_usd", "rent_pasture_usd_per_acre"]:
            role, unit, vintage = "land-cost proxy", "USD/acre" + ("/year" if "rent" in col else ""), "2025; value extrapolated"
        elif col == "price_per_kgal":
            role, unit, vintage = "water-bill proxy", "USD/kgal", "2024/2026/mixed/imputed"
        elif col == "short_med_2030":
            role, unit, vintage = "water-shortage objective", "percent demand, median WUG", "2027 plan projection for 2030"
        elif col.endswith("annualized_frequency"):
            role, unit, vintage = "hazard objective", "hazard-specific frequency", "long-run; exact vintage unresolved"
        elif col == "days_tmax_above_35c" or "days_county_mean" in col:
            role, unit, vintage = "climate objective", "days/year", "2025"
        elif col == "dist_nearest_mapped_km":
            role, unit = "optional proximity objective", "km; measurement method unverified"
        elif col.startswith("proxy_") or col in ["price_imputed", "method", "is_interpolated"]:
            role = "quality/provenance; not independently weighted"
        elif col.startswith("gen_"):
            role, vintage = "generator-queue context only; not load capacity", "2026-10"
        elif "abatement" in col:
            role = "tax precedent context only; no dollar terms available"
        elif "facility_count" in col or "campus_count" in col:
            role = "descriptive validation label; inventory coverage uncertain"
        rows.append({"field": col, "meaning": meaning, "unit": unit, "vintage": vintage,
                     "use": role, "limitation": "Proxy/definition limitations in DATA_AUDIT; preserve source metadata", "reason": role})
    return pd.DataFrame(rows)


def save_audit(c, d, audit):
    out = resolve(c["output"])
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "data_audit.json", audit)
    d.to_csv(out / "county_model_inputs.csv", index=False)
    variable_decisions(d, c).to_csv(out / "variable_decisions.csv", index=False)
    text = "# Input audit\n\n" + f"Canonical counties: {len(d)}. Original electricity totals reconciled.\n\n"
    text += "\n".join("- " + x for x in audit["warnings"])
    text += "\n\nSource coverage and hashes:\n\n"
    text += "\n".join(f"- {k}: {v['rows']} rows; SHA-256 `{v['sha256']}`; missing keys {v.get('missing_keys', [])}" for k, v in audit["sources"].items())
    text += "\n\nMissing optional sources: " + json.dumps(audit["missing_optional"]) + "\n"
    (out / "DATA_AUDIT.md").write_text(text)
