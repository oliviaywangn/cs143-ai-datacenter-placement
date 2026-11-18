"""Annual equivalent cost; price-year uncertainty is never hidden."""
import calendar
import json
import numpy as np
import pandas as pd
from .config import resolve, validate


def crf(rate, years):
    if rate < 0 or years <= 0:
        raise ValueError("Invalid annualization parameters")
    return 1 / years if rate == 0 else rate / (1 - (1 + rate) ** -years)


def energy(c):
    hours = 24 * (366 if calendar.isleap(c["year"]) else 365)
    it = c["it_mw"] * c["utilization"] * hours
    return {"hours": hours, "it_energy_mwh": it, "facility_energy_mwh": it * c["pue"],
            "water_liters": it * 1000 * c["wue"], "water_kgal": it * 1000 * c["wue"] / 3785.411784}


def convert_cpi(value, source_year, target_year, annual):
    if str(source_year) not in annual or str(target_year) not in annual:
        raise ValueError("No verified complete-year CPI for requested conversion")
    return value * annual[str(target_year)] / annual[str(source_year)]


def rank_with_ties(values, tolerance=1e-8, method="min"):
    """Absolute-unit tolerance, grouping anchored at the smallest group value."""
    s = pd.Series(values, copy=True)
    result = pd.Series(np.nan, index=s.index)
    ordered = s.dropna().sort_values(kind="stable")
    vals = ordered.to_numpy()
    start = 0
    while start < len(vals):
        end = start + 1
        while end < len(vals) and vals[end] - vals[start] <= tolerance:
            end += 1
        result.loc[ordered.index[start:end]] = start + 1 if method == "min" else (start + 1 + end) / 2
        start = end
    return result


def costs(d, c):
    validate(c)
    o = d.copy()
    e = energy(c)
    for key, value in e.items():
        o[key] = value
    o["electricity_price_usd_per_mwh"] = (1-c["price_lambda"]) * o.proxy_price_min_usd_per_mwh + c["price_lambda"] * o.proxy_price_max_usd_per_mwh
    o["electricity_cost_usd_year"] = e["facility_energy_mwh"] * o.electricity_price_usd_per_mwh
    o["land_acquisition_usd"] = c["acres"] * o.ag_land_bldg_value_per_acre_usd
    o["land_cost_usd_year"] = (o.land_acquisition_usd * crf(c["rate"], c["horizon"]) if c["land_mode"] == "purchase"
                                  else c["acres"] * o.rent_pasture_usd_per_acre)
    o["water_price_used_usd_kgal"] = o.price_per_kgal
    o["water_price_harmonized"] = False
    if c["water_mode"] == "harmonized":
        annual = json.loads((resolve(c["reference"]) / "cpi_annual.json").read_text())["annual"]
        years = o.get("price_year", pd.Series("unknown", index=o.index)).astype(str)
        supported = years.isin(annual)
        o["water_price_used_usd_kgal"] = np.nan
        for year in years[supported].unique():
            mask = years.eq(year)
            o.loc[mask, "water_price_used_usd_kgal"] = convert_cpi(o.loc[mask, "price_per_kgal"], year, c["dollar_year"], annual)
        o["water_price_harmonized"] = supported
    o["water_cost_usd_year"] = e["water_kgal"] * o.water_price_used_usd_kgal
    if c["include_water"]:
        o["operating_subtotal_usd_year"] = o.electricity_cost_usd_year + o.water_cost_usd_year
        basis = "mixed_source_year_water_bill_proxy" if c["water_mode"] == "source_year_proxy" else f"harmonized_{c['dollar_year']}_known_year_subset"
    else:
        o["operating_subtotal_usd_year"] = o.electricity_cost_usd_year
        basis = "electricity_plus_land_excluding_water"
    o["annual_cost_usd_year"] = o.operating_subtotal_usd_year + o.land_cost_usd_year
    o["cost_basis"] = basis
    o["land_mode"] = c["land_mode"]
    eligible = o.annual_cost_usd_year.notna() & np.isfinite(o.annual_cost_usd_year)
    if c["exclude_fallback"]:
        eligible &= ~o.proxy_state_fallback_used.fillna(True)
    if c.get("observed_water_only",False):
        eligible &= ~o.price_imputed.fillna(True)
    if c.get("exclude_single_utility",False):
        eligible &= ~o.proxy_single_priced_utility.fillna(True)
    if c["ercot_view"] != "all":
        allowed = ["ercot_reported_only"] if c["ercot_view"] == "only" else ["ercot_reported_only", "ercot_and_other_reported"]
        eligible &= o.county_ercot_affiliation_proxy.isin(allowed)
    o["included"] = eligible
    o["exclusion_reason"] = np.where(eligible, "", "Missing comparable monetary component or configured filter")
    ranked = o.annual_cost_usd_year.where(eligible)
    o["cost_rank"] = rank_with_ties(ranked, c["tie_tolerance"])
    o["premium_usd_year"] = ranked - ranked.min()
    o["savings_vs_median_usd_year"] = (ranked.median() if ranked.notna().any() else np.nan) - ranked
    for term in ["electricity", "water", "land"]:
        o[f"{term}_share"] = o[f"{term}_cost_usd_year"] / o.annual_cost_usd_year
    if not c["include_water"]:
        o["water_share"] = np.nan
    return o
