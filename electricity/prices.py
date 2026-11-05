"""Parse inspected NP4-180-ER monthly workbooks or equivalent local CSVs."""
import io
import re
import zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from .acquire import register

HOURLY_COLUMNS = ['operating_date', 'source_hour_ending', 'source_dst_indicator',
                  'interval_start_utc', 'interval_end_utc', 'interval_start_local',
                  'interval_end_local', 'load_zone', 'price_usd_per_mwh', 'source_file',
                  'source_sheet', 'source_row', 'quality_flag']
ALIASES = {
    'deliverydate': 'operating_date', 'hourending': 'source_hour_ending',
    'repeatedhourflag': 'source_dst_indicator', 'dstflag': 'source_dst_indicator',
    'settlementpoint': 'load_zone', 'settlementpointprice': 'price_usd_per_mwh',
}


def expected_intervals(year):
    return pd.date_range(f'{year}-01-01', f'{year + 1}-01-01', freq='h',
                         tz='America/Chicago', inclusive='left').tz_convert('UTC')


def tables(data, filename, source):
    if filename.lower().endswith('.csv'):
        yield pd.read_csv(io.BytesIO(data), dtype=str, keep_default_na=False), source, ''
    elif filename.lower().endswith('.xlsx'):
        book = pd.ExcelFile(io.BytesIO(data))
        for sheet in book.sheet_names:
            yield pd.read_excel(book, sheet, dtype=str, keep_default_na=False), source, sheet
    else:
        raise ValueError(f'Unsupported input format: {filename}')


def read_sources(directory):
    for p in sorted(Path(directory).glob('*')):
        if p.suffix.lower() not in {'.csv', '.xlsx', '.zip'}:
            continue
        register(p)
        if p.suffix.lower() == '.zip':
            with zipfile.ZipFile(p) as z:
                members = [n for n in z.namelist() if n.lower().endswith(('.xlsx', '.csv')) and not n.startswith('__MACOSX/')]
                if not members:
                    raise ValueError(f'No CSV/XLSX in {p}')
                for name in sorted(members):
                    yield from tables(z.read(name), name, f'{p.as_posix()}!{name}')
        else:
            yield from tables(p.read_bytes(), p.name, p.as_posix())


def normalize(frame, source, sheet, year):
    renames = {c: ALIASES.get(re.sub(r'[^a-z]', '', c.lower()), c) for c in frame.columns}
    d = frame.rename(columns=renames).copy()
    required = {'operating_date', 'source_hour_ending', 'load_zone', 'price_usd_per_mwh'}
    if not required.issubset(d.columns) or d.columns.duplicated().any():
        raise ValueError(f'{source}/{sheet}: not a supported DAM SPP schema: {list(frame.columns)}')
    if 'source_dst_indicator' not in d:
        d['source_dst_indicator'] = ''
    for c in required | {'source_dst_indicator'}:
        d[c] = d[c].astype(str).str.strip()
    # Discover LZ_ codes, exclude HB_ hubs and all resource nodes; no four-zone list.
    excluded = d[~d.load_zone.str.startswith('LZ_')].groupby('load_zone').size().to_dict()
    if (d.load_zone.str.startswith('LZ_') & ~d.load_zone.str.match(r'^LZ_[A-Z0-9_]+$')).any():
        raise ValueError(f'{source}/{sheet}: unrecognized load-zone code format; inspect source')
    d = d[d.load_zone.str.match(r'^LZ_[A-Z0-9_]+$')].copy()
    d['source_file'], d['source_sheet'], d['source_row'] = source, sheet, d.index + 2
    d['quality_flag'] = ''
    dates = pd.to_datetime(d.operating_date, format='mixed', errors='coerce')
    d.loc[dates.isna(), 'quality_flag'] = 'invalid_operating_date'
    d['operating_date'] = dates.dt.strftime('%Y-%m-%d')
    # Retain invalid dates in audit; exclude valid dates belonging to other years.
    d = d[dates.isna() | dates.dt.year.eq(year)].copy()
    he = d.source_hour_ending.str.extract(r'^(\d{1,2})(?::00)?(?:\.0)?$')[0]
    hours = pd.to_numeric(he, errors='coerce')
    bad_he = hours.isna() | ~hours.between(1, 24)
    d.loc[bad_he, 'quality_flag'] = 'invalid_hour_ending'
    price = pd.to_numeric(d.price_usd_per_mwh, errors='coerce')
    price = price.where(np.isfinite(price))
    d.loc[price.isna(), 'quality_flag'] += ';invalid_price'
    d['price_usd_per_mwh'] = price
    # Label HE h denotes local start h-1, NOT naive local end h. This handles
    # HE02 ending at 03:00 on spring day, and the two HE02s on autumn day.
    naive = pd.to_datetime(d.operating_date, errors='coerce') + pd.to_timedelta(hours - 1, unit='h')
    naive = naive.where(~bad_he)
    first = naive.dt.tz_localize('America/Chicago', ambiguous=True, nonexistent='NaT')
    second = naive.dt.tz_localize('America/Chicago', ambiguous=False, nonexistent='NaT')
    ambiguous = first.notna() & second.notna() & first.ne(second)
    flag = d.source_dst_indicator.str.upper()
    valid_flag = flag.isin(['N', 'Y', ''])
    unresolved = (ambiguous & ~flag.isin(['N', 'Y'])) | ~valid_flag | (flag.eq('Y') & ~ambiguous)
    start = first.where(~(ambiguous & flag.eq('Y')), second)
    start = start.where(~unresolved)
    d.loc[unresolved, 'quality_flag'] += ';unresolved_repeated_hour_flag'
    d.loc[start.isna(), 'quality_flag'] += ';invalid_or_unresolved_timestamp'
    d['interval_start_utc'] = start.dt.tz_convert('UTC')
    d['interval_end_utc'] = d.interval_start_utc + np.timedelta64(1, 'h')
    d['interval_start_local'] = start.map(lambda x: x.isoformat() if pd.notna(x) else '')
    d['interval_end_local'] = d.interval_end_utc.dt.tz_convert('America/Chicago').map(lambda x: x.isoformat() if pd.notna(x) else '')
    d['quality_flag'] = d.quality_flag.str.strip(';').replace('', 'ok')
    return d[HOURLY_COLUMNS], excluded


def clean(frames):
    d = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=HOURLY_COLUMNS)
    unresolved = d[d.interval_start_utc.isna()].copy()
    valid = d[d.interval_start_utc.notna()].copy()
    rawkey = ['operating_date', 'source_hour_ending', 'source_dst_indicator', 'load_zone', 'price_usd_per_mwh']
    duplicates = valid[valid.duplicated(rawkey, keep=False)].copy()
    # Exact source-record replicas are collapsed only after exporting every copy.
    valid = valid.drop_duplicates(rawkey)
    key = ['load_zone', 'interval_start_utc']
    conflicts = valid[valid.duplicated(key, keep=False)].copy()
    out = valid.drop_duplicates(key).copy()
    if not conflicts.empty:
        keys = pd.MultiIndex.from_frame(conflicts[key])
        mask = pd.MultiIndex.from_frame(out[key]).isin(keys)
        out.loc[mask, 'price_usd_per_mwh'] = np.nan
        out.loc[mask, 'quality_flag'] = 'conflicting_records'
    return out.sort_values(key), duplicates, conflicts, unresolved


def summarize(hourly, zones, config):
    year = config['year']
    expected = expected_intervals(year)
    rows, missing = [], []
    for zone in sorted(zones):
        g = hourly[hourly.load_zone.eq(zone)]
        g = g[g.quality_flag.eq('ok') & g.price_usd_per_mwh.notna()]
        g = g[g.interval_start_utc.isin(expected)]
        p = g.price_usd_per_mwh.astype(float)
        absent = expected.difference(pd.DatetimeIndex(g.interval_start_utc))
        missing.extend({'load_zone': zone, 'interval_start_utc': t} for t in absent)
        duration = (g.interval_end_utc - g.interval_start_utc).dt.total_seconds() / 3600
        cost = float((p * config['facility_mw'] * duration).sum()) if len(p) else np.nan
        complete = len(absent) == 0
        row = dict(year=year, load_zone=zone, expected_interval_count=len(expected),
                   observed_interval_count=len(p), missing_interval_count=len(absent),
                   coverage_fraction=len(p) / len(expected),
                   mean_price_usd_per_mwh=p.mean(), median_price_usd_per_mwh=p.median(),
                   std_price_usd_per_mwh=p.std(ddof=0), p05_price_usd_per_mwh=p.quantile(.05),
                   p95_price_usd_per_mwh=p.quantile(.95), min_price_usd_per_mwh=p.min(),
                   max_price_usd_per_mwh=p.max(), negative_price_hours=int(p.lt(0).sum()),
                   observed_energy_cost_100mw_usd=cost,
                   annual_energy_cost_100mw_usd=cost if complete else np.nan,
                   annual_cost_status='complete' if complete else 'incomplete_no_estimate')
        for threshold in config['spike_thresholds']:
            row[f'hours_above_{threshold:g}_usd_per_mwh'] = int(p.gt(threshold).sum())
        rows.append(row)
    return pd.DataFrame(rows), pd.DataFrame(missing, columns=['load_zone', 'interval_start_utc'])
