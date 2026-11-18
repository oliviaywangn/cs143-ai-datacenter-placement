"""Generated findings, methods, dictionaries, and complete offline HTML."""
import base64
import html
import importlib.metadata
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
import markdown
import numpy as np
import pandas as pd
from .config import ROOT, resolve, write_json
from .data import sha, variable_decisions
from .cost import energy

METHODS = """
## Model and accounting

Select one county: minimize sum(x_i C_i), subject to sum(x_i)=1, x_i in {0,1}, and inclusion constraints. Enumeration gives the exact minimum. The broader model replaces C_i with J_i = wC N(C_i) + wH H_i + wT T_i + wW W_i + wD D_i. Weights are nonnegative preference inputs summing to one, not measured importance or budget shares.

IT energy = IT_MW × utilization × calendar hours. Facility electricity = IT energy × PUE. Water liters = IT energy × 1000 × WUE; kgal = liters / 3785.411784. PUE is applied once, and is not applied to IT-based WUE. A PUE/WUE cross-product is an assumption stress test, not proof of achievable cooling designs.

Electricity price = (1-lambda) min_candidate + lambda max_candidate. Endpoints are historical utility candidate extrema, not guaranteed tariffs, probability bounds, or an exhaustive set. Midpoint is an assumption, not an expected value. Retail proxy expenditure is never added to wholesale DAM expenditure. Original input expenditure columns reconcile on their original 100 MW total-facility basis before IT/PUE adjustment.

Acquisition = acres × agricultural land-and-building value. Annual equivalent land expense = acquisition × r/[1-(1+r)^(-n)], or acquisition/n at r=0. Land may retain value in reality; no terminal residual is assumed here. Lease uses acres × observed pasture rent instead of acquisition annualization, on the observed-rent subset only. Construction, taxes, connection, labor, IT equipment, maintenance, insurance, and outage losses are excluded.

Operating subtotal = electricity + water-bill proxy. Annual cost = operating subtotal + annualized land (or rent). The effective commercial water price includes base charges from a 50,000-gallon bill; scaling it to this facility is a relative bill proxy, not a verified marginal tariff. No additional base/sewer charge is invented. WUE=delivered site water is illustrative and compatibility with the survey's billed volume is unverified. Indirect power-generation water is excluded.

## Dollar years and source coverage

Baseline retains water source prices because 2026, mixed, and imputed price years cannot all be harmonized. It must not be described as uniformly 2025 dollars. A separate known-year subset uses verified CPI-U annual averages: 2024=313.689 and 2025=321.943; target price = source price × CPI_target/CPI_source. General CPI purchasing-power conversion does not reconstruct a local tariff history. No full-year 2026 CPI is inferred. Electricity-plus-land-only results are a separate expense definition; incomplete full totals remain unranked.

Water shortage is the median percentage of demand unmet across water user groups in a county in the 2027 State Water Plan projection for 2030. It is not volume-weighted, multi-county groups are repeated, and it does not establish a site's water allocation. Region E water prices rely on one observed county. Land 2025 values are extrapolated; price-imputed water is a source imputation, not a new observation.

## Objectives and normalization

Fixed-reference min-max: N(q)=(q-lower)/(upper-lower). Save a reference version spanning the declared purchase and lease cost envelopes, hold it fixed across scenarios/filters, and reject out-of-envelope values rather than clipping. Constant factors receive 0.5. Percentile sensitivity uses [count(reference<q)+0.5 count(reference=q)]/N against a fixed distribution; it discards gap magnitudes. Different normalization methods are separate experiments.

Hazard H = average of separately normalized inland flood, tornado, ice-storm, wildfire frequencies. Expanded cases add hurricane/coastal flooding with fixed 1/6 subweights and explicit missing penalties 0, 0.5, or 1. Missing is not assumed zero in the primary analysis. Hazard units/vintages are not interchangeable; H is not outage probability or expected damage. Omitting coastal flooding/hurricanes is a material baseline limitation.

Climate T = (1-eta) normalized hot days above 35°C + eta normalized days with county mean daily maximum RH above 80%. Baseline eta=0; 0.25/0.5 are preferences, not cooling physics. Daily maximum humidity does not establish concurrent heat/humidity. PUE/WUE are not inferred from annual summaries, and T does not add another electricity charge.

Water W = normalized short_med_2030. Proximity D = normalized dist_nearest_mapped_km for benefit, or 1-N(distance) for avoidance. Method of that input distance is not verified in available code. Proximity is zero-weight in the principal scenario and does not establish fiber, congestion, customers, or connection access. Population, facility inventory, abatement counts, and generation queues are context, not hidden objectives. No count-based tax savings or generator-to-load capacity inference is made.

If an optional objective is entirely absent, a reduced model removes it and proportionally rescales remaining weights. Partial missing active objectives exclude affected scores rather than filling them with zero. Every reduction is labeled.

## Scenario and robustness definitions

Main sensitivities vary one assumption: price endpoints; PUE 1.15/1.3/1.4; WUE 0.36/0.5/1.8; acres 80/200/400; rate 0/5/10%; horizon 10/20/30; utilization 75/100%. Joint cost grid crosses price/PUE/WUE/acres. These are design assumptions, not statistical confidence intervals. Filters and lease comparisons use common county sets for rank comparisons.

Worst case minimizes max_s C_is (or J_is); minimax regret minimizes max_s [C_is-min_j C_js]. Only the common complete candidate intersection and comparable scenario basis are used. Governing scenario IDs are retained. Pareto dominance requires no worse on every included objective and strictly better on at least one. Equal vectors do not dominate.

Preference simulations use seed 143 and Dirichlet(1,1,1,1) with proximity zero, separately Dirichlet(1,1,1,1,1) for proximity cases. Reuse the configured seed and sample count. Report midranks, split tied winner credit, and fractional remaining slots for top-ten cutoff ties. Rank interval is the 5th–95th percentile of hypothetical preference ranks, not confidence bounds. Absolute tie tolerance is recorded in configuration. FIPS only orders display. No pooled probability of true optimality is claimed.

## Validation, literature, and evidence limits

Implementation correctness, descriptive association, and robustness answer different questions. Existing facilities are not ground-truth optima. Descriptive comparisons use cost/hazard/climate/water only, never facility-derived predictors or proximity. Compare cost-only and equal non-proximity scores with population-only on common counties. Facility capture = credited inventory count selected / total inventory count; county-presence capture uses county inventory>0. Inventories are evaluated separately and not summed. The ec inventory definition remains unverified; label its results accordingly.

There is no independent historical prediction experiment here. Facility dates and aligned historical prices/weather are unavailable. Learning weights would require audited labels, training-only preprocessing, and spatial/time holdouts, including protection against neighboring-label leakage. Feature importance would describe historical prediction rather than appropriate stakeholder preferences.

Literature: Arzumanyan et al. (2025), Geospatial suitability analysis for data center placement, https://doi.org/10.1016/j.scs.2025.106687 ; Vabson et al. (2026), Optimal County-Level Siting, https://arxiv.org/abs/2601.16315. This project adopts transparent weighted criteria and consistent cost accounting, not their fitted weights or a capacity-expansion simulation.

Independent tariffs, serviced industrial property prices, parcel due diligence, available electrical capacity, calibrated cooling designs, long-term climate, water allocations, and fiber access would improve this screening. These are evidence gaps, not invented inputs.
"""


def table(d):
    return d.to_markdown(index=False,floatfmt=",.3f")


def dictionary(c, inputs):
    out=resolve(c["output"])
    records=[]
    exact={
        "annual_cost_usd_year":("USD/year","electricity_cost + water_bill_proxy + annualized_land_or_rent","lower","result"),
        "operating_subtotal_usd_year":("USD/year","electricity + water bill proxy (or electricity only in explicitly labeled no-water case)","lower","result"),
        "electricity_cost_usd_year":("USD/year","IT_MW × utilization × hours × PUE × price","lower","result"),
        "water_cost_usd_year":("USD/year","IT_MWh × 1000 × WUE / 3785.411784 × effective water price","lower","proxy/result"),
        "land_cost_usd_year":("USD/year","acres × value × CRF, or acres × annual rent","lower","proxy/result"),
        "land_acquisition_usd":("USD upfront","acres × agricultural land-and-building value","lower","proxy/result"),
        "facility_energy_mwh":("MWh/year","IT energy × PUE","context","assumption/result"),
        "it_energy_mwh":("MWh/year","IT_MW × utilization × hours","context","assumption/result"),
        "water_liters":("L/year","IT energy MWh × 1000 × WUE","context","assumption/result"),
        "water_kgal":("kgal/year","water_liters / 3785.411784","context","assumption/result"),
        "total_penalty":("dimensionless","sum of five active weighted normalized objectives","lower","index"),
        "suitability_index":("index 0–100","100 × (1-total_penalty); not a probability","higher","index"),
        "cost_rank":("rank","shared minimum-position rank of comparable unrounded annual costs","lower","result"),
        "suitability_rank":("rank","shared minimum-position rank of unrounded total penalties","lower","result"),
        "premium_usd_year":("USD/year","county annual cost - minimum same-scenario eligible annual cost","lower","result"),
        "savings_vs_median_usd_year":("USD/year","median same-scenario eligible annual cost - county cost","higher","result"),
        "win_share":("fraction","split tied wins / simulated preferences","higher","result; not probability of truth"),
        "top10_share":("fraction","fractional top-ten credits / simulations","higher","result; not probability of truth"),
        "worst_regret":("see unit column","max_s(value_i,s - min_j value_j,s), common eligible set","lower","result"),
        "worst_value":("see unit column","max_s value_i,s","lower","result"),
        "median_rank":("rank","median midrank over simulated preference vectors","lower","result"),
        "rank_p05":("rank","5th percentile of simulated midranks; not a confidence limit","lower","result"),
        "rank_p95":("rank","95th percentile of simulated midranks; not a confidence limit","lower","result"),
        "facility_capture":("fraction","fractional top-k inventory count / full common-population inventory count","descriptive","result"),
        "county_presence_capture":("fraction","fractional top-k counties with inventory>0 / common-population counties with inventory>0","descriptive","result"),
        "facility_denominator":("facilities in given inventory","sum of inventory counts over common eligible population","context","result"),
        "presence_denominator":("counties","number of common eligible counties with inventory count>0","context","result"),
        "top10_overlap_fractional":("county credits (0–10)","sum of elementwise minimum of baseline/case fractional top-ten credits on common population","higher","result"),
        "max_common_rank_change":("rank positions","maximum absolute baseline/case shared-rank difference after both reranked on common population","sensitivity","result"),
        "water_price_harmonized":("boolean","source year has verified complete CPI and price converted to configured target year","context","derived flag"),
        "cost_basis":("categorical","expense-component and dollar-year comparability label; never pool different bases","context","derived metadata"),
        "included":("boolean","all required monetary components finite and configured filters satisfied","context","derived flag"),
        "score_included":("boolean","monetary inclusion plus all active objective values available","context","derived flag"),
        "simulation_included":("boolean","complete common set for the sampled active objectives","context","derived flag"),
        "pareto":("boolean","no included county weakly improves every substantive objective and strictly improves one","context","result"),
        "hazard_missing_count":("hazards","count of missing normalized selected hazard inputs before stress-policy substitution","context","derived flag"),
    }
    observed=variable_decisions(inputs,c).set_index("field").to_dict("index")
    for path in sorted(out.glob("*.csv")):
        if path.name == "data_dictionary.csv":
            continue
        d=pd.read_csv(path,nrows=0)
        for field in d:
            if field in exact:
                unit,formula,direction,kind=exact[field]
            elif field.endswith("_penalty"):
                unit,formula,direction,kind="0–1", "fixed-reference normalized objective; see methods for composite/subweights", "lower", "index"
            elif field.endswith("_contribution"):
                unit,formula,direction,kind="dimensionless", "active objective weight × objective penalty", "lower", "index"
            elif field.startswith("weight_") or field in ["cost","hazard","climate","water_shortage","proximity"] and path.name=="weight_samples.csv":
                unit,formula,direction,kind="fraction", "configured or sampled simplex share; sums to one", "preference", "assumption"
            elif field in observed:
                m=observed[field];unit,formula,direction,kind=m["unit"],m["meaning"]+"; "+m["use"],"source-defined",m["use"]
            elif field.endswith("_share"):
                unit,formula,direction,kind="fraction","component annual cost / combined annual cost","context","result"
            elif field.endswith(("_id","_version")) or field in ["scenario_name","family","normalization_method","objective_scope","simulation_scope","land_mode","exclusion_reason","unit","interpretation"]:
                unit,formula,direction,kind="identifier/text",field.replace("_"," ")+"; links to scenario definitions/configuration/reference or describes scope","context","derived metadata"
            elif field.endswith("_index"):
                unit,formula,direction,kind="zero-based scenario position","argmax index into the saved ordered scenario ID list; corresponding scenario ID supplied","context","result"
            elif field.endswith(("_limit","_weight")):
                unit,formula,direction,kind="dimensionless [0,1]","configured exposure ceiling or preference weight","preference","assumption"
            elif field.endswith("_selected"):
                unit,formula,direction,kind="boolean","county attains minimum worst-case value or maximum regret within tolerance","context","result"
            elif field in ["common_counties","counties","feasible_count","scenario_count","k"]:
                unit,formula,direction,kind="count",field.replace("_"," ")+" in stated eligible/feasible/scenario population","context","result"
            else:
                unit,formula,direction,kind="field-specific identifier/count/rank/flag",field.replace("_"," ")+"; see originating scenario/analysis table and methods","context","derived metadata/result"
            records.append({"file":path.name,"field":field,"unit":unit,"formula_or_definition":formula,"direction":direction,"classification":kind})
    dictionary=pd.DataFrame(records);dictionary.to_csv(out/"data_dictionary.csv",index=False)
    text="# Data dictionary\n\nFIPS are strings. USD/year values are partial modeled expenses with cost_basis retained. All ranks use unrounded values.\n\n"
    for file,group in dictionary.groupby("file"):
        text+="## "+file+"\n\n"+table(group.drop(columns="file"))+"\n\n"
    (out/"DATA_DICTIONARY.md").write_text(text)


def build_report(c,d,audit,base,scores):
    out=resolve(c["output"])
    top=base.loc[base.included].nsmallest(20,"annual_cost_usd_year")
    short=scores.loc[scores.suitability_rank.eq(1),["scenario_name","county_name","annual_cost_usd_year","premium_usd_year","objective_scope"]]
    robust=pd.read_csv(out/"cost_robust_selection.csv")
    selected=robust.loc[robust.worst_case_selected|robust.minimax_regret_selected,["county_name","worst_value","worst_regret","worst_case_selected","minimax_regret_selected"]]
    stable=pd.read_csv(out/"ranking_stability.csv")
    leading=stable.loc[stable.scenario_name.eq("equal_nonproximity")].nlargest(10,"top10_share")
    cost_scen=pd.read_csv(out/"cost_scenario_results.csv",low_memory=False)
    harmonized=cost_scen.loc[cost_scen.scenario_name.eq("known_water_years_harmonized")&cost_scen.included]
    energy_values=energy(c)
    winner=top.iloc[0] if len(top) else None
    status=[{"deliverable":"Input audit, cost pipeline, cost scenarios, joint robust selection", "status":"complete","limitation":"partial costs/proxies; see audit"},
        {"deliverable":"Statewide water-inclusive ranking", "status":"complete" if c['include_water'] and int(base.included.sum())==len(d) else "reduced-scope due to missing evidence", "limitation":f"{int(base.included.sum())} comparable rows; expense basis {base.cost_basis.iloc[0]}; water not uniformly harmonized dollars"},
        {"deliverable":"Uniform 2025-dollar water-inclusive statewide ranking","status":"reduced-scope due to missing evidence","limitation":f"{len(harmonized)} known-year county prices can be harmonized; 2026 incomplete, mixed/imputed years unresolved"},
        {"deliverable":"County choropleth", "status":"complete" if (resolve(c['reference'])/'texas_counties_2025.geojson').exists() else "blocked", "limitation":"official Census polygons; fallback points do not satisfy choropleth"},
        {"deliverable":"Preference scenarios, simulations, Pareto, constraints, descriptive comparisons","status":"complete" if scores.objective_scope.eq("full").all() else "reduced-scope due to missing evidence","limitation":"illustrative preferences, not accuracy/causal inference"},
        {"deliverable":"Report and local dashboard","status":"complete","limitation":"test/interaction results recorded in verification handoff"}]
    pd.DataFrame(status).to_csv(out/"completion_status.csv",index=False)
    summary=(f"Baseline selects **{winner.county_name}**, with partial modeled annual cost **${winner.annual_cost_usd_year:,.0f}/year**. "
             f"Electricity ${winner.electricity_cost_usd_year:,.0f}, water-bill proxy ${winner.water_cost_usd_year:,.0f}, annualized land ${winner.land_cost_usd_year:,.0f}. " if winner is not None else "No comparable baseline county; see audit. ")
    summary+=f"{int(base.included.sum())}/{len(d)} counties have comparable baseline totals. Water prices remain in mixed source-year dollars; this is not a uniformly {c['dollar_year']}-dollar ranking. "
    summary+=f"There are {cost_scen.scenario_id.nunique()} unique cost cases, including the 81-member default price/PUE/WUE/acreage grid. Rankings do not verify site feasibility."
    text="# Texas county data-center screening\n\n## Executive findings\n\n"+summary+"\n\n"
    text+=f"Configuration: {json.dumps({k:c[k] for k in ['year','it_mw','utilization','pue','wue','acres','rate','horizon','water_mode','land_mode']})}.\n\n"
    text+=f"IT energy {energy_values['it_energy_mwh']:,.0f} MWh/year; facility electricity {energy_values['facility_energy_mwh']:,.0f} MWh/year; site water proxy {energy_values['water_liters']:,.0f} L/year.\n\n"
    cols=["county_name","annual_cost_usd_year","electricity_cost_usd_year","water_cost_usd_year","land_cost_usd_year","premium_usd_year","proxy_state_fallback_used","proxy_candidate_coverage_incomplete","price_imputed"]
    text+="## Twenty lowest modeled costs\n\n"+table(top[cols])+"\n\n"
    text+="Savings and premiums use the same scenario population. Electricity dominates baseline totals; do not inflate land's contribution by independently normalizing it. Equal utility candidates can have identical electricity estimates across counties, so small water/land differences may decide ranks. Source precision does not imply tariff certainty.\n\n"
    text+="## Broader preferences and annual premiums\n\n"+table(short)+"\n\n"
    text+="## Cost robustness over comparable joint cases\n\n"+table(selected)+"\n\n"
    text+="## Preference stability (non-proximity simplex)\n\n"+table(leading[["county_name","top10_share","win_share","median_rank","rank_p05","rank_p95"]])+"\n\n"
    text+="## Coverage and dollar-year findings\n\n"
    text+=f"Known-year harmonized subset: {len(harmonized)} counties. Observed pasture-rent subset: {int(d.rent_pasture_usd_per_acre.notna().sum())}. Water source-year counts: {d.price_year.value_counts().to_dict() if 'price_year' in d else 'unavailable'}.\n\n"
    text+="\n".join("- "+warning for warning in audit["warnings"])+"\n\n"
    if (out/"quality_tier_summary.csv").exists():
        text+="### Quality tiers (overlapping groups, not objective terms)\n\n"+table(pd.read_csv(out/"quality_tier_summary.csv"))+"\n\n"
    text+=METHODS
    text+="\n## Completion status\n\n"+table(pd.DataFrame(status))+"\n\n"
    comparison_path=out/'scenario_weights_and_winners.csv'
    if comparison_path.exists():
        text+="## Scenario weights and best counties\n\n"+table(pd.read_csv(comparison_path))+"\n\n"
        text+="Weights are percentages and illustrative preferences. Cost combines electricity, water-bill proxy, and annualized land. Water shortage is a separate nonmonetary penalty. Humidity scenarios change the climate mixture; expanded-hazard scenarios change missing-value penalties; percentile changes normalization. The dollar map below shows baseline annual cost, not every preference scenario simultaneously.\n\n"
        text+="![Baseline annual cost map](figures/annual_cost_map.png)\n\n"
    text+="## Figure gallery\n\n"
    figs=sorted((out/"figures").glob("*.png"))
    for fig in figs:
        text+=f"### {fig.stem.replace('_',' ').title()}\n\n![{fig.stem}](figures/{fig.name})\n\n"
    (out/"REPORT.md").write_text(text)
    html_text=markdown.markdown(text,extensions=["tables","fenced_code"])
    for fig in figs:
        html_text=html_text.replace("figures/"+fig.name,"data:image/png;base64,"+base64.b64encode(fig.read_bytes()).decode())
    page="<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width'><title>Texas county screening</title><style>body{max-width:1150px;margin:40px auto;padding:0 20px;font:16px/1.6 system-ui;color:#183047}table{display:block;overflow:auto;border-collapse:collapse;font-size:12px}td,th{border:1px solid #ccd;padding:7px}th{background:#eef3f8}img{max-width:100%}h2{margin-top:2em}code{overflow-wrap:anywhere}</style><body>"+html_text+"</body></html>"
    (out/"REPORT.html").write_text(page)
    (out/"PRESENTATION_OUTLINE.md").write_text("""# Presentation outline

1. Question and assumptions: same 100 MW IT facility; distinguish county screening from parcel feasibility.
2. Data and cost model: source-year water caveat, operating subtotal, annualized land; show cost_components and data_quality.
3. Cost findings: annual_cost_map and top10_cost; quote actual dollar differences and flags from REPORT.
4. Sensitivity: cost_sensitivities and sensitivity_rank_heatmap; explain changing winners versus stable candidates.
5. Preferences and premiums: preference maps/contributions; show the annual premium over the cost minimum.
6. Trade-offs: pareto_projection and cost_constraint_curve; distinguish projection from two-objective frontier.
7. Robustness versus accuracy: ranking_stability, cost_weight_sweep, descriptive_validation; no claim of true optimality.
8. Limitations and next evidence: actual tariffs, bulk-water contracts, serviced parcels, capacity, and independent development labels.
""")
    dictionary(c,d)
    return status


def manifest(c,audit):
    out=resolve(c["output"])
    try:
        rev=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    except (subprocess.CalledProcessError,FileNotFoundError):
        rev="unavailable"
    sources={k:v["sha256"] for k,v in audit["sources"].items()}
    code={str(p.relative_to(ROOT)):sha(p) for p in sorted((ROOT/"county_siting").glob("*.py"))}
    refs={str(p.relative_to(ROOT)):sha(p) for p in resolve(c["reference"]).glob("*") if p.is_file()}
    packages={p:importlib.metadata.version(p) for p in ["numpy","pandas","matplotlib","geopandas","plotly","streamlit","pyyaml"]}
    write_json(out/"run_manifest.json",{"created_utc":datetime.now(timezone.utc).isoformat(),"configuration":c,
        "code_revision":rev,"code_hashes":code,"source_hashes":sources,"reference_hashes":refs,"package_versions":packages,
        "python_version":sys.version,"requirements_lock_sha256":sha(ROOT/"requirements.lock") if (ROOT/"requirements.lock").exists() else None,
        "outputs":{str(p.relative_to(out)):sha(p) for p in sorted(out.rglob("*")) if p.is_file() and p.name!="run_manifest.json"},
        "seed":c["seed"],"note":"Manifest excludes itself. Numeric results deterministic; figure/HTML timestamps may vary."})
