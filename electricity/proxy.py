"""County utility memberships and industrial retail price proxies, separate from DAM."""
import calendar
import hashlib
import json
import math
import re
import zipfile
from html.parser import HTMLParser
from pathlib import Path

import pandas as pd

from .acquire import download, register
from .geography import RTOS, join_counties

STATE_URL = 'https://www.eia.gov/electricity/annual/table.php?t=epa_02_10.html'
LIMITATIONS = ('Historical utility/state industrial average applied to 100 MW constant facility demand. '
    'County utility membership does not establish parcel availability, capacity, a quoted tariff, '
    'or an ERCOT load zone. Range covers priced candidates only; no utility or county consumption weights.')


class TableRows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.row, self.cell = [], [], None

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.row = []
        elif tag in {'td', 'th'}:
            self.cell = ''

    def handle_data(self, text):
        if self.cell is not None:
            self.cell += text

    def handle_endtag(self, tag):
        if tag in {'td', 'th'} and self.cell is not None:
            self.row.append(' '.join(self.cell.split()))
            self.cell = None
        elif tag == 'tr':
            self.rows.append(self.row)


def state_benchmark(html, year):
    """Read Texas industrial price from the captured official table, verifying year/units."""
    if 'Cents per Kilowatthour' not in html or 'Table 2.10.' not in html:
        raise ValueError('Expected EIA Table 2.10 with cents/kWh units')
    parser = TableRows()
    parser.feed(html)
    headers = [r for r in parser.rows if 'Industrial' in r and 'Residential' in r]
    years = [r for r in parser.rows if len(r) == 11 and r[1].startswith('Year ')]
    texas = [r for r in parser.rows if r and r[0] == 'Texas']
    if len(headers) != 1 or len(years) != 1 or len(texas) != 1 or len(texas[0]) != 11:
        raise ValueError('Unexpected state-price table layout')
    start = 1 + (headers[0].index('Industrial') - 1) * 2
    columns = [i for i in [start, start + 1] if years[0][i] == f'Year {year}']
    if len(columns) != 1:
        raise ValueError(f'State benchmark does not contain {year}; supply a matching archived table')
    price = float(texas[0][columns[0]]) * 10  # 1 cent/kWh = $10/MWh
    if not math.isfinite(price) or price <= 0:
        raise ValueError('Invalid statewide industrial price')
    return price


def read_sales(z, year, member=None):
    member = member or f'Sales_Ult_Cust_{year}.xlsx'
    top = pd.read_excel(z.open(member), header=None, nrows=3, keep_default_na=False)
    locations = [i for i, c in enumerate(top.iloc[0]) if str(c).strip() == 'INDUSTRIAL']
    if len(locations) != 1:
        raise ValueError(f'{member}: cannot identify industrial sector')
    i = locations[0]
    if list(top.iloc[1, i:i + 3]) != ['Revenues', 'Sales', 'Customers'] or list(top.iloc[2, i:i + 3]) != ['Thousand Dollars', 'Megawatthours', 'Count']:
        raise ValueError(f'{member}: unexpected industrial units/columns')
    d = pd.read_excel(z.open(member), header=2, dtype=str, keep_default_na=False)
    d = d[d.State.eq('TX')].copy()
    if not d['Data Year'].eq(str(year)).all():
        raise ValueError('EIA source year mismatch')
    named = d[~d['Utility Number'].isin(['88888', '99999'])]
    if named.duplicated(['Utility Number', 'State', 'BA Code', 'Part', 'Service Type']).any():
        raise ValueError(f'{member}: duplicate utility/state/BA/service component')
    d['source_row'] = d.index + 4
    d['source_member'] = member
    d['revenue_thousand_usd'] = d.iloc[:, i]
    d['sales_mwh'] = d.iloc[:, i + 1]
    d['industrial_customers'] = d.iloc[:, i + 2]
    return d.rename(columns={'Utility Number': 'utility_id', 'Utility Name': 'utility_name',
        'Data Year': 'year', 'Part': 'part', 'Service Type': 'service_type',
        'BA Code': 'ba_code', 'Data Type\nO = Observed\nI = Imputed': 'observation_type'})


def utility_prices(sales):
    """Aggregate reported BA components before dividing; never average row prices."""
    rows, audit = [], []
    for utility_id, g in sales.groupby('utility_id', sort=True):
        reason = ''
        if utility_id in {'88888', '99999'} or g.utility_name.str.contains('Withheld|Adjustment', case=False).any():
            reason = 'anonymous_or_adjustment_identity'
        elif not g.service_type.eq('Bundled').all():
            reason = 'not_bundled_service'
        revenue = pd.to_numeric(g.revenue_thousand_usd, errors='coerce')
        energy = pd.to_numeric(g.sales_mwh, errors='coerce')
        if not reason and (revenue.isna().any() or energy.isna().any() or
                           not revenue.map(math.isfinite).all() or not energy.map(math.isfinite).all()):
            reason = 'missing_or_invalid_industrial_component'
        if not reason and ((revenue < 0).any() or (energy < 0).any()):
            reason = 'negative_industrial_component'
        if not reason and (energy.sum() <= 0 or revenue.sum() <= 0):
            reason = 'no_positive_industrial_revenue_and_sales'
        if not reason and (g.utility_name.nunique() != 1 or g.year.nunique() != 1):
            raise ValueError('Conflicting utility identity/year in sales components')
        for _, source in g.iterrows():
            audit.append(dict(utility_id=utility_id, source_member=source.source_member,
                source_row=source.source_row, ba_code=source.ba_code, part=source.part,
                service_type=source.service_type, revenue_thousand_usd=source.revenue_thousand_usd,
                sales_mwh=source.sales_mwh, observation_type=source.observation_type,
                price_eligibility='eligible' if not reason else reason))
        if reason:
            continue
        rows.append(dict(utility_id=utility_id, utility_name=g.iloc[0].utility_name,
            year=int(g.iloc[0].year), industrial_revenue_usd=float(revenue.sum() * 1000),
            industrial_sales_mwh=float(energy.sum()), industrial_price_proxy_usd_per_mwh=float(revenue.sum() * 1000 / energy.sum()),
            service_type='Bundled', source_component_count=len(g),
            source_balancing_authorities='|'.join(sorted(set(g.ba_code) - {''})),
            contains_imputed_data=bool(g.observation_type.ne('O').any()),
            observation_types='|'.join(sorted(set(g.observation_type))),
            source_members='|'.join(sorted(set(g.source_member))),
            source_rows='|'.join(map(str, sorted(g.source_row))),
            price_basis='utility_state_industrial_revenue_divided_by_sales', limitations=LIMITATIONS))
    columns = ['utility_id', 'utility_name', 'year', 'industrial_revenue_usd', 'industrial_sales_mwh',
        'industrial_price_proxy_usd_per_mwh', 'service_type', 'source_component_count',
        'source_balancing_authorities', 'contains_imputed_data', 'observation_types',
        'source_members', 'source_rows', 'price_basis', 'limitations']
    return pd.DataFrame(rows, columns=columns), pd.DataFrame(audit)


def affiliation_evidence(service, utility, ba_rows):
    """Report utility affiliations. Do not infer a county footprint or settlement zone."""
    info = {}
    for uid in service.utility_id.unique():
        if uid in {'88888', '99999'}:
            info[uid] = (False, False, '', '')
            continue
        u = utility[utility['Utility Number'].eq(uid)]
        rtos = sorted(r for r in RTOS if u[r].eq('Y').any())
        bas = sorted(set(ba_rows.loc[ba_rows.utility_id.eq(uid), 'ba_code']) - {'', '.', 'N/A', 'NA', 'UNK', '99999', '88888'})
        ercot = 'ERCOT' in rtos or 'ERCO' in bas
        other = bool(set(rtos) - {'ERCOT', 'Other'}) or bool(set(bas) - {'ERCO'})
        info[uid] = (ercot, other, '|'.join(rtos), '|'.join(bas))
    d = service.copy()
    d['utility_reports_ercot'] = d.utility_id.map(lambda u: info[u][0])
    d['utility_reports_other_grid'] = d.utility_id.map(lambda u: info[u][1])
    d['utility_reported_rtos'] = d.utility_id.map(lambda u: info[u][2])
    d['utility_reported_balancing_authorities'] = d.utility_id.map(lambda u: info[u][3])
    d['utility_affiliation_unknown'] = ~(d.utility_reports_ercot | d.utility_reports_other_grid)
    return d


def county_ranges(reference, memberships, prices, year, facility_mw, benchmark):
    hours = 24 * (366 if calendar.isleap(year) else 365)
    energy = facility_mw * hours
    scenarios = memberships.merge(prices.drop(columns=['utility_name', 'year']), on='utility_id', how='inner', validate='many_to_one')
    scenarios['year'] = year
    scenarios['annual_energy_mwh_100mw'] = energy
    scenarios['annual_expenditure_proxy_100mw_usd'] = scenarios.industrial_price_proxy_usd_per_mwh * energy
    rows = []
    for _, county in reference.iterrows():
        g = memberships[memberships.county_fips.eq(county.county_fips)]
        priced = scenarios[scenarios.county_fips.eq(county.county_fips)]
        has_e, has_o = bool(g.utility_reports_ercot.any()), bool(g.utility_reports_other_grid.any())
        affiliation = ('ercot_and_other_reported' if has_e and has_o else 'ercot_reported_only' if has_e
                       else 'other_grid_reported_only' if has_o else 'unknown')
        fallback = priced.empty
        incomplete_candidates = len(priced) < len(g)
        small_samples = not fallback and bool(priced.industrial_sales_mwh.lt(energy).all())
        low = benchmark if fallback else float(priced.industrial_price_proxy_usd_per_mwh.min())
        high = benchmark if fallback else float(priced.industrial_price_proxy_usd_per_mwh.max())
        rows.append(dict(county_fips=county.county_fips, county_name=county.county_name, year=year,
            county_ercot_affiliation_proxy=affiliation,
            utility_membership_vintage=year, reported_utility_count=len(g),
            reported_utility_ids='|'.join(sorted(set(g.utility_id))),
            reported_utility_names='|'.join(sorted(set(g.utility_name))),
            utilities_reporting_ercot=int(g.utility_reports_ercot.sum()),
            utilities_reporting_other_grid=int(g.utility_reports_other_grid.sum()),
            utilities_without_grid_evidence=int(g.utility_affiliation_unknown.sum()),
            affiliation_evidence_scope='utility_state_affiliations_not_county_electrical_coverage',
            priced_utility_count=len(priced), priced_utility_ids='|'.join(sorted(set(priced.utility_id))),
            priced_utility_fraction=len(priced) / len(g) if len(g) else 0.0,
            proxy_price_basis='texas_industrial_average_fallback' if fallback else 'county_reported_utility_industrial_range',
            proxy_price_min_usd_per_mwh=low, proxy_price_max_usd_per_mwh=high,
            proxy_annual_expenditure_min_100mw_usd=low * energy,
            proxy_annual_expenditure_max_100mw_usd=high * energy,
            proxy_annual_energy_mwh_100mw=energy, proxy_state_benchmark_usd_per_mwh=benchmark,
            proxy_state_fallback_used=fallback,
            proxy_has_imputed_utility_prices=bool(priced.contains_imputed_data.any()),
            proxy_candidate_coverage_incomplete=incomplete_candidates,
            proxy_single_priced_utility=len(priced) == 1,
            proxy_facility_exceeds_all_candidate_industrial_sales=small_samples,
            proxy_range_scope='statewide_benchmark_single_value' if fallback else 'available_utility_candidates_not_exhaustive',
            proxy_hourly_volatility_available=False,
            proxy_notes=LIMITATIONS + (' State fallback supplies no county-specific variation; equal endpoints are not certainty bounds.' if fallback else
                ' Minimum/maximum are candidate extrema, not confidence bounds or guaranteed available offers.')))
    summary = pd.DataFrame(rows)
    if len(summary) != 254 or summary.duplicated(['county_fips', 'year']).any():
        raise ValueError('Proxy summary must have exactly one row for each of 254 county-year keys')
    if scenarios.duplicated(['county_fips', 'utility_id', 'year']).any():
        raise ValueError('Duplicate county-utility-year scenario')
    return summary, scenarios


def source_paths(config):
    year = config['year']
    p = config['eia_proxy']
    return Path(p['source_zip'].format(year=year)), Path(p['state_price_table'].format(year=year))


def fetch_proxy(config):
    year = config['year']
    archive, table = source_paths(config)
    attempts = config['max_download_attempts']
    download(f'https://www.eia.gov/electricity/data/eia861/zip/f861{year}.zip', archive, attempts, str(year))
    download(STATE_URL, table, attempts, f'State benchmark requested for {year}')
    # Current table contains two years only; never accept a different year silently.
    state_benchmark(table.read_text(), year)


def build_proxy(config, reference, output_dir):
    year = config['year']
    if config['facility_mw'] != 100:
        raise ValueError('Proxy cost schema requires 100 MW')
    archive, table = source_paths(config)
    register(archive, f'https://www.eia.gov/electricity/data/eia861/zip/f861{year}.zip', str(year))
    register(table, STATE_URL, f'State industrial benchmark for {year}')
    benchmark = state_benchmark(table.read_text(), year)
    with zipfile.ZipFile(archive) as z:
        sales = read_sales(z, year)
        delivery = read_sales(z, year, f'Delivery_Companies_{year}.xlsx')
        short = pd.read_excel(z.open(f'Short_Form_{year}.xlsx'), dtype=str, keep_default_na=False)
        short = short[short.State.eq('TX')].rename(columns={'Utility Number': 'utility_id', 'BA Code': 'ba_code'})
        territory = pd.read_excel(z.open(f'Service_Territory_{year}.xlsx'), sheet_name='Counties_States', dtype=str, keep_default_na=False)
        territory = territory[territory.State.eq('TX')]
        utility = pd.read_excel(z.open(f'Utility_Data_{year}.xlsx'), sheet_name='States', header=1, dtype=str, keep_default_na=False)
        utility = utility[utility.State.eq('TX')]
    for frame in [territory, utility, short]:
        if not frame['Data Year'].eq(str(year)).all():
            raise ValueError('EIA reference year mismatch')
    if territory.duplicated(['Utility Number', 'State', 'County']).any():
        raise ValueError('Duplicate EIA county-utility membership')
    service = join_counties(territory, reference).rename(columns={
        'Utility Number': 'utility_id', 'Utility Name': 'utility_name', 'County': 'source_county',
        'Data Year': 'year', 'State': 'state', 'Short Form': 'short_form'})
    memberships = affiliation_evidence(service, utility, pd.concat([sales, delivery, short], ignore_index=True))
    memberships['source_url'] = f'https://www.eia.gov/electricity/data/eia861/zip/f861{year}.zip'
    prices, audit = utility_prices(sales)
    prices['source_file'] = archive.as_posix()
    summary, scenarios = county_ranges(reference, memberships, prices, year, config['facility_mw'], benchmark)
    summary['proxy_source_file'] = archive.as_posix()
    summary['proxy_state_benchmark_source_file'] = table.as_posix()
    out = Path(output_dir)
    for name, frame in dict(utility_industrial_price_proxy=prices, county_utility_membership=memberships,
        county_utility_price_scenarios=scenarios, county_electricity_proxy_summary=summary,
        utility_price_eligibility_audit=audit).items():
        frame.to_csv(out / f'{name}.csv', index=False)
    affiliation_cols = ['county_fips', 'county_name', 'year', 'county_ercot_affiliation_proxy',
        'reported_utility_count', 'reported_utility_ids', 'utilities_reporting_ercot',
        'utilities_reporting_other_grid', 'utilities_without_grid_evidence', 'affiliation_evidence_scope']
    summary[affiliation_cols].to_csv(out / 'county_ercot_affiliation_proxy.csv', index=False)
    report = dict(year=year, status='complete_proxy_for_county_comparison', county_count=len(summary),
        counties_with_utility_price_candidates=int((~summary.proxy_state_fallback_used).sum()),
        statewide_fallback_count=int(summary.proxy_state_fallback_used.sum()),
        statewide_fallback_counties=summary.loc[summary.proxy_state_fallback_used, 'county_name'].tolist(),
        eligible_price_utilities=len(prices), linked_price_utilities=scenarios.utility_id.nunique(),
        county_utility_scenario_count=len(scenarios),
        counties_with_incomplete_priced_utility_coverage=int(summary.proxy_candidate_coverage_incomplete.sum()),
        counties_with_single_priced_utility=int(summary.proxy_single_priced_utility.sum()),
        counties_where_facility_exceeds_all_candidate_industrial_sales=int(summary.proxy_facility_exceeds_all_candidate_industrial_sales.sum()),
        affiliation_proxy_counts=summary.county_ercot_affiliation_proxy.value_counts().to_dict(),
        state_industrial_benchmark_usd_per_mwh=benchmark,
        priced_candidate_range_is_exhaustive=False, definitive_ercot_mapping_inferred=False,
        units='USD/MWh; expenditure USD; 100 MW total facility demand; annual elapsed hours',
        input_sha256={str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in [archive, table]},
        limitations=LIMITATIONS,
        checks_passed=['254 unique string county FIPS and county-year keys', 'many-to-one utility price join',
            'unique county-utility-year scenarios', 'no delivery-only price used as bundled price',
            'reported BA components aggregated before price ratio', 'no cross-county consumption weights',
            'no definite ERCOT footprint or load zone inferred', 'all counties have finite proxy cost endpoints'])
    costs = summary[['proxy_price_min_usd_per_mwh', 'proxy_price_max_usd_per_mwh',
        'proxy_annual_expenditure_min_100mw_usd', 'proxy_annual_expenditure_max_100mw_usd']]
    if not costs.map(math.isfinite).all().all() or (summary.proxy_price_min_usd_per_mwh > summary.proxy_price_max_usd_per_mwh).any():
        raise ValueError('Invalid proxy cost range')
    (out / 'proxy_quality_report.json').write_text(json.dumps(report, indent=2) + '\n')
    (out / 'PROXY_QUALITY_REPORT.md').write_text('\n'.join([
        f'# EIA county electricity proxy quality report — {year}', '',
        f"Status: {report['status']}. Exactly 254 unique county-year rows; no missing proxy cost endpoints.", '',
        f"Utility candidate ranges: {report['counties_with_utility_price_candidates']} counties; statewide fallback: {report['statewide_fallback_count']} counties.",
        'State fallback counties: ' + ', '.join(report['statewide_fallback_counties']) + '.',
        f'Texas industrial benchmark: ${benchmark:g}/MWh from the saved EIA Table 2.10.', '',
        f"Eligible bundled price utilities: {len(prices)}; linked price utilities: {report['linked_price_utilities']}; county/utility scenarios: {len(scenarios)}.", '',
        'Affiliation proxy counts: ' + json.dumps(report['affiliation_proxy_counts']) + '.', '',
        LIMITATIONS, '', 'ERCOT coverage and load-zone fields remain evidence-dependent. Proxy prices are retail industrial averages; DAM metrics remain wholesale hourly scenarios. They must not be added together.', '',
        'Passed: ' + '; '.join(report['checks_passed']) + '.', '',
        'Imputed EIA components are retained and flagged. Ineligible price records and reasons appear in utility_price_eligibility_audit.csv. State fallback endpoints coincide because one state benchmark is used, not because costs are known precisely.', '',
        f"Representativeness: {report['counties_with_incomplete_priced_utility_coverage']} counties lack prices for some listed utilities; {report['counties_with_single_priced_utility']} have one priced utility; in {report['counties_where_facility_exceeds_all_candidate_industrial_sales']} counties, annual facility energy exceeds every priced candidate's reported industrial sales. These flags describe proxy limitations; no values are clipped or automatically replaced."
    ]))
    return summary, report
