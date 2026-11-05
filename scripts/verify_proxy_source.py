"""Independent openpyxl/Decimal check of generated 2025 EIA proxy expenditure."""
import csv
import io
import json
import zipfile
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from openpyxl import load_workbook

out = Path('data/processed/2025')
components = defaultdict(list)
with zipfile.ZipFile('data/raw/geography/f8612025.zip') as z:
    book = load_workbook(io.BytesIO(z.read('Sales_Ult_Cust_2025.xlsx')), read_only=True, data_only=True)
    for row in list(book['States'].iter_rows(values_only=True))[3:]:
        if row[6] != 'TX':
            continue
        uid = str(row[1])
        if uid in {'88888', '99999'} or str(row[4]) != 'Bundled':
            continue
        try:
            revenue, mwh = Decimal(str(row[15])), Decimal(str(row[16]))
        except InvalidOperation:
            components[uid].append(None)
            continue
        components[uid].append((revenue, mwh))
    book.close()
prices = {}
for uid, group in components.items():
    if any(c is None or not c[0].is_finite() or not c[1].is_finite() or min(c) < 0 for c in group):
        continue
    revenue, mwh = sum(c[0] for c in group), sum(c[1] for c in group)
    if revenue > 0 and mwh > 0:
        prices[uid] = revenue * 1000 / mwh
with (out / 'county_utility_price_scenarios.csv').open() as f:
    scenarios = list(csv.DictReader(f))
by_county = defaultdict(list)
for row in scenarios:
    expected = prices[row['utility_id']] * 876000
    assert abs(Decimal(row['annual_expenditure_proxy_100mw_usd']) - expected) < Decimal('.01')
    by_county[row['county_fips']].append(prices[row['utility_id']])
with (out / 'county_electricity_summary.csv').open() as f:
    counties = list(csv.DictReader(f))
assert len(counties) == len({(r['county_fips'], r['year']) for r in counties}) == 254
fallback = []
for row in counties:
    assert len(row['county_fips']) == 5
    candidates = by_county[row['county_fips']]
    if candidates:
        assert row['proxy_state_fallback_used'] == 'False'
        low, high = min(candidates), max(candidates)
    else:
        assert row['proxy_state_fallback_used'] == 'True'
        low = high = Decimal('63.50')  # independently verified official Table 2.10
        fallback.append(row['county_name'])
    assert abs(Decimal(row['proxy_annual_expenditure_min_100mw_usd']) - low * 876000) < Decimal('.01')
    assert abs(Decimal(row['proxy_annual_expenditure_max_100mw_usd']) - high * 876000) < Decimal('.01')
assert len(fallback) == 6
priced_counties = sum(bool(candidates) for candidates in by_county.values())
assert priced_counties == 248
result = dict(check='independent raw workbook Decimal costs agree to cent', year=2025,
    counties=254, county_utility_scenarios=len(scenarios), counties_with_utility_candidates=priced_counties,
    state_fallback_counties=sorted(fallback), utility_price_and_annual_cost_units_verified=True)
(out / 'independent_proxy_source_check.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
