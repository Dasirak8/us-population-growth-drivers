"""Acquire and validate the pinned Census state population estimates."""

import csv
import hashlib
import io
import json
import time
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
SNAPSHOT = ROOT / 'data/population.csv'
LOCK = json.loads((ROOT / 'data/source-lock.json').read_text(encoding='utf-8'))
YEARS = range(2021, 2027)
STATE_FIPS = frozenset('01 02 04 05 06 08 09 10 11 12 13 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32 33 34 35 36 37 38 39 40 41 42 44 45 46 47 48 49 50 51 53 54 55 56'.split())
FIPS = STATE_FIPS | {'00'}
SOURCE_COLUMNS = {
    'closing': 'POPESTIMATE', 'growth': 'NPOPCHG_', 'births': 'BIRTHS',
    'deaths': 'DEATHS', 'natural': 'NATURALCHG', 'domestic': 'DOMESTICMIG',
    'international': 'INTERNATIONALMIG', 'net_mig': 'NETMIG', 'residual': 'RESIDUAL',
}
MEASURES = ('opening', *SOURCE_COLUMNS)
FIELDS = ('fips', 'name', 'year', *MEASURES)


def verify(payload, size, digest, label):
    if len(payload) != size or hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError(f'{label} does not match the locked size and SHA-256')
    return payload


def acquire(cache):
    """Validate an existing cache, or install a bounded verified download."""
    target = cache / LOCK['filename']
    size, digest = LOCK['bytes'], LOCK['sha256']
    if target.exists():
        with target.open('rb') as stream:
            return verify(stream.read(size + 1), size, digest, 'cached source')

    request = Request(LOCK['url'], headers={'User-Agent': 'population-growth-drivers/1.0',
                                            'Accept': 'text/csv, */*'})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=20) as response:
                payload = response.read(size + 1)
            break
        except (URLError, TimeoutError) as error:
            if attempt == 2 or (isinstance(error, HTTPError) and
                                error.code not in {429, 500, 502, 503, 504}):
                raise
            time.sleep(2 ** attempt)
    verify(payload, size, digest, 'downloaded source')
    cache.mkdir(parents=True, exist_ok=True)
    staged = None
    try:
        with NamedTemporaryFile(dir=cache, delete=False) as tmp:
            staged = Path(tmp.name)
            tmp.write(payload)
        # Do not overwrite a concurrently created cache entry.
        try:
            target.hardlink_to(staged)
        except FileExistsError:
            with target.open('rb') as stream:
                verify(stream.read(size + 1), size, digest, 'concurrent cached source')
    finally:
        if staged is not None:
            staged.unlink()
    return payload


def normalize(payload):
    reader = csv.DictReader(io.StringIO(payload.decode('utf-8-sig'), newline=''))
    required = {'SUMLEV', 'STATE', 'NAME', 'POPESTIMATE2020'} | {
        f'{prefix}{year}' for prefix in SOURCE_COLUMNS.values() for year in YEARS
    }
    if not required.issubset(reader.fieldnames or ()):
        raise ValueError('unexpected Census source schema')
    rows = []
    for row in reader:
        level, fips = row['SUMLEV'], row['STATE']
        if level != '010' and not (level == '040' and fips in STATE_FIPS):
            continue
        for year in YEARS:
            rows.append({
                'fips': fips, 'name': row['NAME'], 'year': year,
                'opening': int(row[f'POPESTIMATE{year - 1}']),
                **{key: int(row[f'{prefix}{year}']) for key, prefix in SOURCE_COLUMNS.items()},
            })
    validate(rows)
    return sorted(rows, key=lambda r: (r['fips'], r['year']))


def validate(rows):
    by_key = {}
    for row in rows:
        key = (row['fips'], row['year'])
        if key in by_key:
            raise ValueError(f'duplicate population key: {key}')
        by_key[key] = row
    if set(by_key) != {(fips, year) for fips in FIPS for year in YEARS}:
        raise ValueError('population panel coverage does not match the U.S., 50 states and D.C.')
    if any(by_key['00', year]['name'] != 'United States' for year in YEARS):
        raise ValueError('missing United States benchmark')
    for (fips, year), r in by_key.items():
        if (min(r['opening'], r['closing']) <= 0 or min(r['births'], r['deaths']) < 0
                or r['closing'] - r['opening'] != r['growth']
                or r['births'] - r['deaths'] != r['natural']
                or r['domestic'] + r['international'] != r['net_mig']
                or r['natural'] + r['net_mig'] + r['residual'] != r['growth']):
            raise ValueError(f'accounting identity failed for {fips}/{year}')
        if year - 1 in YEARS and by_key[fips, year - 1]['closing'] != r['opening']:
            raise ValueError(f'discontinuous population series for {fips}/{year}')
    for year in YEARS:
        for key in MEASURES:
            if sum(by_key[fips, year][key] for fips in STATE_FIPS) != by_key['00', year][key]:
                raise ValueError(f'state sum differs from published national {key} for {year}')


def csv_bytes(rows, fields):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode('utf-8')


def lock_snapshot(payload):
    return verify(payload, LOCK['snapshot_bytes'], LOCK['snapshot_sha256'], 'snapshot')


def load_snapshot(path):
    payload = lock_snapshot(path.read_bytes())
    reader = csv.DictReader(io.StringIO(payload.decode('utf-8'), newline=''))
    if tuple(reader.fieldnames or ()) != FIELDS:
        raise ValueError('unexpected normalized snapshot schema')
    rows = [{'fips': row['fips'], 'name': row['name'],
             **{key: int(row[key]) for key in ('year', *MEASURES)}} for row in reader]
    validate(rows)
    return rows
