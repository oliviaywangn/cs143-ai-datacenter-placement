"""Audit the actual share CSV, sources and joins; write a checksum-bearing handoff report.

Usage: .venv/bin/python scripts/validate_handoff.py [2025]
"""
import calendar
import hashlib
import json
import math
import sys
import zipfile
from pathlib import Path
import pandas as pd


def validate(out, year):
    csv = out / 'county_electricity_summary.csv'
    d = pd.read_csv(csv, dtype={'county_fips': 'string'})
    metadata = json.loads((out / 'run_metadata.json').read_text())
    with zipfile.ZipFile(metadata['config']['county_gazetteer']) as z:
        census = pd.read_csv(z.open(z.namelist()[0]), sep='|', dtype={'GEOID': 'string'})
    census = census[census.USPS.eq('TX')]
    assert len(d) == d.county_fips.nunique() == 254, 'Expected 254 unique county rows'
    assert d.county_fips.notna().all() and d.county_fips.str.fullmatch(r'48\d{3}').all(), 'Invalid FIPS'
    assert set(d.county_fips) == set(census.GEOID), 'FIPS set differs from Census'
    names = census.set_index('GEOID').NAME
    assert d.county_name.eq(d.county_fips.map(names)).all(), 'County name/FIPS mismatch'
    assert d.year.eq(year).all() and not d.duplicated(['county_fips', 'year']).any(), 'Invalid county-year keys'
    energy = 100 * 24 * (366 if calendar.isleap(year) else 365)
    assert d.proxy_annual_energy_mwh_100mw.eq(energy).all(), 'Facility annual energy mismatch'
    for endpoint in ['min', 'max']:
        price = d[f'proxy_price_{endpoint}_usd_per_mwh']
        cost = d[f'proxy_annual_expenditure_{endpoint}_100mw_usd']
        assert price.map(math.isfinite).all() and price.gt(0).all(), 'Invalid proxy price'
        assert cost.map(math.isfinite).all(), 'Invalid proxy cost'
        assert (cost - price * energy).abs().lt(.01).all(), 'Price/cost units mismatch'
    assert d.proxy_price_min_usd_per_mwh.le(d.proxy_price_max_usd_per_mwh).all(), 'Reversed range'
    members = pd.read_csv(out / 'county_utility_membership.csv', dtype={'county_fips': 'string', 'utility_id': str})
    scenarios = pd.read_csv(out / 'county_utility_price_scenarios.csv', dtype={'county_fips': 'string', 'utility_id': str})
    assert not members.duplicated(['county_fips', 'utility_id', 'year']).any(), 'Duplicated membership'
    assert not scenarios.duplicated(['county_fips', 'utility_id', 'year']).any(), 'Duplicated scenario'
    assert set(scenarios.county_fips).issubset(set(d.county_fips)), 'Unknown scenario county'
    counts = scenarios.groupby('county_fips').size().reindex(d.county_fips, fill_value=0).to_numpy()
    all_counts = members.groupby('county_fips').size().reindex(d.county_fips, fill_value=0).to_numpy()
    assert (d.priced_utility_count == counts).all(), 'Price candidate counts mismatch'
    assert (d.reported_utility_count == all_counts).all(), 'Membership counts mismatch'
    assert (d.priced_utility_fraction - counts / all_counts).abs().lt(1e-12).all(), 'Coverage fraction mismatch'
    fallback = d.proxy_state_fallback_used
    for flag in ['proxy_state_fallback_used', 'proxy_has_imputed_utility_prices',
                 'proxy_candidate_coverage_incomplete', 'proxy_single_priced_utility',
                 'proxy_facility_exceeds_all_candidate_industrial_sales']:
        assert d[flag].notna().all() and d[flag].isin([True, False]).all(), f'Invalid {flag}'
    assert fallback.eq(d.priced_utility_count.eq(0)).all(), 'Unexplained state fallback'
    assert d.proxy_candidate_coverage_incomplete.eq(d.priced_utility_count.lt(d.reported_utility_count)).all()
    assert d.proxy_single_priced_utility.eq(d.priced_utility_count.eq(1)).all()
    assert d.loc[fallback, 'proxy_price_basis'].eq('texas_industrial_average_fallback').all()
    assert d.loc[~fallback, 'proxy_price_basis'].eq('county_reported_utility_industrial_range').all()
    for endpoint in ['min', 'max']:
        col = f'proxy_price_{endpoint}_usd_per_mwh'
        assert d.loc[fallback, col].eq(d.loc[fallback, 'proxy_state_benchmark_usd_per_mwh']).all()
        actual = scenarios.groupby('county_fips').industrial_price_proxy_usd_per_mwh.agg(endpoint)
        expected = d.loc[~fallback, 'county_fips'].map(actual)
        assert (d.loc[~fallback, col] - expected).abs().lt(1e-9).all(), 'Range differs from scenarios'
    small = scenarios.groupby('county_fips').industrial_sales_mwh.max().lt(energy)
    expected = d.county_fips.map(small).eq(True)
    assert d.proxy_facility_exceeds_all_candidate_industrial_sales.eq(expected).all()
    forbidden = d.mapping_status.ne('single_zone')
    assert d.loc[forbidden, ['mean_price_usd_per_mwh', 'annual_energy_cost_100mw_usd']].isna().all().all(), 'Unsupported DAM baseline'
    assert d.loc[forbidden, 'selected_load_zone'].isna().all(), 'Unsupported zone assignment'
    assert d.affiliation_evidence_scope.eq('utility_state_affiliations_not_county_electrical_coverage').all()
    keys = d[['county_fips', 'year']].sample(frac=1, random_state=143)
    joined = keys.merge(d, on=['county_fips', 'year'], how='left', validate='one_to_one', indicator=True)
    assert len(joined) == 254 and joined['_merge'].eq('both').all(), 'Join lost/multiplied rows'
    # Also prove the documented many-to-one join tolerates multiple teammate rows per county.
    many = pd.concat([keys, keys.head(5)], ignore_index=True).merge(d, on=['county_fips', 'year'], how='left', validate='many_to_one')
    assert len(many) == 259 and many.proxy_price_min_usd_per_mwh.notna().all()
    latest = {}
    for line in Path('data/raw/manifest.jsonl').read_text().splitlines():
        e = json.loads(line)
        latest[e['path']] = e
    for path, e in latest.items():
        assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == e['sha256'], f'Changed raw source: {path}'
    report = dict(status='ready_to_share_as_county_cost_proxy', year=year, county_rows=254,
        join_keys=['county_fips', 'year'], csv_sha256=hashlib.sha256(csv.read_bytes()).hexdigest(),
        county_specific_candidate_ranges=int((~fallback).sum()), statewide_fallback_rows=int(fallback.sum()),
        incomplete_priced_utility_coverage=int(d.proxy_candidate_coverage_incomplete.sum()),
        single_priced_utility_rows=int(d.proxy_single_priced_utility.sum()),
        facility_exceeds_all_candidate_industrial_sales_rows=int(d.proxy_facility_exceeds_all_candidate_industrial_sales.sum()),
        share_with='SHARE_WITH_TEAMMATES.md',
        interpretation='2025 industrial retail utility price scenarios for a constant 100 MW facility; not verified county tariffs or a county-to-load-zone crosswalk.',
        checks_passed=['Census FIPS/name equality', 'unique complete county-year keys', 'finite positive proxy prices',
            '100 MW annual energy and costs', 'scenario-to-summary consistency', 'explicit state fallbacks',
            'representativeness flags', 'missing unsupported DAM baselines', 'one-to-one and many-to-one joins',
            'registered raw source checksums'])
    guide = f'''# Electricity data handoff — {year}

Share this guide with county_electricity_summary.csv. The file has 254 Texas counties, one row per county/year, and complete labeled industrial-price proxy endpoints.

## Merge keys

- county_fips: five-digit string Census FIPS, not a county-name join.
- year: integer delivery/data year ({year} in this file).
- County-level teammates' data can use validate="one_to_one". If their dataset has several records per county/year, use validate="many_to_one" with electricity on the right.
- Preserve row counts and inspect unmatched keys. For a county-only dataset, select one electricity year before joining only on county_fips.

## Fields for the current cost comparison

- proxy_price_min_usd_per_mwh, proxy_price_max_usd_per_mwh: extrema of historical utility/state industrial retail averages among priced county-listed utilities.
- proxy_annual_expenditure_min_100mw_usd, proxy_annual_expenditure_max_100mw_usd: each endpoint × constant 100 MW total facility demand × annual hours. Annual energy is {energy:,} MWh.
- Keep proxy_price_basis, proxy_state_fallback_used, priced_utility_count, priced_utility_fraction, proxy_has_imputed_utility_prices and all three representativeness flags with the metrics.
- county_ercot_affiliation_proxy describes county-listed utilities' state-level grid affiliations. It does not determine county boundaries, parcel service or a settlement load zone.

## Interpretation and limitations

{int((~fallback).sum())} counties use available utility candidates. {int(fallback.sum())} use the explicit Texas statewide benchmark. Those six rows provide no county-specific price variation; equal endpoints do not imply certainty. The endpoints are candidate scenarios, not statistical confidence intervals or guaranteed offers for a new 100 MW facility.

{int(d.proxy_candidate_coverage_incomplete.sum())} counties have prices for only some listed utilities. {int(d.proxy_single_priced_utility.sum())} have one priced utility. In {int(d.proxy_facility_exceeds_all_candidate_industrial_sales.sum())} counties, facility annual energy exceeds every priced candidate's reported industrial sales. The corresponding boolean flags disclose these limitations; the last flag is a sample-size comparison, not a utility capacity assessment. High or low source values have not been clipped.

Do not treat the extrema as measured county tariffs or rank counties as definitively cheap/expensive using them alone. Compare alternative endpoint assumptions and the common statewide benchmark to assess sensitivity. Candidate utilities are not necessarily available to a particular parcel, and industrial classification does not establish a data center's actual tariff class.

The original unprefixed DAM price/cost fields and selected_load_zone are blank where verified electrical assignments are unavailable. These intentional blanks are not zero costs or missing EIA results. Do not fill them with the retail proxies. Annual EIA averages cannot provide hourly volatility/spikes. Never add EIA retail proxy expenditure to DAM wholesale expenditure.

ERCOT told the project it does not maintain a county-to-load-zone crosswalk; zones follow electrical service/substation relationships. Historical reports could support a separate electrical-assignment analysis. No further request is required for this proxy handoff.

## Example join

```python
import pandas as pd

team = pd.read_csv("teammate.csv", dtype={{"county_fips": "string"}})
power = pd.read_csv("county_electricity_summary.csv", dtype={{"county_fips": "string"}})
assert team["county_fips"].notna().all()
assert team["county_fips"].str.fullmatch(r"\\d{{5}}").all()
assert not power.duplicated(["county_fips", "year"]).any()
joined = team.merge(power, on=["county_fips", "year"], how="left",
                    validate="many_to_one", suffixes=("", "_electricity"), indicator=True)
assert len(joined) == len(team)
print(joined["_merge"].value_counts())
```

## Provenance and validation

Official sources: EIA-861 {year} county utility memberships and bundled industrial revenue/sales; EIA Electric Power Annual Table 2.10 for the Texas statewide industrial benchmark. Source paths and flags are in the CSV; original inputs/checksums are in the repository. Full methodology: docs/EIA_PROXY_METHOD.md. User-pasted ERCOT correspondence: docs/ERCOT_RESPONSE.md.

handoff_validation.json records the audited CSV SHA-256, source integrity, cost arithmetic, Census keys, scenario consistency and row-preserving joins. Re-run `.venv/bin/python scripts/validate_handoff.py {year}` after rebuilding the pipeline. Matching checksum: {report['csv_sha256']}.
'''
    (out / 'SHARE_WITH_TEAMMATES.md').write_text(guide)
    (out / 'handoff_validation.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    year = int(sys.argv[1]) if len(sys.argv) > 1 else 2025
    validate(Path(f'data/processed/{year}'), year)
