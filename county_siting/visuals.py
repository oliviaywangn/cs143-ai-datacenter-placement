"""Exportable figures and offline interactive county polygon maps."""
import os
os.environ.setdefault("MPLCONFIGDIR", "/tmp/county_siting_matplotlib")
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize, to_hex
import numpy as np
import pandas as pd
import geopandas as gpd
import plotly.graph_objects as go
from .config import resolve

CAPTION = "100 MW IT; PUE 1.3; WUE 0.5 L/kWh IT; purchase 200 ac, 5%/20yr. Mixed-source-year water-bill proxy."


def geometry(c):
    path=resolve(c["reference"])/"texas_counties_2025.geojson"
    if not path.exists():
        return None
    return gpd.read_file(path).to_crs("EPSG:3083")


def interactive_map(frame, c, column="annual_cost_usd_year", title="Modeled annual cost", highlight_fips=None):
    highlight_fips=set(highlight_fips or [])
    g=geometry(c)
    if g is None:
        f=go.Figure(go.Scatter(x=frame.representative_longitude,y=frame.representative_latitude,mode="markers",
            marker={"color":frame[column],"colorscale":"Viridis"},text=frame.county_name))
        f.update_layout(title="REPRESENTATIVE-POINT FALLBACK; county choropleth incomplete")
        return f
    joined=g.merge(frame,on=None,left_on="GEOID",right_on="county_fips",how="left",validate="one_to_one")
    if len(joined)!=254 or joined.county_fips.isna().any():
        raise ValueError("Boundary coverage mismatch")
    vals=joined[column].where(joined.get("included",True))
    lo,hi=vals.min(),vals.max()
    norm=Normalize(lo,hi if hi>lo else lo+1)
    cmap=plt.get_cmap("viridis_r")
    fig=go.Figure()
    for idx,row in joined.iterrows():
        xs,ys=[],[]
        polys=list(row.geometry.geoms) if row.geometry.geom_type=="MultiPolygon" else [row.geometry]
        for poly in polys:
            for ring in [poly.exterior,*poly.interiors]:
                x,y=ring.xy;xs.extend(list(x)+[None]);ys.extend(list(y)+[None])
        val=vals.iloc[idx]
        hover=f"{row.county_name} ({row.county_fips})<br>{column}: {val:,.4f}"
        for col in ["cost_rank","suitability_rank","total_penalty","annual_cost_usd_year","electricity_cost_usd_year","water_cost_usd_year","land_cost_usd_year", "proxy_state_fallback_used","proxy_candidate_coverage_incomplete","price_imputed","cost_basis"]:
            if col in row:
                v=row[col];hover+=f"<br>{col}: {v:,.2f}" if isinstance(v,(float,np.floating)) else f"<br>{col}: {v}"
        highlighted=row.county_fips in highlight_fips
        fig.add_trace(go.Scatter(x=xs,y=ys,mode="lines",fill="toself",line={"width":2.5 if highlighted else .3,"color":"#d1495b" if highlighted else "white"},
            fillcolor=to_hex(cmap(norm(val))) if np.isfinite(val) else "#dddddd",hoveron="fills",hovertemplate=hover+"<extra></extra>",
            name=row.county_name,showlegend=False))
    color_label={"annual_cost_usd_year":"USD/year","total_penalty":"Preference penalty"}.get(column,column.replace("_"," "))
    fig.add_trace(go.Scatter(x=[None,None],y=[None,None],mode="markers",showlegend=False,
        marker={"color":[lo,hi],"colorscale":"Viridis_r","cmin":lo,"cmax":hi,"showscale":True,"colorbar":{"title":color_label}}))
    winners=joined.loc[joined.county_fips.isin(highlight_fips)]
    if len(winners):
        points=winners.geometry.representative_point()
        fig.add_trace(go.Scatter(x=points.x,y=points.y,mode="markers+text",text=winners.county_name,
            textposition="top center",textfont={"color":"#9c2636","size":12},
            marker={"symbol":"star","size":14,"color":"#d1495b","line":{"color":"white","width":1}},
            name="Best under selected scenario",showlegend=True,hovertemplate="%{text}<extra>Scenario best county</extra>"))
    fig.update_layout(title=title+" — lower is preferred",height=620,margin={"l":5,"r":5,"t":50,"b":20},
        xaxis={"visible":False},yaxis={"visible":False,"scaleanchor":"x","scaleratio":1},paper_bgcolor="white",plot_bgcolor="white")
    return fig


def save(fig,out,name,caption=None):
    caption=CAPTION if caption is None else caption
    fig.text(.01,.005,caption,fontsize=7,wrap=True)
    fig.savefig(out/(name+".png"),dpi=150,bbox_inches="tight")
    fig.savefig(out/(name+".svg"),bbox_inches="tight")
    plt.close(fig)


def static_map(frame,c,out,name,column,title,vmin=None,vmax=None):
    fig,ax=plt.subplots(figsize=(9,8))
    g=geometry(c)
    if g is not None:
        g=g.merge(frame,left_on="GEOID",right_on="county_fips",how="left",validate="one_to_one")
        g[column]=g[column].where(g.get("included",True))
        if column=="annual_cost_usd_year":
            g[column]=g[column]/1e6
        g.plot(column=column,cmap="viridis_r",edgecolor="white",linewidth=.2,legend=True,ax=ax,
               vmin=vmin,vmax=vmax,missing_kwds={"color":"#dddddd","hatch":"///","label":"Missing/excluded"})
    else:
        ax.scatter(frame.representative_longitude,frame.representative_latitude,c=frame[column],cmap="viridis_r")
        title="Representative-point fallback — "+title
    caption=(f"{c['it_mw']} MW IT; utilization {c['utilization']}; PUE {c['pue']}; WUE {c['wue']} L/kWh IT; "
             f"{c['land_mode']} {c['acres']} ac, {c['rate']:.0%}/{c['horizon']}yr. Water basis: {c['water_mode']}.")
    ax.set_title(title);ax.set_axis_off();save(fig,out,name,caption)


def build_figures(c,base,scores):
    global CAPTION
    CAPTION=(f"{c['it_mw']} MW IT; utilization {c['utilization']}; PUE {c['pue']}; WUE {c['wue']} L/kWh IT; "
             f"{c['land_mode']} {c['acres']} ac, {c['rate']:.0%}/{c['horizon']}yr. Water basis: {c['water_mode']}.")
    out=resolve(c["output"]); figs=out/"figures";figs.mkdir(exist_ok=True)
    static_map(base,c,figs,"annual_cost_map","annual_cost_usd_year","Modeled annual cost (USD millions/year); gray = missing/excluded")
    static_map(base,c,figs,"cost_rank_map","cost_rank","Annual cost rank (lower is cheaper); companion to dollar map")
    view=base.copy();view["included"] &= view.county_ercot_affiliation_proxy.isin(["ercot_reported_only","ercot_and_other_reported"])
    static_map(view,c,figs,"ercot_affiliation_cost_map","annual_cost_usd_year","Utility ERCOT-affiliation screening; NOT electrical coverage",base.annual_cost_usd_year.min()/1e6,base.annual_cost_usd_year.max()/1e6)
    interactive_map(base,c).write_html(out/"annual_cost_map.html",include_plotlyjs=True,full_html=True)
    top=base.loc[base.included].nsmallest(10,"annual_cost_usd_year")
    fig,ax=plt.subplots(figsize=(10,6));ax.barh(top.county_name[::-1],top.annual_cost_usd_year.iloc[::-1]/1e6)
    ax.set_xlabel("Partial modeled annual cost (USD millions/year)");ax.set_title("Ten lowest modeled costs; source flags in accompanying table")
    save(fig,figs,"top10_cost")
    fig,ax=plt.subplots(figsize=(10,6));left=np.zeros(len(top))
    for col,label,color in [("electricity_cost_usd_year","Electricity","#355f8d"),("water_cost_usd_year","Water bill proxy","#2a9d8f"),("land_cost_usd_year","Annualized land","#e9c46a")]:
        if col=="water_cost_usd_year" and not c["include_water"]:
            continue
        val=top[col].to_numpy()/1e6;ax.barh(top.county_name,val,left=left,label=label,color=color);left+=val
    ax.invert_yaxis();ax.legend();ax.set_xlabel("USD millions/year");ax.set_title("Cost composition: land/water may be small relative to electricity")
    save(fig,figs,"cost_components")
    f=top[["county_name",* [x for x in top if x in ["proxy_state_fallback_used","proxy_single_priced_utility","price_imputed","proxy_candidate_coverage_incomplete"]]]].copy()
    fig,ax=plt.subplots(figsize=(10,5));ax.axis("off")
    table=ax.table(cellText=f.astype(str).values,colLabels=[x.replace("proxy_","").replace("_"," ") for x in f],loc="center",cellLoc="center")
    table.auto_set_font_size(False);table.set_fontsize(7);table.scale(1,1.5);ax.set_title("Quality flags for cost shortlist (True signals caution)")
    save(fig,figs,"top10_flags")
    cost=pd.read_csv(out/"cost_scenario_results.csv",dtype={"county_fips":str},low_memory=False)
    names=cost.loc[cost.family.isin(["baseline","one_at_a_time"]),"scenario_name"].unique()
    chosen=base.nsmallest(15,"cost_rank").county_fips
    heat=cost.loc[cost.county_fips.isin(chosen)&cost.scenario_name.isin(names)].pivot(index="county_fips",columns="scenario_name",values="cost_rank").reindex(chosen)
    fig,ax=plt.subplots(figsize=(13,7));im=ax.imshow(heat.to_numpy(),aspect="auto",cmap="viridis_r")
    ax.set_yticks(range(len(heat)),base.set_index("county_fips").loc[heat.index,"county_name"])
    ax.set_xticks(range(len(heat.columns)),heat.columns,rotation=75,ha="right",fontsize=7);fig.colorbar(im,ax=ax,label="Statewide cost rank")
    ax.set_title("One-at-a-time cost rank sensitivities: baseline shortlist");fig.tight_layout(rect=[0,.04,1,1]);save(fig,figs,"sensitivity_rank_heatmap")
    fig,ax=plt.subplots(figsize=(10,6))
    for name in top.county_name.head(3):
        q=cost.loc[cost.county_name.eq(name)&cost.scenario_name.isin(names)]
        ax.plot(q.scenario_name,q.annual_cost_usd_year/1e6,"o-",label=name)
    ax.tick_params(axis="x",rotation=75,labelsize=7);ax.set_ylabel("USD millions/year");ax.legend();ax.set_title("Electricity/PUE/WUE/land assumptions: leading counties")
    fig.tight_layout(rect=[0,.04,1,1]);save(fig,figs,"cost_sensitivities")
    full=scores.loc[scores.scenario_name.eq("equal_nonproximity")].copy()
    fig,ax=plt.subplots(figsize=(9,6));ax.scatter(full.hazard_penalty,full.annual_cost_usd_year/1e6,s=18,alpha=.5,label="All comparable counties")
    p=full.loc[full.pareto];ax.scatter(p.hazard_penalty,p.annual_cost_usd_year/1e6,marker="x",label="4-objective Pareto set (projection)")
    ax.set_xlabel("Hazard exposure penalty");ax.set_ylabel("Annual cost (USD millions)");ax.legend();save(fig,figs,"pareto_projection")
    trade=pd.read_csv(out/"cost_constraint_tradeoffs.csv")
    fig,ax=plt.subplots(figsize=(9,6))
    for lim in [1,.5]:
        t=trade.loc[trade.climate_limit.eq(lim)];ax.step(t.hazard_limit,t.annual_cost_usd_year/1e6,where="post",label=f"Climate/water limits {lim}")
    ax.set_xlabel("Maximum hazard penalty");ax.set_ylabel("Minimum annual cost (USD millions)");ax.legend();ax.set_title("Stricter constraints can raise cost or become infeasible")
    save(fig,figs,"cost_constraint_curve")
    for name in ["equal_nonproximity","hazard_priority","water_priority"]:
        f=scores.loc[scores.scenario_name.eq(name)]
        static_map(f,c,figs,f"preference_{name}","total_penalty",f"{name}: normalized preference penalty",0,1)
    leaders=full.nsmallest(10,"suitability_rank")
    fig,ax=plt.subplots(figsize=(10,6));left=np.zeros(len(leaders))
    for k in ["cost","hazard","climate","water_shortage","proximity"]:
        v=leaders[k+"_contribution"].to_numpy();ax.barh(leaders.county_name,v,left=left,label=k);left+=v
    ax.invert_yaxis();ax.legend();ax.set_xlabel("Weighted penalty");ax.set_title("Equal non-proximity preference: contributions")
    save(fig,figs,"preference_contributions")
    stable=pd.read_csv(out/"ranking_stability.csv")
    stable=stable.loc[stable.scenario_name.eq("equal_nonproximity")].nlargest(15,"top10_share")
    fig,ax=plt.subplots(figsize=(10,6));ax.barh(stable.county_name,stable.top10_share);ax.invert_yaxis();ax.set_xlim(0,1)
    ax.set_xlabel("Top-ten share of hypothetical preferences");ax.set_title("Preference stability; not probability of true optimality")
    save(fig,figs,"ranking_stability")
    sweep=pd.read_csv(out/"cost_weight_sweep.csv");names=list(dict.fromkeys(sweep.county_name))
    fig,ax=plt.subplots(figsize=(10,6));ax.scatter(sweep.cost_weight,sweep.county_name.map({v:i for i,v in enumerate(names)}),s=12)
    ax.set_yticks(range(len(names)),names,fontsize=8);ax.set_xlabel("Cost weight; remaining shares equal");ax.set_title("County selection changes as cost priority changes")
    save(fig,figs,"cost_weight_sweep")
    metrics=pd.read_csv(out/"descriptive_validation_metrics.csv")
    fig,ax=plt.subplots(figsize=(9,6))
    m=metrics.loc[metrics.inventory.eq("mapped_facility_count")]
    for model,group in m.groupby("model"):
        ax.plot(group.k,group.facility_capture,"o-",label=model)
    ax.legend();ax.set_xlabel("Number of counties selected");ax.set_ylabel("Observed inventory capture fraction");ax.set_title("Descriptive benchmark; no proximity predictors")
    save(fig,figs,"descriptive_validation")
    counts={k:int(base[k].fillna(False).sum()) for k in ["proxy_state_fallback_used","proxy_candidate_coverage_incomplete","proxy_single_priced_utility","price_imputed"] if k in base}
    fig,ax=plt.subplots(figsize=(10,5));ax.barh([k.replace("proxy_","").replace("_"," ") for k in counts],counts.values())
    ax.set_xlabel("Counties (flags overlap)");ax.set_title("Source quality and coverage warnings")
    save(fig,figs,"data_quality")
    return figs
