"""Independent raw-workbook check of the checked-in 2025 outputs (no pipeline imports)."""
import csv
import io
import json
import zipfile
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from openpyxl import load_workbook

archive = next(Path('data/raw/prices/2025').glob('*.zip'))
counts, sums = Counter(), defaultdict(Decimal)
transition = defaultdict(list)
with zipfile.ZipFile(archive) as z:
    book = load_workbook(io.BytesIO(z.read(z.namelist()[0])), read_only=True, data_only=True)
    for sheet in book:
        rows = sheet.iter_rows(values_only=True)
        header = next(rows)
        assert header == ('Delivery Date', 'Hour Ending', 'Repeated Hour Flag', 'Settlement Point', 'Settlement Point Price')
        for date, he, flag, point, price in rows:
            if not point.startswith('LZ_'):
                continue
            counts[point] += 1
            sums[point] += Decimal(str(price)) * 100
            if date in ['03/09/2025', '11/02/2025']:
                transition[point, date].append((he, flag))
    book.close()
with Path('data/processed/2025/load_zone_annual_summary.csv').open() as f:
    annual = list(csv.DictReader(f))
assert len(annual) == len(counts) == 8
for row in annual:
    zone = row['load_zone']
    assert counts[zone] == int(row['observed_interval_count']) == 8760
    assert abs(Decimal(row['annual_energy_cost_100mw_usd']) - sums[zone]) < Decimal('.01')
    spring, fall = transition[zone, '03/09/2025'], transition[zone, '11/02/2025']
    assert len(spring) == 23 and ('03:00', 'N') not in spring
    assert len(fall) == 25 and ('02:00', 'N') in fall and ('02:00', 'Y') in fall
result = {'check': 'independent openpyxl/Decimal aggregation agrees with processed prices',
          'zone_count': len(counts), 'intervals_per_zone': 8760, 'spring_hours_per_zone': 23,
          'autumn_hours_per_zone': 25, 'annual_costs_match_raw_to_cent': True}
Path('data/processed/2025/independent_source_check.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
