"""Aggregate a dated TDSP extract against ERCOT bus mapping as candidate evidence.

The result is a partial service sample. It never establishes county-wide coverage,
exhaustive candidate zones, or a parcel's actual NOIE settlement assignment.
"""
import argparse
import json
import zipfile
from pathlib import Path
import pandas as pd
from .geography import county_key


def station_candidates(points, buses, noies, reference):
    keys = reference[['county_fips', 'county_name']].copy()
    keys['county_key'] = keys.county_name.map(county_key)
    points = points[points.status.eq('Active') & points.region.eq('ERCOT')].copy()
    points['county_key'] = points.county.map(county_key)
    points = points.merge(keys, on='county_key', how='left', validate='many_to_one')
    def code_set(s):
        return '|'.join(sorted(set(s) - {''}))
    by_station = buses.groupby('SUBSTATION').SETTLEMENT_LOAD_ZONE.agg(code_set).rename('competitive_zone_candidates')
    noie_station = noies.groupby('SUBSTATION').NOIE.agg(code_set).rename('possible_noie_zones')
    points = points.merge(by_station, left_on='stationcode', right_index=True, how='left', validate='many_to_one')
    points = points.merge(noie_station, left_on='stationcode', right_index=True, how='left', validate='many_to_one')
    stats = dict(active_ercot_service_rows=len(points),
        matched_station_rows=int(points.competitive_zone_candidates.notna().sum()),
        unmatched_county_rows=int(points.county_fips.isna().sum()),
        possible_noie_rows=int(points.possible_noie_zones.fillna('').ne('').sum()))
    rejected = points[points.county_fips.isna()].groupby('county').size().rename('active_service_rows').reset_index()
    valid = points[points.county_fips.notna()].copy()
    valid['competitive_zone_candidates'] = valid.competitive_zone_candidates.fillna('unmatched_station')
    valid['possible_noie_zones'] = valid.possible_noie_zones.fillna('')
    aggregated = valid.groupby(['county_fips', 'county_name', 'competitive_zone_candidates', 'possible_noie_zones']).size().rename('active_service_rows').reset_index()
    aggregated['candidate_set_complete'] = False
    aggregated['needs_manual_review'] = True
    aggregated['notes'] = ('Sample from one TDSP only; competitive-zone bus map plus possible NOIE associations. '
        'Station match does not identify a particular service point NOIE load. Not county-wide coverage or procurement weights.')
    return aggregated, rejected, stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--esiid', required=True)
    parser.add_argument('--bus-mapping', required=True)
    parser.add_argument('--snapshot-date', required=True)
    parser.add_argument('--output-dir', required=True)
    args = parser.parse_args()
    pd.Timestamp(args.snapshot_date)  # Require an explicit parseable evidence date.
    with zipfile.ZipFile(args.esiid) as z:
        members = [n for n in z.namelist() if n.lower().endswith('.csv')]
        if len(members) != 1:
            raise ValueError('Expected one TDSP CSV in pilot archive')
        # The inspected official file has no header. Only read county/status/
        # region/station fields; identifiers and street addresses are not outputs.
        points = pd.read_csv(z.open(members[0]), header=None, usecols=[6, 9, 11, 12], dtype=str, keep_default_na=False)
        points.columns = ['county', 'status', 'region', 'stationcode']
    with zipfile.ZipFile(args.bus_mapping) as z:
        buses = pd.read_csv(z.open(next(n for n in z.namelist() if '/Settlement_Points_' in n)), dtype=str, keep_default_na=False)
        noies = pd.read_csv(z.open(next(n for n in z.namelist() if '/NOIE_Mapping_' in n)), dtype=str, keep_default_na=False)
    reference = pd.read_csv('data/processed/2025/county_reference.csv', dtype={'county_fips': str})
    aggregated, rejected, stats = station_candidates(points, buses, noies, reference)
    aggregated['mapping_snapshot_date'] = args.snapshot_date
    aggregated['esiid_source_file'] = args.esiid
    aggregated['bus_source_file'] = args.bus_mapping
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    aggregated.to_csv(out / 'county_station_zone_pilot.csv', index=False)
    rejected.to_csv(out / 'unmatched_county_labels.csv', index=False)
    stats.update(mapping_snapshot_date=args.snapshot_date, county_count=aggregated.county_fips.nunique(),
        candidate_set_complete=False, baseline_assignment=False,
        limitations='Current sample, one TDSP, incomplete retail/NOIE coverage; not a historical 2025 assignment.')
    (out / 'pilot_report.json').write_text(json.dumps(stats, indent=2) + '\n')
    print(json.dumps(stats, indent=2))


if __name__ == '__main__':
    main()
