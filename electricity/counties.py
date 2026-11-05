"""County identifiers and independent, evidence-gated coverage and zone inputs."""
import zipfile
from pathlib import Path
import pandas as pd
from .acquire import register

COVERAGE_COLUMNS = ['county_fips', 'ercot_coverage_status', 'coverage_source', 'coverage_vintage',
                    'coverage_method', 'approved', 'notes']
MAPPING_COLUMNS = ['county_fips', 'load_zone', 'mapping_method', 'mapping_source',
                   'mapping_vintage', 'mapping_confidence', 'land_area_share',
                   'needs_manual_review', 'approved', 'notes']


def read_evidence(path, columns):
    if not Path(path).exists():
        return pd.DataFrame(columns=columns)
    d = pd.read_csv(path, dtype=str, keep_default_na=False)
    if not set(columns).issubset(d.columns):
        raise ValueError(f'{path}: required columns: {columns}')
    for c in ['approved', 'needs_manual_review']:
        if c in d:
            if not d[c].str.lower().isin(['true', 'false']).all():
                raise ValueError(f'{path}: {c} must be true/false')
            d[c] = d[c].str.lower().eq('true')
    return d


def build_reference(config, zones):
    path = Path(config['county_gazetteer'])
    register(path)
    with zipfile.ZipFile(path) as z:
        d = pd.read_csv(z.open(z.namelist()[0]), sep='|', dtype={'GEOID': str})
    d.columns = d.columns.str.strip()
    d = d[d.USPS.eq('TX')].rename(columns={'GEOID': 'county_fips', 'NAME': 'county_name',
                   'INTPTLAT': 'representative_latitude', 'INTPTLONG': 'representative_longitude'})
    d = d[['county_fips', 'county_name', 'representative_latitude', 'representative_longitude']].copy()
    if len(d) != 254 or d.county_fips.nunique() != 254 or not d.county_fips.str.fullmatch(r'48\d{3}').all():
        raise ValueError('Census county reference must contain exactly 254 unique Texas FIPS')
    coverage = read_evidence(config['coverage_file'], COVERAGE_COLUMNS)
    associations = read_evidence(config['associations_file'], MAPPING_COLUMNS)
    for table in [coverage, associations]:
        if not table.county_fips.isin(d.county_fips).all():
            raise ValueError('Mapping evidence references unknown county FIPS (five-digit strings required)')
    if coverage.county_fips.duplicated().any():
        raise ValueError('Coverage must have one record per county')
    if associations.duplicated(['county_fips', 'load_zone']).any():
        raise ValueError('Duplicate county-zone association')
    if not associations.load_zone.isin(zones).all():
        raise ValueError('County-zone evidence references a zone absent from selected-year price data')
    if not coverage.ercot_coverage_status.isin(['inside', 'outside', 'partial', 'unknown']).all():
        raise ValueError('Invalid coverage status')
    if not associations.mapping_confidence.isin(['high', 'medium', 'low']).all():
        raise ValueError('Mapping confidence must be high/medium/low')
    for table, fields in [(coverage, ['coverage_source', 'coverage_vintage', 'coverage_method']),
                          (associations, ['mapping_source', 'mapping_vintage', 'mapping_method'])]:
        if len(table) and table[fields].eq('').any().any():
            raise ValueError('Every evidence row requires source, vintage, and method')
    # This implementation accepts reviewed crosswalks. It intentionally does not
    # accept area shares without a separately validated polygon-overlay workflow.
    if associations.land_area_share.ne('').any():
        raise ValueError('Land-area shares require a validated polygon workflow; leave empty in reviewed crosswalks')
    d = d.merge(coverage, on='county_fips', how='left', validate='one_to_one')
    for c in COVERAGE_COLUMNS[1:]:
        if c != 'approved':
            d[c] = d[c].fillna('')
    credible_coverage = d.approved.eq(True) & d.coverage_source.ne('') & d.coverage_vintage.eq(str(config['year']))
    d['ercot_coverage_status'] = d.ercot_coverage_status.where(credible_coverage, 'unknown').replace('', 'unknown')
    d = d.rename(columns={'notes': 'mapping_notes'}).drop(columns='approved')
    d['mapping_status'] = 'unresolved'
    d['candidate_load_zones'], d['selected_load_zone'] = '', ''
    d['mapping_method'], d['mapping_confidence'] = '', ''
    d['needs_manual_review'] = True
    d['county_reference_vintage'] = config['county_vintage']
    associations = associations.merge(d[['county_fips', 'county_name']], on='county_fips', validate='many_to_one')
    for i, county in d.iterrows():
        a = associations[associations.county_fips.eq(county.county_fips)]
        candidates = sorted(a.load_zone)
        d.at[i, 'candidate_load_zones'] = '|'.join(candidates)
        d.at[i, 'mapping_method'] = '|'.join(sorted(set(a.mapping_method)))
        d.at[i, 'mapping_confidence'] = '|'.join(sorted(set(a.mapping_confidence)))
        if len(a):
            d.at[i, 'mapping_notes'] += '; ' + ' '.join(sorted(set(a.notes)))
        if county.ercot_coverage_status == 'outside':
            if candidates:
                raise ValueError(f'Outside county has load-zone associations: {county.county_fips}')
            d.at[i, 'mapping_status'] = 'outside'
            d.at[i, 'needs_manual_review'] = False
        elif len(a) > 1:
            d.at[i, 'mapping_status'] = 'multiple_zones'
        elif (len(a) == 1 and county.ercot_coverage_status == 'inside'
              and bool(a.iloc[0].approved) and not bool(a.iloc[0].needs_manual_review)
              and a.iloc[0].mapping_confidence == 'high'
              and a.iloc[0].mapping_vintage == str(config['year'])):
            d.at[i, 'mapping_status'] = 'single_zone'
            d.at[i, 'selected_load_zone'] = a.iloc[0].load_zone
            d.at[i, 'needs_manual_review'] = False
        if d.at[i, 'needs_manual_review']:
            d.at[i, 'mapping_notes'] += ('; Coverage and zone evidence must be resolved independently; '
                 'no baseline price assigned. Geographic screening does not establish parcel service.')
    return d.sort_values('county_fips'), associations


def county_outputs(reference, associations, annual, year):
    metrics = [c for c in annual.columns if c not in ['load_zone', 'year']]
    county = reference.copy()
    county['year'] = year
    county = county.merge(annual.drop(columns='year'), left_on='selected_load_zone', right_on='load_zone',
                          how='left', validate='many_to_one').drop(columns='load_zone')
    if len(county) != 254 or county.duplicated(['county_fips', 'year']).any():
        raise ValueError('County join multiplied rows')
    forbidden = ~county.mapping_status.eq('single_zone')
    if county.loc[forbidden, metrics].notna().any().any():
        raise ValueError('Unexplained metrics assigned to unresolved/outside county')
    candidates = associations.merge(reference[['county_fips', 'mapping_status', 'ercot_coverage_status']],
                                    on='county_fips', validate='many_to_one')
    candidates = candidates[candidates.mapping_status.ne('single_zone')]
    scenarios = candidates.merge(annual, on='load_zone', how='left', validate='many_to_one')
    if scenarios.empty:
        scenarios['year'] = pd.Series(dtype=int)
    review = reference[reference.needs_manual_review].copy()
    evidence = associations.groupby('county_fips').mapping_source.agg(lambda x: '|'.join(sorted(set(x))))
    review['zone_evidence'] = review.county_fips.map(evidence).fillna('')
    review['decision_needed'] = ('Establish inside/outside/partial coverage from independent dated evidence; '
        'identify all intersecting/serving LZ_ codes; record source, vintage, confidence and approval. '
        'Do not choose a baseline for partial coverage or multiple candidates.')
    return county, scenarios, review
