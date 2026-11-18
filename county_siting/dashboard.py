"""Run: streamlit run county_siting/dashboard.py (from repository root)."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
import yaml
from county_siting.config import load_config, variant
from county_siting.data import load_inputs
from county_siting.cost import costs
from county_siting.objectives import reference, score, OBJECTIVES
from county_siting.visuals import interactive_map
from county_siting.analysis import scenario_summary, comparison_configs

st.set_page_config(page_title="Texas county data-center screening",layout="wide")
st.title("Texas county data-center screening")
st.caption("Partial modeled expenses and explicit preferences. County screening does not verify a parcel or a 130 MW connection.")
base=load_config();d,audit=load_inputs(base)
water_available=d.price_per_kgal.notna().any()
if not water_available:
    base=variant(base,include_water=False)
    st.warning("Water prices are unavailable. Cost results explicitly exclude water; restore sources.water to enable water-inclusive totals.")
ref=reference(d,base)
with st.sidebar:
    st.header("Facility and cost assumptions")
    pue=st.slider("PUE",1.15,1.4,1.3,0.05)
    wue=st.slider("WUE (L/kWh IT)",0.36,1.8,0.5,0.01)
    util=st.selectbox("IT utilization",[1.0,.75])
    price=st.selectbox("Electricity case",["Midpoint assumption","Minimum candidate","Maximum candidate"])
    acres=st.slider("Acres",80,400,200,10)
    mode=st.selectbox("Land mode",["purchase","lease"])
    rate=st.selectbox("Discount rate",[.05,0.,.1])
    horizon=st.selectbox("Horizon (years)",[20,10,30])
    water=st.selectbox("Water accounting",["source_year_proxy","harmonized","exclude_water"])
    exclude=st.checkbox("Exclude statewide electricity fallback")
    affiliation=st.selectbox("ERCOT-affiliation screen (not electrical coverage)",["all","reported","only"])
    observed_water=st.checkbox("Observed water prices only")
    no_single=st.checkbox("Exclude single-priced-utility counties")
    broad=st.checkbox("Broader objectives")
    norm=st.selectbox("Normalization",["minmax","percentile"])
    hz=st.selectbox("Hazards",["four","six"])
    missing=st.selectbox("Missing hazard penalty",[.5,0.,1.])
    eta=st.selectbox("Humidity share",[0.,.25,.5])
    proximity=st.selectbox("Proximity preference",["benefit","avoidance"])
    st.caption("Broader weights must sum to 100. These are preferences, not fitted truths.")
    weights=[st.number_input(k.title()+" weight (%)",min_value=0,max_value=100,value=(25 if k!="proximity" else 0),step=5) for k in OBJECTIVES]
    refresh=st.button("Recompute from current source files")
try:
    cfg=variant(base,pue=pue,wue=wue,utilization=util,price_lambda={"Midpoint assumption":.5,"Minimum candidate":0,"Maximum candidate":1}[price],
        acres=acres,land_mode=mode,rate=rate,horizon=horizon,water_mode="harmonized" if water=="harmonized" else "source_year_proxy",
        include_water=water!="exclude_water" and bool(water_available),exclude_fallback=exclude,ercot_view=affiliation,normalization=norm,hazard_set=hz,
        hazard_missing_penalty=missing,humidity_share=eta,proximity=proximity,
        observed_water_only=observed_water,exclude_single_utility=no_single,
        weights=[v/100 for v in weights] if broad and not st.session_state.get('selected_named_scenario') else [1.,0,0,0,0])
    current=d.copy()
    f=score(current,cfg,ref) if broad else costs(current,cfg)
    if broad:
        from county_siting.cost import rank_with_ties
        f["score_included"] &= f.included
        f["total_penalty"]=f.total_penalty.where(f.included)
        f["suitability_rank"]=rank_with_ties(f.total_penalty,cfg["tie_tolerance"])
        f["suitability_index"]=100*(1-f.total_penalty)
    from county_siting.cost import rank_with_ties
    f["cost_rank"]=rank_with_ties(f.annual_cost_usd_year.where(f.included),cfg["tie_tolerance"])
    f["premium_usd_year"]=f.annual_cost_usd_year.where(f.included)-f.loc[f.included,"annual_cost_usd_year"].min()
except (ValueError,KeyError) as exc:
    st.error(str(exc));st.stop()
st.warning("Water is an effective commercial-bill proxy including base charges. Source-year water prices are mixed (2024/2026/imputed), not uniformly 2025 dollars. Harmonized mode ranks known-year counties only.")
st.write(f"Active: {cfg['it_mw']} MW IT × {util:.0%} utilization; PUE {pue}; WUE {wue}; {mode}, {acres} acres; {rate:.0%}/{horizon} years. Reference: {ref['version']}; normalization: {norm if broad else 'not applied to dollar ranking'}.")
eligible=f.loc[f.included].copy()
if not len(eligible):
    st.error("No eligible counties under these inputs/filters. Reset filters or restore missing monetary data.")
else:
    st.subheader("Scenario weights and best counties")
    comparison=scenario_summary(current,cfg,ref)
    def select_named_scenario(name):
        st.session_state['selected_named_scenario']=name
    selected_scenario=st.session_state.get('selected_named_scenario')
    # Native buttons make scenario names genuinely clickable, including keyboard access.
    # A bounded scrolling grid preserves the full weights/winner table above the map.
    widths=[2.8,.7,.75,.75,1.1,.85,1.7,1.5]
    with st.container(height=430,border=True,key='scenario_table'):
        headings=st.columns(widths,gap='small')
        for cell,label in zip(headings,['Scenario','Cost','Hazards','Climate','Water shortage','Proximity','Best county','Annual cost']):
            cell.caption(label)
        for _,row in comparison.iterrows():
            cells=st.columns(widths,gap='small')
            name=row['Scenario']
            cells[0].button(name,key='scenario_select_'+name,width='stretch',
                type='primary' if name==selected_scenario else 'secondary',
                on_click=select_named_scenario,args=(name,))
            for cell,col in zip(cells[1:6],['Cost (%)','Hazard (%)','Climate (%)','Water shortage (%)','Proximity (%)']):
                cell.write(f"{row[col]:.2f}%")
            cells[6].write(row['Best county'])
            cells[7].write(f"${row['Annual cost ($/year)']/1e6:.2f}M" if pd.notna(row['Annual cost ($/year)']) else 'Unavailable')
    st.button('Use sidebar settings',on_click=select_named_scenario,args=(None,))
    st.caption("Click a scenario name to apply it to the map, rankings, comparisons, and downloads below. Rows retain current cost assumptions and filters; named scenarios set their own non-cost definitions. All weights are percentages; annual cost is USD millions/year. Rounded percentages may not sum to exactly 100%.")
    if selected_scenario:
        cfg=comparison_configs(cfg)[selected_scenario]
        f=score(current,cfg,ref)
        cfg['selected_scenario']=selected_scenario
    ranked_view=bool(selected_scenario) or broad
    order="suitability_rank" if ranked_view else "cost_rank"
    eligible=f.loc[f.score_included if ranked_view else f.included].sort_values([order,"county_fips"])
    active_name=selected_scenario or "Current sidebar settings"
    st.subheader("Selected scenario: "+active_name)
    if selected_scenario:
        st.caption(f"Selected definitions: {cfg['normalization']} normalization; {cfg['hazard_set']}-hazard model; humidity share {cfg['humidity_share']:.0%}; proximity {cfg['proximity']}. Current facility, price, land, and inclusion controls still apply.")
    if not len(eligible):
        st.error("No counties have complete inputs for this scenario. Clear the selection or change the filters.")
        st.stop()
    st.write("Weights — "+"; ".join(f"{k.replace('_',' ')}: {eligible['weight_'+k].iloc[0]:.1%}" for k in OBJECTIVES) if ranked_view else "Cost-only ranking")
    st.metric("Comparable counties",len(eligible))
    st.metric("Leading county",eligible.iloc[0].county_name)
    st.metric("Its modeled annual cost",f"${eligible.iloc[0].annual_cost_usd_year/1e6:.2f} million")
    colors=st.radio("Map colors",["Annual modeled cost ($/year)","Weighted preference penalty"],horizontal=True,
        key="map_colors",disabled=not ranked_view)
    column="total_penalty" if ranked_view and colors=="Weighted preference penalty" else "annual_cost_usd_year"
    winners=eligible.loc[eligible[order].eq(1),'county_fips'].tolist()
    title=f"{active_name}: "+("weighted preference penalty" if column=='total_penalty' else "annual modeled cost (USD/year)")
    st.plotly_chart(interactive_map(f,cfg,column,title,highlight_fips=winners),width="stretch")
    st.caption("Stars and outlines mark the scenario's best county or tied counties. Weights change preference ranks, not actual modeled expenses, so dollar colors remain the same when only weights change. Choose weighted preference penalty to color the map by the scenario score. Hover for both annual cost and preference rank.")
    columns=["county_fips","county_name",order,"annual_cost_usd_year","premium_usd_year","electricity_cost_usd_year","water_cost_usd_year","land_cost_usd_year","cost_basis","proxy_state_fallback_used","proxy_candidate_coverage_incomplete","price_imputed"]
    labels={"county_fips":"County FIPS","county_name":"County","cost_rank":"Cost rank","suitability_rank":"Preference rank",
        "annual_cost_usd_year":"Annual cost ($/year)","premium_usd_year":"Premium over minimum ($/year)",
        "electricity_cost_usd_year":"Electricity ($/year)","water_cost_usd_year":"Water-bill proxy ($/year)",
        "land_cost_usd_year":"Land ($/year)","cost_basis":"Expense/dollar-year basis","proxy_state_fallback_used":"State electricity fallback",
        "proxy_candidate_coverage_incomplete":"Incomplete utility prices","price_imputed":"Imputed water price"}
    st.dataframe(eligible[columns].rename(columns=labels),width="stretch",hide_index=True)
    selected=st.multiselect("Compare counties",options=eligible.county_name.tolist(),default=eligible.county_name.head(3).tolist())
    chosen=eligible.loc[eligible.county_name.isin(selected)]
    if len(chosen):
        melted=chosen.melt(id_vars="county_name",value_vars=["electricity_cost_usd_year","water_cost_usd_year","land_cost_usd_year"],var_name="component",value_name="USD/year")
        st.plotly_chart(px.bar(melted,x="county_name",y="USD/year",color="component",title="Annual cost components"),width="stretch")
        if ranked_view:
            cols=[k+"_contribution" for k in OBJECTIVES]
            st.plotly_chart(px.bar(chosen.melt(id_vars="county_name",value_vars=cols),x="county_name",y="value",color="variable",title="Weighted objective contributions"),width="stretch")
        detail_columns=["county_name","cost_basis","it_energy_mwh","facility_energy_mwh","water_liters","electricity_price_usd_per_mwh",
            "water_price_used_usd_kgal","price_year","land_acquisition_usd","short_med_2030","dist_nearest_mapped_km","population",
            "proxy_state_fallback_used","proxy_candidate_coverage_incomplete","proxy_single_priced_utility","price_imputed",
            "gen_queue_mw","gen_queue_median_yrs_waiting","has_datacenter_abatement"]
        details=chosen[[x for x in detail_columns if x in chosen]].set_index("county_name").T
        st.dataframe(details.astype("string"),width="stretch")
        with st.expander("All source observations and metadata for selected counties"):
            st.dataframe(chosen.set_index("county_name").T.astype("string"),width="stretch")
st.download_button("Download current county results",f.to_csv(index=False),"county_results.csv","text/csv",on_click="ignore")
st.download_button("Download active configuration",yaml.safe_dump(cfg),"active_config.yaml","text/yaml",on_click="ignore")
with st.expander("Quality definitions, context, and limitations"):
    for warning in audit["warnings"]:
        st.write(warning)
    st.write("Electricity fallback = statewide price used; incomplete candidate coverage = some county utilities lack a usable price; single utility = only one priced candidate. The industrial-sales flag is on the source 100 MW total-facility basis, not a grid capacity test. Queue/abatement fields are context only. Rankings are not probabilities or verified site recommendations.")
