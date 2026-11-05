"""Bounded public downloads and append-only provenance; never overwrite raw bytes."""
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urljoin

CATALOG = 'https://www.ercot.com/misapp/GetReports.do?reportTypeId=13060'
PRODUCT = 'https://www.ercot.com/mp/data-products/data-product-details?id=NP4-180-ER'
MANIFEST = Path('data/raw/manifest.jsonl')


def register(path, url=None, reporting_period=None, downloaded_at=None, version=None):
    path = Path(path)
    entry = dict(path=path.as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                 bytes=path.stat().st_size, source_url=url, reporting_period=reporting_period,
                 file_version=version, downloaded_at_utc=downloaded_at,
                 registered_at_utc=datetime.now(timezone.utc).isoformat(),
                 acquisition='download' if downloaded_at else 'local_file_download_time_unknown')
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    previous = [json.loads(s) for s in MANIFEST.read_text().splitlines()] if MANIFEST.exists() else []
    matches = [e for e in previous if e['path'] == entry['path']]
    if matches:
        if matches[-1]['sha256'] != entry['sha256']:
            raise ValueError(f'Raw file changed since registration: {path}')
        # Append verified metadata learned after a local ingestion; raw bytes stay
        # immutable and previously known provenance is never silently replaced.
        known = matches[-1]
        additions = {k: entry[k] for k in ['source_url', 'reporting_period', 'file_version', 'downloaded_at_utc']
                     if known.get(k) is None and entry[k] is not None}
        if not additions:
            return known
        entry = dict(known, **additions)
        entry['registered_at_utc'] = datetime.now(timezone.utc).isoformat()
        if 'downloaded_at_utc' in additions:
            entry['acquisition'] = 'download_metadata_added_after_local_registration'
    with MANIFEST.open('a') as f:
        f.write(json.dumps(entry, sort_keys=True) + '\n')
    return entry


def download(url, path, attempts=2, period=None, version=None):
    path = Path(path)
    if path.exists():
        register(path, url, period, version=version)
        return path
    if not 1 <= attempts <= 3:
        raise ValueError('Download attempts must be between 1 and 3')
    error = None
    for attempt in range(attempts):
        try:
            with urlopen(Request(url, headers={'User-Agent': 'TexasCountyElectricityResearch/1.0'}), timeout=45) as r:
                data = r.read()
            if not data:
                raise ValueError('Empty download')
            if path.suffix in {'.zip', '.xlsx'} and not data.startswith(b'PK'):
                raise ValueError('Expected ZIP/Excel, received another format (possibly an access page)')
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as f:
                f.write(data)
            register(path, url, period, datetime.now(timezone.utc).isoformat(), version)
            return path
        except (OSError, ValueError) as exc:
            error = exc
            if attempt + 1 < attempts:
                time.sleep(1)
    raise RuntimeError(f'Download failed after {attempts} attempts: {url}. See MANUAL_STEPS.md. {error}')


def fetch(config):
    year = config['year']
    # Save a new catalog snapshot per retrieval so discovery evidence is preserved.
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    catalog = download(CATALOG, f'data/raw/evidence/ercot_13060_{stamp}.html', config['max_download_attempts'])
    matches = []
    for row in re.findall(r'<tr\b[^>]*>.*?</tr>', catalog.read_text(), re.S | re.I):
        name = re.search(r'(rpt\.[\w.]+DAMLZHBSPP_' + str(year) + r'\.zip)', row)
        link = re.search(r"href=['\"]([^'\"]*mirDownload[^'\"]*)", row)
        if name and link:
            matches.append((name[1], urljoin(CATALOG, link[1].replace('&amp;', '&'))))
    if not matches:
        raise RuntimeError(f'No annual archive for {year} in catalog. See MANUAL_STEPS.md.')
    # Preserve every listed version. Conflicts are quarantined, never silently superseded.
    for name, url in sorted(set(matches)):
        download(url, Path(config['raw_prices_dir'].format(year=year)) / name,
                 config['max_download_attempts'], str(year), name)
    vintage = config['county_vintage']
    url = f'https://www2.census.gov/geo/docs/maps-data/data/gazetteer/{vintage}_Gazetteer/{vintage}_Gaz_counties_national.zip'
    download(url, config['county_gazetteer'], config['max_download_attempts'], str(vintage))
