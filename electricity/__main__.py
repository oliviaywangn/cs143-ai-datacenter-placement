import argparse
import hashlib
import json
import platform
import sys
from pathlib import Path
import pandas as pd
from .acquire import fetch
from .prices import read_sources, normalize, clean, summarize, expected_intervals
from .counties import build_reference, county_outputs
from .proxy import build_proxy, fetch_proxy


def run(config):
    if config['facility_mw'] != 100:
        raise ValueError('This schema labels costs 100mw; facility_mw must equal 100')
    if not {100, 500}.issubset(config['spike_thresholds']):
        raise ValueError('Retain required thresholds 100 and 500; additional thresholds are supported')
    year = config['year']
    out = Path(config['output_dir'].format(year=year))
    out.mkdir(parents=True, exist_ok=True)
    frames, excluded, inventory = [], {}, []
    for raw, source, sheet in read_sources(config['raw_prices_dir'].format(year=year)):
        normalized, dropped = normalize(raw, source, sheet, year)
        frames.append(normalized)
        inventory.append(dict(source_file=source, sheet=sheet, source_rows=len(raw), selected_year_zone_rows=len(normalized)))
        for point, count in dropped.items():
            excluded[point] = excluded.get(point, 0) + count
    if not frames or not any(len(f) for f in frames):
        raise ValueError('No selected-year DAM load-zone prices found. See MANUAL_STEPS.md.')
    hourly, duplicates, conflicts, unresolved = clean(frames)
    zones = set(pd.concat(frames).load_zone)
    annual, missing = summarize(hourly, zones, config)
    reference, associations = build_reference(config, zones)
    county, scenarios, review = county_outputs(reference, associations, annual, year)
    proxy_report = None
    if config.get('eia_proxy', {}).get('enabled', False):
        proxy, proxy_report = build_proxy(config, reference, out)
        county = county.merge(proxy.drop(columns='county_name'), on=['county_fips', 'year'],
                              how='left', validate='one_to_one')
        if len(county) != 254:
            raise ValueError('Proxy join multiplied county rows')
    if hourly.duplicated(['load_zone', 'interval_start_utc']).any():
        raise ValueError('Hourly UTC keys are not unique')
    if not hourly.load_zone.str.startswith('LZ_').all():
        raise ValueError('Non-load-zone in hourly output')
    expected_grid = expected_intervals(year)
    if not hourly.interval_start_utc.isin(expected_grid).all():
        raise ValueError('Resolved hourly key falls outside the expected delivery-year grid')
    if not (hourly.interval_end_utc - hourly.interval_start_utc).dt.total_seconds().eq(3600).all():
        raise ValueError('DAM intervals must be exactly one elapsed hour')
    # Editable evidence is snapshotted per run, not locked as immutable raw data.
    input_hashes = {}
    for f in [config['coverage_file'], config['associations_file']]:
        if Path(f).exists():
            data = Path(f).read_bytes()
            input_hashes[f] = hashlib.sha256(data).hexdigest()
            (out / ('input_' + Path(f).name)).write_bytes(data)
    outputs = dict(county_reference=reference, dam_prices_hourly=hourly,
                   load_zone_annual_summary=annual, county_load_zone_mapping=associations,
                   county_electricity_summary=county, county_zone_scenarios=scenarios,
                   mapping_review=review, exact_duplicate_records=duplicates,
                   conflicting_records=conflicts, unresolved_price_records=unresolved,
                   missing_intervals=missing, source_inventory=pd.DataFrame(inventory))
    for name, frame in outputs.items():
        frame.to_csv(out / f'{name}.csv', index=False)
    # Daily counts expose transition-day handling and any other daily gaps.
    daily = hourly[hourly.quality_flag.eq('ok')].groupby(['load_zone', 'operating_date']).size().rename('observed_intervals').reset_index()
    expected = expected_intervals(year).tz_convert('America/Chicago')
    expected_daily = pd.Series(expected.strftime('%Y-%m-%d')).value_counts().rename('expected_intervals')
    grid = pd.MultiIndex.from_product([sorted(zones), sorted(expected_daily.index)],
                                     names=['load_zone', 'operating_date']).to_frame(index=False)
    daily = grid.merge(daily, how='left', validate='one_to_one').fillna({'observed_intervals': 0})
    daily = daily.merge(expected_daily, left_on='operating_date', right_index=True, validate='many_to_one')
    daily.to_csv(out / 'daily_interval_counts.csv', index=False)
    counts = reference.mapping_status.value_counts().reindex(
        ['single_zone', 'multiple_zones', 'unresolved', 'outside'], fill_value=0).to_dict()
    coverage_counts = reference.ercot_coverage_status.value_counts().reindex(
        ['inside', 'outside', 'partial', 'unknown'], fill_value=0).to_dict()
    complete_prices = annual.missing_interval_count.eq(0).all()
    report = {
        'year': year, 'status': ('complete_prices_mapping_review_required' if len(review) else 'complete') if complete_prices else 'price_review_required',
        'county_count': len(reference), 'county_mapping_status_counts': counts,
        'county_coverage_status_counts': coverage_counts,
        'county_zone_association_count': len(associations),
        'counties_with_zone_candidates': int(reference.candidate_load_zones.ne('').sum()),
        'load_zones': sorted(zones), 'excluded_settlement_points': excluded,
        'hourly_rows': len(hourly), 'exact_duplicate_source_records': len(duplicates),
        'conflicting_source_records': len(conflicts), 'unresolved_timestamp_records': len(unresolved),
        'invalid_price_intervals': int(hourly.quality_flag.str.contains('invalid_price').sum()),
        'missing_priced_intervals': int(annual.missing_interval_count.sum()),
        'checks_passed': ['254 unique string Texas FIPS', 'one county-year row per county',
                          'unique zone/UTC interval keys', 'load zones separate from hubs/nodes',
                          'resolved keys within expected delivery-year grid', 'one elapsed hour per DAM interval',
                          'mapping zones exist in selected year', 'no outside/unresolved baseline metrics',
                          'county joins validated many-to-one'],
        'uncertainties': ['ERCOT reports no maintained county/load-zone crosswalk (user-provided correspondence in docs/ERCOT_RESPONSE.md). Complete service/substation electrical assignments have not been reconstructed.',
                          'Geographic screening never proves service to an individual parcel.',
                          'Downloaded archive is a snapshot; no claim of future correction finality.'],
        'interpretation': 'Wholesale energy expenditure under a day-ahead price scenario; 100 MW constant total facility demand, including overhead. Not a delivered bill.',
    }
    if proxy_report:
        report['dam_and_mapping_status'] = report['status']
        report['status'] = 'complete_proxy_analysis_ercot_assignments_unresolved' if len(review) else 'complete_with_proxy_analysis'
        report['county_cost_comparison_basis'] = 'eia_industrial_retail_proxy_ranges'
        report['proxy_summary'] = proxy_report
    (out / 'quality_report.json').write_text(json.dumps(report, indent=2) + '\n')
    lines = [f'# Electricity quality report — {year}', '', report['interpretation'], '',
             f"Status: {report['status']}. {len(hourly):,} hourly load-zone records across {len(zones)} discovered zones.",
             f"Missing priced intervals: {report['missing_priced_intervals']}; duplicate source copies: {len(duplicates)}; conflicting source records: {len(conflicts)}; unresolved timestamps: {len(unresolved)}.", '',
             'Passed: ' + '; '.join(report['checks_passed']) + '.', '',
             '## County mapping status', '', *[f'- {k}: {v}' for k, v in counts.items()], '',
             f'Counties requiring review: {len(review)}. See mapping_review.csv and MANUAL_STEPS.md. Empty candidate tables mean no supported associations have been supplied, not that counties are outside ERCOT.', '',
             f'Evidence-supported candidate associations: {len(associations)} across {reference.candidate_load_zones.ne("").sum()} counties. Candidate lists may be incomplete; see mapping notes. A candidate does not qualify a county for baseline prices.', '',
             '## Annual coverage', '', annual[['load_zone', 'expected_interval_count', 'observed_interval_count', 'missing_interval_count', 'annual_cost_status']].to_csv(index=False),
             '## Uncertainties', '', *['- ' + s for s in report['uncertainties']], '',
             'Population standard deviation (ddof=0); no annualization of incomplete data; no clipping or imputation. Duplicate/conflict/quarantine CSVs retain audit evidence. Source metadata/checksums: data/raw/manifest.jsonl.']
    if proxy_report:
        lines += ['', '## County comparison fallback', '',
            f"All 254 county rows have labeled EIA industrial proxy price and annual expenditure endpoints. {proxy_report['counties_with_utility_price_candidates']} counties use utility candidate ranges; {proxy_report['statewide_fallback_count']} use the statewide industrial benchmark.", '',
            'Use proxy_* cost columns for the current merge. county_ercot_affiliation_proxy reports utility affiliations and does not establish county electrical boundaries or settlement zones. Pending ERCOT mapping review does not block the proxy comparison.', '',
            'See PROXY_QUALITY_REPORT.md and county_utility_price_scenarios.csv. Proxy retail expenditure and wholesale DAM expenditure describe different scenarios; do not add them.']
    (out / 'QUALITY_REPORT.md').write_text('\n'.join(lines) + '\n')
    (out / 'run_metadata.json').write_text(json.dumps(dict(config=config, python=sys.version,
        platform=platform.platform(), pandas=pd.__version__, mapping_input_sha256=input_hashes), indent=2) + '\n')
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['download', 'run'])
    parser.add_argument('--config', default='config.json')
    parser.add_argument('--year', type=int)
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text())
    if args.year:
        config['year'] = args.year
    if args.command == 'download':
        fetch(config)
        if config.get('eia_proxy', {}).get('enabled', False):
            fetch_proxy(config)
    else:
        run(config)


if __name__ == '__main__':
    main()
