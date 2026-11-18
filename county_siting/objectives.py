"""Fixed-reference objectives, Pareto dominance, and preference evaluation."""
from itertools import product
import numpy as np
import pandas as pd
from .config import variant, identity
from .cost import costs, rank_with_ties
from .data import HAZARDS, EXTRA_HAZARDS

OBJECTIVES = ["cost", "hazard", "climate", "water_shortage", "proximity"]
HEAT = "days_tmax_above_35c"
HUMIDITY = "gridmet_2025_days_county_mean_daily_max_rh_above_80pct"


def reference(d, c):
    envelope = c["envelope"]
    # Cost is monotone in these parameters for nonnegative input prices/values.
    low = {key: min(vals) for key, vals in envelope.items()}
    high = {key: max(vals) for key, vals in envelope.items()}
    low["horizon"], high["horizon"] = max(envelope["horizon"]), min(envelope["horizon"])
    cases = [costs(d, variant(c, **params, land_mode=mode)) for params in [low, high] for mode in ["purchase", "lease"]]
    columns = [HEAT, HUMIDITY, "short_med_2030", "dist_nearest_mapped_km"] + [h + "_annualized_frequency" for h in HAZARDS + EXTRA_HAZARDS]
    ref = {"envelope": envelope, "source_population": "all canonical counties; fixed across candidate filters", "features": {}}
    base = costs(d, c)
    values = pd.concat([x.annual_cost_usd_year for x in cases]).dropna()
    if not len(values):
        raise ValueError("No comparable monetary totals for normalization; restore missing cost inputs or select an explicitly reduced expense basis")
    ref["features"]["annual_cost_usd_year"] = {"lower": float(values.min()), "upper": float(values.max()),
        "distribution": sorted(base.annual_cost_usd_year.dropna().astype(float).tolist()), "basis": base.cost_basis.iloc[0]}
    for col in columns:
        x = d[col].dropna() if col in d else pd.Series(dtype=float)
        ref["features"][col] = {"lower": float(x.min()) if len(x) else None, "upper": float(x.max()) if len(x) else None,
                                 "distribution": sorted(x.astype(float).tolist()), "constant": bool(len(x) and x.nunique() == 1)}
    ref["version"] = identity(ref)
    return ref


def normalize(values, spec, method="minmax"):
    x = np.asarray(values, dtype=float)
    result = np.full(x.shape, np.nan)
    good = np.isfinite(x)
    if spec["lower"] is None:
        return result
    if method == "percentile":
        r = np.asarray(spec["distribution"])
        result[good] = (np.searchsorted(r, x[good], side="left") + np.searchsorted(r, x[good], side="right")) / (2 * len(r))
    elif spec["upper"] == spec["lower"]:
        result[good] = 0.5
    else:
        result[good] = (x[good]-spec["lower"]) / (spec["upper"]-spec["lower"])
        if ((result[good] < -1e-9) | (result[good] > 1+1e-9)).any():
            raise ValueError("Value outside saved normalization envelope: explicitly create a new reference version")
    return result


def pareto(matrix):
    x = np.asarray(matrix, dtype=float)
    result = np.zeros(len(x), dtype=bool)
    good = np.isfinite(x).all(axis=1)
    idx = np.flatnonzero(good)
    for i in idx:
        result[i] = not np.any(np.all(x[idx] <= x[i], axis=1) & np.any(x[idx] < x[i], axis=1))
    return result


def score(d, c, ref):
    o = costs(d, c)
    def n(col):
        values = o[col] if col in o else np.full(len(o), np.nan)
        return normalize(values, ref["features"][col], c["normalization"])
    o["cost_penalty"] = n("annual_cost_usd_year")
    hs = HAZARDS + (EXTRA_HAZARDS if c["hazard_set"] == "six" else [])
    subweights = c.get("hazard_weights") or [1/len(hs)] * len(hs)
    if len(subweights) != len(hs) or min(subweights) < 0 or not np.isclose(sum(subweights), 1):
        raise ValueError("Hazard subweights must match hazard set and sum to one")
    hz = np.stack([n(h + "_annualized_frequency") for h in hs], axis=1)
    o["hazard_missing_count"] = np.isnan(hz).sum(axis=1)
    # Missing primary hazards cannot silently become zero. Six-hazard stress policy explicit.
    if c["hazard_set"] == "six":
        hz = np.where(np.isnan(hz), c["hazard_missing_penalty"], hz)
    o["hazard_penalty"] = hz @ np.asarray(subweights)
    o["climate_penalty"] = n(HEAT) if c["humidity_share"] == 0 else (1-c["humidity_share"]) * n(HEAT) + c["humidity_share"] * n(HUMIDITY)
    o["water_shortage_penalty"] = n("short_med_2030")
    o["proximity_penalty"] = n("dist_nearest_mapped_km")
    if c["proximity"] == "avoidance":
        o["proximity_penalty"] = 1 - o.proximity_penalty
    weights = np.asarray(c["weights"], dtype=float).copy()
    unavailable = []
    for j, k in enumerate(OBJECTIVES):
        if o[k + "_penalty"].isna().all() and weights[j] > 0:
            weights[j] = 0
            unavailable.append(k)
    if weights.sum() == 0:
        raise ValueError("No available active objectives")
    weights /= weights.sum()
    o["objective_scope"] = "full" if not unavailable else "reduced_without_" + "_".join(unavailable)
    o["total_penalty"] = 0.0
    for k, w in zip(OBJECTIVES, weights):
        o[k + "_contribution"] = o[k + "_penalty"] * w if w else 0.0
        o["total_penalty"] += o[k + "_contribution"]
        o["weight_" + k] = w
    o["score_included"] = o.included & o.total_penalty.notna()
    o["total_penalty"] = o.total_penalty.where(o.score_included)
    o["suitability_index"] = 100 * (1 - o.total_penalty)
    o["suitability_rank"] = rank_with_ties(o.total_penalty, c["tie_tolerance"])
    active = [k + "_penalty" for k, w in zip(OBJECTIVES, weights) if w > 0]
    # Full substantive four-objective frontier when available, even in cost-only case.
    pareto_cols = [k + "_penalty" for k in OBJECTIVES[:4] if o[k + "_penalty"].notna().any()]
    if weights[-1] > 0:
        pareto_cols.append("proximity_penalty")
    o["pareto"] = False
    ok = o.included & o[pareto_cols].notna().all(axis=1)
    o.loc[ok, "pareto"] = pareto(o.loc[ok, pareto_cols])
    o["normalization_version"] = ref["version"]
    o["normalization_method"] = c["normalization"]
    return o
