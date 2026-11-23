"""County cost model as a function, so it can be re-run under different assumptions.

Same logic as 2_cost_model.ipynb (the notebook is the readable walk-through; this file is
for the robustness check and figures). `run()` with default settings reproduces
outputs/county_cost_ranking.csv exactly; `check_matches_notebook()` verifies that.

Extra switches (all off by default) rebuild earlier versions of the model, so we can show
how the ranking changed at each step.
"""
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
SRC = HERE / "inputs"

BASE = dict(
    it_mw=100,
    cooling_us={"wet": {"pue": 1.14, "wue": 0.45}, "dry": {"pue": 1.17, "wue": 0.20}},
    cooling_overhead_scale=1.0,     # multiplies (PUE - 1): <1 = efficient end, >1 = inefficient end
    cooling_water_scale=1.0,        # multiplies WUE
    shortage_cutoff_pct=10,
    taxable_value=3_000_000_000,
    tax_multiplier=1.0,             # 0.5 = half the sticker tax (e.g. negotiated tax breaks)
    special_districts=True,
    include_tax=True,
    elec_price_multiplier=1.0,
    min_utility_mwh=50_000,
    grid_fix=True,                  # ERCOT counties priced from ERCOT utilities only
    open_market_cap=None,           # old v2 rule: e.g. 63.50 caps price in open-market counties (and keeps all utilities)
    land_acres=100, discount_rate=0.08, lifetime_yr=20,
)
HOURS = 8760
L_PER_GAL = 3.785411784
COMPETITIVE_WIRES = "Oncor|CenterPoint|AEP Texas|Texas-New Mexico Power"


def _norm(s):
    return s.astype(str).str.lower().str.replace(r"[^a-z]", "", regex=True)


_cache = {}
def _inputs():
    """Load every input once."""
    if _cache:
        return _cache
    df = pd.read_csv(HERE / "outputs" / "merged_by_county.csv", dtype={"county_fips": str})
    cz = pd.read_csv(SRC / "climate_zone_by_county.csv", dtype={"county_fips": str})
    df = df.merge(cz[["county_fips", "climate_zone"]], on="county_fips", how="left", validate="one_to_one")

    ue = pd.read_excel(SRC / "lei_masanet_2022_UE.xlsx")
    z = ue[ue["Case"] == 1].groupby("Climate Zone")[["PUE", "WUE"]].mean()
    z["overhead"] = z["PUE"] - 1
    ref = z[["overhead", "WUE"]].median()
    factors = pd.DataFrame({"overhead_factor": z["overhead"] / ref["overhead"], "water_factor": z["WUE"] / ref["WUE"]})

    util = pd.read_csv(SRC / "utility_industrial_price_2025.csv").set_index("utility_id")
    util["is_ercot"] = util["source_balancing_authorities"].astype(str).str.contains("ERCO")

    # property tax rates (same rules as the notebook)
    cty = pd.read_excel(SRC / "2025-county-rates-levies.xlsx", header=2)
    cty["key"] = _norm(cty["COUNTY NAME"])
    missing = cty["COUNTY NAME"].str.contains(r"\*") | (cty["GF TOTAL RATE"] == 0)
    county_rate = cty.set_index("key")["TOTAL COUNTY TAX RATE"].where(~missing.values)
    county_rate = county_rate.fillna(county_rate.median())
    isd = pd.read_excel(SRC / "2025-school-district-rates-levies.xlsx", sheet_name="Detail", header=2)
    isd["key"] = _norm(isd["COUNTY NAME"])
    school_rate = isd.groupby("key")["TOTAL TAX RATE"].median()

    sd = pd.read_excel(SRC / "2025-special-district-rates-levies.xlsx", sheet_name="Detail", header=3)
    types = {"hospital": r"Hosp|Health|Medical", "college": r"College|Coll\b|Jr Coll|Comm Coll|JCD",
             "esd": r"ESD|Emerg|Fire", "groundwater": r"Ground|Underground|UWCD|GCD|GW |WCD|Water Cons"}
    neighborhood = r"MUD|M\.U\.D|FWSD|WCID|LID|PID|SID|MMD|Road District|Improvement|Management"
    name = sd["TU NAME"].astype(str)
    sd["key"] = _norm(sd["COUNTY NAME"])
    sd["type"] = None
    for t, pat in types.items():
        sd.loc[sd["type"].isna() & ~name.str.contains(neighborhood, regex=True) & name.str.contains(pat, regex=True), "type"] = t
    for t, cap in {"esd": 0.10, "hospital": 0.75}.items():
        sd.loc[(sd["type"] == t) & (sd["TOTAL TAX RATE"] > cap), "type"] = None
    special_rate = sd.dropna(subset=["type"]).groupby(["key", "type"])["TOTAL TAX RATE"].median().unstack(fill_value=0).sum(axis=1)

    k = _norm(df["county_name"])
    df["county_tax_rate"] = k.map(county_rate).values
    df["school_tax_rate"] = k.map(school_rate).values
    df["special_district_rate"] = k.map(special_rate).fillna(0).values

    _cache.update(df=df, factors=factors, util=util)
    return _cache


def _price(df, util, p):
    """Electricity price per county under the chosen rule."""
    ercot_member = df["elec_county_ercot_affiliation_proxy"].ne("other_grid_reported_only")
    if p["open_market_cap"] is not None:                       # old rule (before cleanup + grid fix)
        p_min = df["elec_proxy_price_min_usd_per_mwh"]
        competitive = df["elec_reported_utility_names"].str.contains(COMPETITIVE_WIRES, case=False, na=False)
        return pd.Series(np.where(competitive, np.minimum(p_min, p["open_market_cap"]), p_min), index=df.index), ercot_member
    keep = util[util["industrial_sales_mwh"] >= p["min_utility_mwh"]]
    prices = []
    for ids, on_ercot in zip(df["elec_priced_utility_ids"], ercot_member):
        cands = [int(float(s)) for s in str(ids).split("|") if s and s != "nan" and int(float(s)) in keep.index]
        u = keep.loc[cands]
        if p["grid_fix"] and on_ercot:
            u = u[u["is_ercot"]]
        prices.append(u["industrial_price_proxy_usd_per_mwh"].min() if len(u) else np.nan)
    return pd.Series(prices, index=df.index), ercot_member


def run(**overrides):
    """Return one row per county with each cost part, the total, and ranks."""
    p = {**BASE, **overrides}
    d = _inputs()
    df, factors, util = d["df"], d["factors"], d["util"]
    it_mwh = p["it_mw"] * HOURS

    price, ercot = _price(df, util, p)
    price = price * p["elec_price_multiplier"]
    out = df[["county_fips", "county_name", "climate_zone"]].copy()
    out["ercot"] = ercot.values
    out["elec_price_usd_per_mwh"] = price.values
    out["no_elec_price"] = out["elec_price_usd_per_mwh"].isna()

    f = factors.loc[out["climate_zone"]].reset_index(drop=True)
    f.index = out.index
    shortage = df["water_short_mfg_2030"].fillna(df["water_short_med_2030"])
    cost = {}
    for opt, v in p["cooling_us"].items():
        pue = 1 + (v["pue"] - 1) * f["overhead_factor"] * p["cooling_overhead_scale"]
        wue = v["wue"] * f["water_factor"] * p["cooling_water_scale"]
        power = it_mwh * (pue - 1) * out["elec_price_usd_per_mwh"]
        water = it_mwh * 1000 * wue / L_PER_GAL / 1000 * df["water_price_per_kgal"]
        cost[opt] = (pue, power, water)
    wet_total = cost["wet"][1] + cost["wet"][2]
    dry_total = cost["dry"][1] + cost["dry"][2]
    choice = np.where(shortage > p["shortage_cutoff_pct"], "dry", np.where(wet_total <= dry_total, "wet", "dry"))
    out["cooling_choice"] = np.where(out["no_elec_price"], None, choice)
    pick = lambda i: np.where(out["no_elec_price"], np.nan, np.where(choice == "wet", cost["wet"][i], cost["dry"][i]))
    out["pue"] = pick(0)
    out["compute_cost"] = it_mwh * out["elec_price_usd_per_mwh"]
    out["cooling_power_cost"] = pick(1)
    out["cooling_water_cost"] = pick(2)
    crf = p["discount_rate"] / (1 - (1 + p["discount_rate"]) ** -p["lifetime_yr"]) if p["discount_rate"] else 1 / p["lifetime_yr"]
    out["land_cost"] = df["land_ag_land_bldg_value_per_acre_usd"] * p["land_acres"] * crf

    rate = df["county_tax_rate"] + df["school_tax_rate"] + (df["special_district_rate"] if p["special_districts"] else 0)
    out["property_tax_rate"] = rate.values
    out["property_tax"] = (p["taxable_value"] * rate / 100 * p["tax_multiplier"]).values if p["include_tax"] else 0.0

    parts = ["compute_cost", "cooling_power_cost", "cooling_water_cost", "land_cost", "property_tax"]
    out["total_cost"] = out[parts].sum(axis=1, min_count=len(parts))
    out["rank_all"] = out["total_cost"].rank(method="min")
    out["rank_ercot"] = out["total_cost"].where(out["ercot"]).rank(method="min")
    return out


def check_matches_notebook():
    nb = pd.read_csv(HERE / "outputs" / "county_cost_ranking.csv", dtype={"county_fips": str}).set_index("county_fips")
    me = run().set_index("county_fips").loc[nb.index]
    for col in ["elec_price_usd_per_mwh", "property_tax", "cooling_power_cost", "cooling_water_cost", "total_cost", "rank_ercot"]:
        a, b = me[col].astype(float), nb[col].astype(float)
        assert ((a - b).abs().fillna(0) < 1e-6 * (1 + b.abs().fillna(0))).all() and a.isna().equals(b.isna()), col
    return True


# ---------------------------------------------------------------------------------------------
# Section 2: risk-adjusted $/yr (weather damage, expected tax breaks) and the grid-wait score
# ---------------------------------------------------------------------------------------------
RISK_BASE = dict(
    # Weather: expected damage = value at risk x sum over hazards of (events/yr x share of building value lost per event)
    # (FEMA National Risk Index, Dec 2025: <HAZ>_AFREQ x <HAZ>_HLRB, historic loss ratio for buildings)
    weather_value=3_000_000_000,
    weather_hazards=("TRND", "ISTM", "HAIL", "SWND", "HRCN", "WNTW", "LTNG", "WFIR", "HWAV", "CWAV"),
    include_floods=False,           # floods (IFLD, CFLD) only hit buildings in the floodplain; a data center is sited outside it
    # Tax breaks (Ch. 312): a county can abate ITS OWN tax (not school tax) for up to 10 years.
    # Expected saving = P(county grants one) x share abated x county tax x 10/20 years.
    # P depends on the county's track record (tax_abatement_by_county.csv). ASSUMPTIONS, tested in robustness.
    p_break_datacenter=0.9,         # county has already abated a data center / compute campus
    p_break_active=0.6,             # county has an active abatement of any kind
    p_break_past=0.4,               # county has only expired/pending abatements
    p_break_none=0.1,               # county has never used Ch. 312
    abatement_share=0.75,           # share of the county tax abated while the abatement runs
    abatement_years=10, horizon_years=20,
)
HAZARD_NAMES = {"TRND": "tornado", "ISTM": "ice storm", "HAIL": "hail", "SWND": "strong wind", "HRCN": "hurricane",
                "WNTW": "winter weather", "LTNG": "lightning", "WFIR": "wildfire", "HWAV": "heat wave", "CWAV": "cold wave",
                "IFLD": "inland flood", "CFLD": "coastal flood"}


def _nri():
    if "nri" not in _cache:
        _cache["nri"] = pd.read_csv(SRC / "fema_nri_texas_counties.csv", dtype={"county_fips": str}).set_index("county_fips")
    return _cache["nri"]


def run_risk(**overrides):
    """run() plus weather damage, expected tax-break savings, risk-adjusted cost and grid wait."""
    p = {**BASE, **RISK_BASE, **overrides}
    out = run(**{k: v for k, v in overrides.items() if k in BASE})
    df = _inputs()["df"].set_index("county_fips")
    nri = _nri().loc[out["county_fips"]]

    hazards = list(p["weather_hazards"]) + (["IFLD", "CFLD"] if p["include_floods"] else [])
    rate = sum(nri[f"{h}_AFREQ"].fillna(0) * nri[f"{h}_HLRB"].fillna(0) for h in hazards)
    out["weather_loss_rate"] = rate.values
    out["weather_damage"] = (rate * p["weather_value"]).values
    top = pd.DataFrame({h: nri[f"{h}_AFREQ"].fillna(0) * nri[f"{h}_HLRB"].fillna(0) for h in hazards})
    out["weather_top_hazard"] = top.idxmax(axis=1).map(HAZARD_NAMES).values

    t = df.loc[out["county_fips"]]
    tier = np.select([t["tax_has_datacenter_abatement"], t["tax_has_active_abatement"], t["tax_has_any_abatement"]],
                     ["datacenter", "active", "past"], "none")
    pmap = {"datacenter": p["p_break_datacenter"], "active": p["p_break_active"], "past": p["p_break_past"], "none": p["p_break_none"]}
    out["tax_break_record"] = tier
    out["p_tax_break"] = pd.Series(tier).map(pmap).values
    county_tax = p["taxable_value"] * t["county_tax_rate"].values / 100 * p["tax_multiplier"]
    out["county_tax"] = county_tax
    out["expected_tax_savings"] = out["p_tax_break"] * p["abatement_share"] * county_tax * p["abatement_years"] / p["horizon_years"]

    out["risk_adjusted_cost"] = out["total_cost"] + out["weather_damage"] - out["expected_tax_savings"]
    out["rank_risk_ercot"] = out["risk_adjusted_cost"].where(out["ercot"]).rank(method="min")

    w = t["genq_gen_queue_median_yrs_waiting"]
    out["grid_wait_missing"] = w.isna().values          # county has no queued projects
    out["grid_wait_yrs"] = w.fillna(w.median()).values  # neutral (statewide median) where missing
    return out


def score(out, w_grid=0.2, cost_col="risk_adjusted_cost"):
    """Weighted score among ranked ERCOT counties: (1 - w_grid) x cost + w_grid x grid wait, each scaled 0 (best) to 1 (worst)."""
    s = out[out["ercot"] & out[cost_col].notna()].copy()
    mm = lambda x: (x - x.min()) / (x.max() - x.min())
    s["cost_scaled"] = mm(s[cost_col])
    s["wait_scaled"] = mm(s["grid_wait_yrs"])
    s["score"] = (1 - w_grid) * s["cost_scaled"] + w_grid * s["wait_scaled"]
    s["rank_score"] = s["score"].rank(method="min")
    return s.sort_values("score")
