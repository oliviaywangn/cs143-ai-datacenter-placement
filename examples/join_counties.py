"""Usage: .venv/bin/python examples/join_counties.py teammate.csv joined.csv [2025]."""
import sys
import pandas as pd

year = int(sys.argv[3]) if len(sys.argv) > 3 else 2025
left = pd.read_csv(sys.argv[1], dtype={'county_fips': 'string'})
right = pd.read_csv(f'data/processed/{year}/county_electricity_summary.csv',
                    dtype={'county_fips': 'string'})
if not left.county_fips.str.fullmatch(r'\d{5}').all():
    raise ValueError('county_fips must be five-digit strings')
keys = ['county_fips', 'year'] if 'year' in left else ['county_fips']
joined = left.merge(right, on=keys, how='left', validate='many_to_one', suffixes=('', '_electricity'))
assert len(joined) == len(left)
joined.to_csv(sys.argv[2], index=False)
