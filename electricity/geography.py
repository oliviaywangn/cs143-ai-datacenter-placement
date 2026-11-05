"""Build county service evidence from EIA-861; propose only documented zone candidates.

This does not infer complete county coverage or an exhaustive set of zones.
"""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

import pandas as pd

from .acquire import download, register
from .counties import MAPPING_COLUMNS

EIA_URL = 'https://www.eia.gov/electricity/data/eia861/zip/f8612025.zip'
EIA_PATH = Path('data/raw/geography/f8612025.zip')
ERCOT_2025 = 'https://www.ercot.com/files/docs/2025/01/27/9-3-commercial-markets-update.pdf'
LAMAR_2025 = 'https://www.ercot.com/files/docs/2025/12/04/13.2-Non-Opt-In-Entity-NOIE-Load-Zone-Changes-Request-of-Lamar-Electric-Cooperative-REVISED.pdf'
RTOS = ['CAISO', 'ERCOT', 'PJM', 'NYISO', 'SPP', 'MISO', 'ISONE', 'Other']


def county_key(name):
    return re.sub('[^A-Z0-9]', '', re.sub(r'\s+County$', '', name, flags=re.I).upper())


def join_counties(service, reference):
    """Match official county names to Census FIPS; fail instead of fuzzy matching."""
    lookup = reference[['county_fips', 'county_name']].copy()
    lookup['county_key'] = lookup.county_name.map(county_key)
    if lookup.county_key.duplicated().any():
        raise ValueError('Ambiguous normalized Census county names')
    service = service.copy()
    service['county_key'] = service.County.map(county_key)
    out = service.merge(lookup, on='county_key', how='left', validate='many_to_one')
    if out.county_fips.isna().any():
        raise ValueError(f'Unmatched EIA counties: {sorted(set(out.loc[out.county_fips.isna(), "County"]))}')
    return out.drop(columns='county_key')


def propose_candidates(evidence, rules):
    """A documented utility-zone relation establishes a candidate, never exclusivity."""
    if rules.duplicated(['utility_id', 'load_zone']).any():
        raise ValueError('Duplicate utility-zone rule')
    selected = evidence.merge(rules, on='utility_id', validate='many_to_many')
    rows = []
    for (fips, zone), group in selected.groupby(['county_fips', 'load_zone']):
        rows.append(dict(county_fips=fips, load_zone=zone,
            mapping_method='eia_county_utility_plus_ercot_entity_zone',
            mapping_source=EIA_URL + '|' + '|'.join(sorted(set(group.zone_source))),
            mapping_vintage='2025', mapping_confidence='medium', land_area_share='',
            needs_manual_review=True, approved=False,
            notes=('2025 evidence-supported candidate via ' + '|'.join(sorted(set(group.utility_name))) +
                   '. Candidate set is NOT exhaustive. No county-wide coverage, parcel service, '
                   'procurement access, or single-zone assignment is inferred. ' +
                   ' '.join(sorted(set(group.rule_notes))))))
    return pd.DataFrame(rows, columns=MAPPING_COLUMNS)


def build(apply_candidates=False):
    register(EIA_PATH, EIA_URL, '2025', version='2025 final data')
    reference = pd.read_csv('data/processed/2025/county_reference.csv', dtype={'county_fips': str})
    with zipfile.ZipFile(EIA_PATH) as z:
        service = pd.read_excel(z.open('Service_Territory_2025.xlsx'), sheet_name='Counties_States', dtype=str, keep_default_na=False)
        utility = pd.read_excel(z.open('Utility_Data_2025.xlsx'), sheet_name='States', header=1, dtype=str, keep_default_na=False)
    service = service[service.State.eq('TX')].copy()
    utility = utility[utility.State.eq('TX')].copy()
    if not service['Data Year'].eq('2025').all() or not utility['Data Year'].eq('2025').all():
        raise ValueError('Expected 2025 source data')
    if service.duplicated(['Utility Number', 'State', 'County']).any():
        raise ValueError('Duplicate utility/state/county source key')
    # EIA's withheld placeholder can stand for different entities. It is not a
    # stable utility ID and must never connect otherwise anonymous records.
    withheld_ids = set(utility.loc[utility['Utility Name'].str.contains('Withheld|State Adjustment', case=False), 'Utility Number'])
    utility = utility[~utility['Utility Number'].isin(withheld_ids)]
    # The characteristics table can repeat a utility/state for different NERC
    # regions. Preserve its row count and take the union of reported RTO flags;
    # that union is utility-level evidence, never a county-specific assignment.
    utility = utility.groupby(['Utility Number', 'State'], as_index=False).agg(
        **{r: (r, lambda s: 'Y' if s.eq('Y').any() else ('N' if s.eq('N').any() else '')) for r in RTOS},
        rto_characteristics_source_rows=('Utility Name', 'size'))
    evidence = join_counties(service, reference)
    evidence = evidence.merge(utility, on=['Utility Number', 'State'],
                              how='left', validate='many_to_one', indicator='rto_characteristics_join')
    evidence = evidence.rename(columns={'Utility Number': 'utility_id', 'Utility Name': 'utility_name',
        'Data Year': 'year', 'Short Form': 'short_form', 'State': 'state', 'County': 'source_county'})
    evidence['source'] = EIA_URL
    evidence['withheld_utility_identity'] = evidence.utility_id.isin(withheld_ids)
    evidence['limitations'] = ('County utility membership only; RTO flags describe the utility/state, '
        'not its county-specific service. Missing RTO flags remain unknown. No area or consumption weights.')
    if evidence.county_fips.nunique() != 254:
        raise ValueError('Expected EIA service evidence for all 254 Texas counties')
    out = Path('data/processed/geography/2025')
    out.mkdir(parents=True, exist_ok=True)
    evidence.to_csv(out / 'county_utility_evidence.csv', index=False)
    summaries = []
    for fips, group in evidence.groupby('county_fips'):
        summaries.append(dict(county_fips=fips, county_name=group.iloc[0].county_name, year=2025,
            reported_utility_count=len(group), utility_names='|'.join(sorted(set(group.utility_name))),
            utilities_reporting_ercot=int(group.ERCOT.eq('Y').sum()),
            utilities_reporting_other_rtos=int(group[[r for r in RTOS if r != 'ERCOT']].eq('Y').any(axis=1).sum()),
            utilities_without_rto_flags=int((~group[RTOS].eq('Y').any(axis=1)).sum()),
            ercot_coverage_status='unknown',
            notes='Utility-level RTO participation does not establish county-wide inside/outside/partial coverage.'))
    screening = pd.DataFrame(summaries)
    screening.to_csv(out / 'county_service_evidence.csv', index=False)
    rules = pd.read_csv('data/mappings/utility_zone_rules.csv', dtype=str, keep_default_na=False)
    rule_bytes = Path('data/mappings/utility_zone_rules.csv').read_bytes()
    (out / 'input_utility_zone_rules.csv').write_bytes(rule_bytes)
    if not rules.evidence_year.eq('2025').all():
        raise ValueError('Utility-zone rules must have explicit selected-year evidence')
    candidates = propose_candidates(evidence, rules)
    candidates.to_csv(out / 'proposed_county_zone_evidence.csv', index=False)
    if apply_candidates:
        target = Path('data/mappings/county_zone_evidence.csv')
        existing = pd.read_csv(target, dtype=str, keep_default_na=False)
        # Preserve every existing decision. Only add previously absent associations.
        keys = pd.MultiIndex.from_frame(existing[['county_fips', 'load_zone']])
        new = candidates[~pd.MultiIndex.from_frame(candidates[['county_fips', 'load_zone']]).isin(keys)]
        pd.concat([existing, new], ignore_index=True).to_csv(target, index=False)
    report = dict(source=EIA_URL, year=2025, county_count=screening.county_fips.nunique(),
        utility_zone_rules_sha256=hashlib.sha256(rule_bytes).hexdigest(),
        texas_identified_utility_count=evidence.loc[~evidence.withheld_utility_identity, 'utility_id'].nunique(),
        withheld_county_utility_rows=int(evidence.withheld_utility_identity.sum()), county_utility_rows=len(evidence),
        proposed_county_zone_associations=len(candidates), counties_with_candidates=candidates.county_fips.nunique(),
        baseline_assignments_approved=0, candidate_sets_exhaustive=False,
        manual_action='Request a complete 2025 county/load-zone crosswalk and independent coverage evidence from ERCOT; see docs/ERCOT_DATA_REQUEST.md.')
    (out / 'evidence_report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['download', 'build'])
    parser.add_argument('--apply-candidates', action='store_true')
    args = parser.parse_args()
    if args.command == 'download':
        download(EIA_URL, EIA_PATH, period='2025', version='2025 final data')
    else:
        build(args.apply_candidates)


if __name__ == '__main__':
    main()
