"""Scenario enumeration, descriptive benchmarks, and preference robustness."""
from itertools import product
import numpy as np
import pandas as pd
from .config import resolve, variant, identity, write_json
from .cost import costs, rank_with_ties
from .objectives import score, reference, OBJECTIVES

PRIORITIES = {
    "cost_only": [1, 0, 0, 0, 0],
    "equal_nonproximity": [.25, .25, .25, .25, 0],
    "cost_priority": [.6, .15, .1, .15, 0],
    "hazard_priority": [.2, .55, .1, .15, 0],
    "climate_priority": [.2, .15, .5, .15, 0],
    "water_priority": [.2, .15, .1, .55, 0],
    "proximity_emphasis": [.3, .15, .1, .15, .3],
}
FLAGS = ["proxy_state_fallback_used", "proxy_candidate_coverage_incomplete", "proxy_single_priced_utility",
         "proxy_facility_exceeds_all_candidate_industrial_sales", "price_imputed", "price_year", "county_ercot_affiliation_proxy"]


def compact(frame):
    keep = ["county_fips", "county_name", "representative_latitude", "representative_longitude", "scenario_id", "scenario_name", "family", "included", "score_included",
            "cost_basis", "land_mode", "objective_scope", "normalization_version", "normalization_method",
            "electricity_price_usd_per_mwh", "water_price_used_usd_kgal", "land_acquisition_usd", "operating_subtotal_usd_year",
            "annual_cost_usd_year", "cost_rank", "premium_usd_year", "savings_vs_median_usd_year", "exclusion_reason",
            "total_penalty", "suitability_index", "suitability_rank", "pareto", "hazard_missing_count"]
    keep += [col for col in frame if col.endswith(("_cost_usd_year", "_share", "_penalty", "_contribution")) or col.startswith("weight_")]
    return frame[list(dict.fromkeys(k for k in keep + FLAGS if k in frame))].copy()


def attach(frame, c, name, family):
    frame = frame.copy()
    frame["scenario_id"] = identity(c)
    frame["scenario_name"] = name
    frame["family"] = family
    return frame


def cost_configs(c):
    cases = [("baseline", "baseline", c)]
    for key in ["price_lambda", "pue", "wue", "acres", "rate", "horizon", "utilization"]:
        for value in c["envelope"][key]:
            if value != c[key]:
                cases.append((f"{key}_{value}", "one_at_a_time", variant(c, **{key: value})))
    for changes, name in [({"land_mode": "lease"}, "lease_observed"),
                          ({"exclude_fallback": True}, "no_state_fallback"),
                          ({"water_mode": "harmonized"}, "known_water_years_harmonized"),
                          ({"include_water": False}, "electricity_land_only"),
                          ({"ercot_view": "reported"}, "ercot_affiliation_reported"),
                          ({"ercot_view": "only"}, "ercot_affiliation_only")]:
        cases.append((name, "coverage_or_basis", variant(c, **changes)))
    for lam, pue, wue, acres in product(*[c["envelope"][k] for k in ["price_lambda", "pue", "wue", "acres"]]):
        cases.append((f"joint_{lam}_{pue}_{wue}_{acres}", "joint_cost", variant(c, price_lambda=lam, pue=pue, wue=wue, acres=acres)))
    # One numerical configuration has one ID; joint membership preserved separately below.
    return cases


def fractional_top(values, k, tolerance=1e-8):
    v = np.asarray(values, dtype=float)
    good = np.isfinite(v)
    credit = np.zeros(len(v))
    k = min(k, good.sum())
    if not k:
        return credit
    threshold = np.sort(v[good])[k-1]
    below = good & (v < threshold - tolerance)
    tied = good & (np.abs(v-threshold) <= tolerance)
    credit[below] = 1
    credit[tied] = (k-below.sum()) / tied.sum()
    return credit


def robust(matrix, labels, family, unit, tolerance=1e-8):
    """Rows counties, columns comparable scenarios; complete intersection only."""
    x = np.asarray(matrix, float)
    good = np.isfinite(x).all(axis=1)
    result = labels.copy()
    result["family"] = family
    result["unit"] = unit
    result["comparable_included"] = good
    result["scenario_count"] = x.shape[1]
    for key in ["worst_value", "worst_regret", "worst_scenario_index", "regret_scenario_index"]:
        result[key] = np.nan
    result["worst_case_selected"] = False
    result["minimax_regret_selected"] = False
    if good.any():
        y = x[good]
        regret = y - y.min(axis=0)
        worst, wr = y.max(axis=1), regret.max(axis=1)
        result.loc[good, "worst_value"] = worst
        result.loc[good, "worst_regret"] = wr
        result.loc[good, "worst_scenario_index"] = y.argmax(axis=1)
        result.loc[good, "regret_scenario_index"] = regret.argmax(axis=1)
        result.loc[good, "worst_case_selected"] = worst <= worst.min() + tolerance
        result.loc[good, "minimax_regret_selected"] = wr <= wr.min() + tolerance
    return result


def run_cost(d, c):
    out = resolve(c["output"]); out.mkdir(parents=True, exist_ok=True)
    base = attach(costs(d, c), c, "baseline", "baseline")
    base.sort_values(["cost_rank", "county_fips"]).to_csv(out / "annual_cost_rankings.csv", index=False)
    tiers=[]
    for flag in ["proxy_state_fallback_used","proxy_candidate_coverage_incomplete","proxy_single_priced_utility","price_imputed"]:
        if flag not in base:
            continue
        for state in [False,True]:
            subset=base.loc[base.included & base[flag].eq(state).fillna(False)]
            tiers.append({"flag":flag,"flag_value":state,"counties":len(subset),
                "minimum_cost":subset.annual_cost_usd_year.min(),"median_cost":subset.annual_cost_usd_year.median(),
                "maximum_cost":subset.annual_cost_usd_year.max(),"baseline_top10_count":int(subset.cost_rank.le(10).sum())})
    pd.DataFrame(tiers).to_csv(out/"quality_tier_summary.csv",index=False)
    frames, definitions, configs, joint = [], [], {}, []
    for name, family, cfg in cost_configs(c):
        sid = identity(cfg)
        if family == "joint_cost":
            joint.append(sid)
        if sid not in configs:
            configs[sid] = cfg
            frame = attach(costs(d, cfg), cfg, name, family)
            frames.append(compact(frame))
            definitions.append({"scenario_id": sid, "scenario_name": name, "family": family, **{k: v for k, v in cfg.items() if k not in ["sources", "envelope"]}})
    results = pd.concat(frames, ignore_index=True)
    results.to_csv(out / "cost_scenario_results.csv", index=False)
    pd.DataFrame(definitions).to_csv(out / "scenario_definitions.csv", index=False)
    summary = []
    b = base.set_index("county_fips")
    for sid, case in results.groupby("scenario_id", sort=False):
        case = case.set_index("county_fips")
        common = b.included & case.included
        br = rank_with_ties(b.annual_cost_usd_year.where(common), c["tie_tolerance"])
        cr = rank_with_ties(case.annual_cost_usd_year.where(common), c["tie_tolerance"])
        name = case.scenario_name.iloc[0]
        winners = case.index[case.cost_rank.eq(1)].tolist()
        summary.append({"scenario_id": sid, "scenario_name": name, "common_counties": int(common.sum()),
            "winner_fips": "|".join(winners), "min_cost": float(case.loc[case.included, "annual_cost_usd_year"].min()) if case.included.any() else None,
            "top10_overlap_fractional": float(np.minimum(fractional_top(b.annual_cost_usd_year.where(common),10), fractional_top(case.annual_cost_usd_year.where(common),10)).sum()),
            "max_common_rank_change": float((br-cr).abs().max()) if common.any() else None})
    pd.DataFrame(summary).to_csv(out / "sensitivity_summary.csv", index=False)
    results.loc[results.cost_rank.le(20)].to_csv(out / "scenario_shortlists.csv", index=False)
    selected = list(dict.fromkeys(joint))
    matrix = []
    for sid in selected:
        case = results.loc[results.scenario_id.eq(sid)].set_index("county_fips").reindex(d.county_fips)
        matrix.append(case.annual_cost_usd_year.where(case.included).to_numpy())
    r = robust(np.array(matrix).T, d[["county_fips", "county_name"]], "purchase_joint_price_pue_wue_acres", "USD/year", c["tie_tolerance"])
    if len(matrix):
        for col in ["worst_scenario", "regret_scenario"]:
            idx = r[col + "_index"]
            r[col + "_id"] = idx.map(lambda v: selected[int(v)] if pd.notna(v) else "")
    r.to_csv(out / "cost_robust_selection.csv", index=False)
    write_json(out / "cost_scenario_configs.json", configs)
    return base, results, configs, selected


def preference_cases(c):
    cases = [(name, variant(c, weights=w)) for name,w in PRIORITIES.items()]
    cases += [("proximity_avoidance", variant(c, weights=PRIORITIES["proximity_emphasis"], proximity="avoidance"))]
    cases += [(f"humidity_{eta}", variant(c, humidity_share=eta)) for eta in [.25,.5]]
    cases += [(f"expanded_hazards_missing_{value}", variant(c, hazard_set="six", hazard_missing_penalty=value)) for value in [0,.5,1]]
    cases += [("percentile", variant(c, normalization="percentile")),
              ("without_water_shortage", variant(c, weights=[1/3,1/3,1/3,0,0]))]
    return cases


def comparison_configs(c):
    """Named table scenarios share cost inputs but own their non-cost definitions."""
    baseline=variant(c,weights=PRIORITIES['equal_nonproximity'],hazard_set='four',
                     hazard_missing_penalty=.5,humidity_share=0,proximity='benefit',normalization='minmax')
    return dict(preference_cases(baseline))


def scenario_summary(d, c, ref):
    """All named preferences at current cost settings, with explicit actual weights."""
    rows=[]
    for name,cfg in comparison_configs(c).items():
        f=score(d,cfg,ref)
        winners=f.loc[f.suitability_rank.eq(1)]
        record={'Scenario':name}
        for k,label in zip(OBJECTIVES,['Cost (%)','Hazard (%)','Climate (%)','Water shortage (%)','Proximity (%)']):
            record[label]=float(f['weight_'+k].iloc[0])*100
        record['Best county']='; '.join(winners.county_name) if len(winners) else 'No eligible county'
        record['Annual cost ($/year)']=float(winners.annual_cost_usd_year.iloc[0]) if len(winners) else np.nan
        rows.append(record)
    return pd.DataFrame(rows)


def stability(frame, c, dimensions=4):
    active = OBJECTIVES[:dimensions] if dimensions == 4 else OBJECTIVES
    cols = [k + "_penalty" for k in active]
    ok = frame.included & frame[cols].notna().all(axis=1)
    # Missing an entire optional objective: explicitly sample reduced simplex.
    available = [col for col in cols if frame[col].notna().any()]
    ok = frame.included & frame[available].notna().all(axis=1)
    rng = np.random.default_rng(c["seed"])
    samples = rng.dirichlet(np.ones(len(available)), size=c["simulations"])
    weights = pd.DataFrame(0., index=range(len(samples)), columns=OBJECTIVES)
    weights[[x.replace("_penalty", "") for x in available]] = samples
    output = frame[["county_fips", "county_name"]].copy()
    output["simulation_included"] = ok
    for col in ["win_share", "top10_share", "median_rank", "rank_p05", "rank_p95"]:
        output[col] = np.nan
    if not ok.any():
        return output, weights
    x = frame.loc[ok, available].to_numpy(float)
    scores = x @ samples.T
    order = np.argsort(scores, axis=0, kind="stable")
    ranks = np.empty_like(scores)
    np.put_along_axis(ranks, order, np.broadcast_to(np.arange(1,len(x)+1)[:,None], order.shape), axis=0)
    ordered = np.take_along_axis(scores, order, axis=0)
    tied_columns = np.flatnonzero((np.diff(ordered, axis=0) <= c["tie_tolerance"]).any(axis=0))
    for j in tied_columns:
        ranks[:,j] = rank_with_ties(scores[:,j], c["tie_tolerance"], "average").to_numpy()
    winner = scores <= scores.min(axis=0) + c["tie_tolerance"]
    wins = (winner / winner.sum(axis=0)).mean(axis=1)
    top = np.zeros_like(scores)
    for j in range(len(samples)):
        top[:,j] = fractional_top(scores[:,j], 10, c["tie_tolerance"])
    output.loc[ok, "win_share"] = wins
    output.loc[ok, "top10_share"] = top.mean(axis=1)
    output.loc[ok, "median_rank"] = np.median(ranks,axis=1)
    output.loc[ok, "rank_p05"] = np.quantile(ranks,.05,axis=1)
    output.loc[ok, "rank_p95"] = np.quantile(ranks,.95,axis=1)
    output["simulation_scope"] = "+".join(available)
    return output, weights


def constraints(base, tol=1e-8):
    rows = []
    d = base.loc[base.included].copy()
    for h in np.linspace(0,1,21):
        for climate,water in [(1.,1.),(.5,.5)]:
            allowed = d.hazard_penalty.le(h) & d.climate_penalty.le(climate)
            if d.water_shortage_penalty.notna().any():
                allowed &= d.water_shortage_penalty.le(water)
            v = d.loc[allowed]
            minimum = v.annual_cost_usd_year.min()
            rows.append({"hazard_limit": h,"climate_limit": climate,"water_limit":water,"feasible_count":len(v),
                "selected_counties":"|".join(v.loc[v.annual_cost_usd_year.le(minimum+tol),"county_name"]),
                "annual_cost_usd_year": minimum,"premium_usd_year":minimum-d.annual_cost_usd_year.min()})
    return pd.DataFrame(rows)


def descriptive(d, c, ref):
    cfg = variant(c, weights=[.25,.25,.25,.25,0])
    b = score(d,cfg,ref)
    models = {"cost_only": b.annual_cost_usd_year.where(b.included), "equal_nonproximity": b.total_penalty,
              "population_only": -b.get("population",pd.Series(np.nan,index=b.index))}
    records = []
    for inventory in ["mapped_facility_count", "named_campus_count", "ec_facility_count"]:
        if inventory not in b:
            continue
        for k in [5,10,20,50]:
            common = b.included & b[inventory].notna()
            for v in models.values():
                common &= v.notna()
            for name,values in models.items():
                credit = fractional_top(values.where(common),k,c["tie_tolerance"])
                labels = b[inventory].fillna(0).where(common,0).to_numpy()
                records.append({"inventory":inventory,"model":name,"k":k,"counties":int(common.sum()),
                    "facility_denominator":float(labels.sum()),"presence_denominator":int((labels>0).sum()),
                    "facility_capture":float(credit @ labels / labels.sum()) if labels.sum() else np.nan,
                    "county_presence_capture":float(credit @ (labels>0) / (labels>0).sum()) if (labels>0).sum() else np.nan,
                    "interpretation":"descriptive; inventory coverage/vintage uncertain; ec meaning unverified"})
    return pd.DataFrame(records,columns=["inventory","model","k","counties","facility_denominator","presence_denominator","facility_capture","county_presence_capture","interpretation"])


def run_suitability(d, c, configs=None, joint=None):
    out=resolve(c["output"]);out.mkdir(parents=True,exist_ok=True)
    ref=reference(d,c); write_json(out/"normalization_reference.json",ref)
    cases=[]; defs=[]; frames={}
    for name,cfg in preference_cases(c):
        f=attach(score(d,cfg,ref),cfg,name,"preference")
        frames[name]=f;cases.append(compact(f))
        defs.append({"scenario_id":identity(cfg),"scenario_name":name,**{k:cfg[k] for k in ["weights","hazard_set","hazard_missing_penalty","humidity_share","normalization","proximity"]}})
    all_scores=pd.concat(cases,ignore_index=True)
    all_scores.to_csv(out/"county_suitability_scores.csv",index=False)
    scenario_summary(d,c,ref).to_csv(out/'scenario_weights_and_winners.csv',index=False)
    pd.DataFrame(defs).to_csv(out/"preference_scenario_definitions.csv",index=False)
    all_scores.loc[all_scores.pareto].to_csv(out/"pareto_counties.csv",index=False)
    base=frames["equal_nonproximity"]
    constraints(base,c["tie_tolerance"]).to_csv(out/"cost_constraint_tradeoffs.csv",index=False)
    descriptive(d,c,ref).to_csv(out/"descriptive_validation_metrics.csv",index=False)
    stability_frames=[];sample_frames=[]
    for name,dimensions in [("equal_nonproximity",4),("proximity_emphasis",5),("proximity_avoidance",5),("percentile",4),("expanded_hazards_missing_0.5",4)]:
        f,w=stability(frames[name],c,dimensions)
        f["scenario_name"]=name;w["scenario_name"]=name
        stability_frames.append(f); sample_frames.append(w)
    pd.concat(stability_frames,ignore_index=True).to_csv(out/"ranking_stability.csv",index=False)
    pd.concat(sample_frames,ignore_index=True).drop_duplicates().to_csv(out/"weight_samples.csv",index=False)
    sweep=[]
    for wc in np.linspace(0,1,101):
        cfg=variant(c,weights=[float(wc),*(float((1-wc)/3) for _ in range(3)),0])
        f=score(d,cfg,ref)
        best=f.loc[f.suitability_rank.eq(1)]
        for _,row in best.iterrows():
            sweep.append({"cost_weight":wc,"county_fips":row.county_fips,"county_name":row.county_name,
                "annual_cost_usd_year":row.annual_cost_usd_year,"total_penalty":row.total_penalty})
    pd.DataFrame(sweep).to_csv(out/"cost_weight_sweep.csv",index=False)
    if configs is not None:
        matrices={name:[] for name in ["equal_nonproximity","cost_priority"]}
        for sid in joint:
            cfg=configs[sid]
            f=score(d,cfg,ref)
            for name in matrices:
                w=np.array(PRIORITIES[name])
                m=f[[k+"_penalty" for k in OBJECTIVES]].to_numpy(float)
                w[~np.isfinite(m).any(axis=0)]=0
                w/=w.sum()
                # Avoid 0 * NaN poisoning inactive dimensions.
                matrices[name].append((m[:,w>0]@w[w>0]).astype(float))
                matrices[name][-1][~f.included]=np.nan
        result=[]
        for name,cols in matrices.items():
            r=robust(np.array(cols).T,d[["county_fips","county_name"]],name,"normalized penalty",c["tie_tolerance"])
            for col in ["worst_scenario", "regret_scenario"]:
                r[col+"_id"]=r[col+"_index"].map(lambda v:joint[int(v)] if pd.notna(v) else "")
            result.append(r)
        pd.concat(result,ignore_index=True).to_csv(out/"suitability_robust_selection.csv",index=False)
    return base, all_scores, ref
