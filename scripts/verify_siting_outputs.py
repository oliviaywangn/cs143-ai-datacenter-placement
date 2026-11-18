"""Independent Decimal audit and optional full repeat-run numerical reproducibility."""
import argparse
import csv
from decimal import Decimal,localcontext
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def read(path):
    with path.open() as f:return list(csv.DictReader(f))


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser();p.add_argument('--repeat',action='store_true');args=p.parse_args()
    out=ROOT/'outputs/2025'
    manifest=json.loads((out/'run_manifest.json').read_text())
    for name,expected in manifest['source_hashes'].items():
        assert sha(ROOT/manifest['configuration']['sources'][name])==expected, name
    electricity={r['county_fips']:r for r in read(ROOT/'data/county_electricity_summary.csv')}
    water={r['county_fips']:r for r in read(ROOT/'data/water_by_county.csv')}
    land={r['county_fips']:r for r in read(ROOT/'data/county_landcost_panel_tx_2002_2025.csv') if r['year']=='2025'}
    results=read(out/'annual_cost_rankings.csv')
    assert len(results)==254 and {r['county_fips'] for r in results}==set(electricity)
    maximum=Decimal(0)
    with localcontext() as ctx:
        ctx.prec=40
        r=Decimal('.05');factor=r/(1-(1+r)**-20)
        for row in results:
            key=row['county_fips'];price=(Decimal(electricity[key]['proxy_price_min_usd_per_mwh'])+Decimal(electricity[key]['proxy_price_max_usd_per_mwh']))/2
            expected_e=Decimal(1138800)*price
            expected_w=Decimal(438000000)/Decimal('3785.411784')*Decimal(water[key]['price_per_kgal'])
            expected_l=Decimal(200)*Decimal(land[key]['ag_land_bldg_value_per_acre_usd'])*factor
            for col,value in [('electricity_cost_usd_year',expected_e),('water_cost_usd_year',expected_w),('land_cost_usd_year',expected_l),('annual_cost_usd_year',expected_e+expected_w+expected_l)]:
                diff=abs(Decimal(row[col])-value);maximum=max(maximum,diff)
                assert diff<Decimal('.00001'),(key,col,diff)
    scores=read(out/'county_suitability_scores.csv')
    for row in scores:
        terms=[Decimal(row[k+'_contribution']) for k in ['cost','hazard','climate','water_shortage','proximity']]
        assert abs(sum(terms)-Decimal(row['total_penalty']))<Decimal('1e-12')
    result={'independent_decimal_counties':len(results),'maximum_component_error_usd':str(maximum),
        'source_hashes_unchanged':True,'preference_rows_reconciled':len(scores)}
    if args.repeat:
        before={p.name:sha(p) for p in out.glob('*.csv')}
        subprocess.run([sys.executable,'-m','county_siting','all','--config','configs/baseline.yaml'],cwd=ROOT,check=True)
        after={p.name:sha(p) for p in out.glob('*.csv')}
        changed=[k for k in before.keys()|after.keys() if before.get(k)!=after.get(k)]
        assert not changed,changed
        result['repeat_run_csv_files_identical']=len(before)
    (out/'independent_verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__':main()
