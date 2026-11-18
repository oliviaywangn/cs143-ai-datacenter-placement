import argparse
import json
from .config import load_config, resolve, variant
from .data import load_inputs, save_audit
from .cost import costs
from .analysis import run_cost, run_suitability
from .prepare import prepare
from .report import build_report, manifest
from .visuals import build_figures, static_map


def main():
    p=argparse.ArgumentParser(description="Texas county data-center screening")
    p.add_argument("command",choices=["prepare-data","audit","cost","sensitivity","suitability","report","all"])
    p.add_argument("--config",default="configs/baseline.yaml")
    p.add_argument("--boundary",help="Local county boundary file for prepare-data; GEOID/NAME required")
    args=p.parse_args();c=load_config(args.config)
    if args.command=="prepare-data":
        print(prepare(c,args.boundary));return
    d,a=load_inputs(c)
    if d.price_per_kgal.isna().all() and c["include_water"]:
        c=variant(c,include_water=False)
        a["warnings"].append("Water prices entirely unavailable: effective configuration explicitly excludes water; statewide totals are electricity-plus-land only. Restore sources.water to enable water-inclusive totals.")
    save_audit(c,d,a)
    if args.command=="audit":
        print(f"Audited {len(d)} counties; {len(a['warnings'])} documented limitations");manifest(c,a);return
    base=costs(d,c)
    resolve(c["output"]).mkdir(parents=True,exist_ok=True)
    base.sort_values(["cost_rank","county_fips"]).to_csv(resolve(c["output"])/"annual_cost_rankings.csv",index=False)
    print("Cost baseline:",base.nsmallest(3,"cost_rank")[["county_name","annual_cost_usd_year"]].to_dict("records"),flush=True)
    if args.command=="cost":
        figs=resolve(c["output"])/"figures";figs.mkdir(exist_ok=True)
        static_map(base,c,figs,"annual_cost_map","annual_cost_usd_year","Annual modeled cost (USD millions/year)")
        manifest(c,a);return
    base,results,configs,joint=run_cost(d,c)
    print(f"Calculated {len(configs)} cost scenarios ({len(joint)} joint configurations)",flush=True)
    if args.command=="sensitivity":
        manifest(c,a);return
    b,scores,ref=run_suitability(d,c,configs,joint)
    print(f"Calculated {scores.scenario_name.nunique()} preference cases and simulations; reference {ref['version']}",flush=True)
    if args.command in ["report","all"]:
        build_figures(c,base,scores)
        build_report(c,d,a,base,scores)
    manifest(c,a)
    print(f"Results: {resolve(c['output'])}")


if __name__=="__main__":
    main()
