"""Bounded offline reference snapshots. Reported features are not live detections."""
from __future__ import annotations

import csv
from datetime import date, datetime, timezone
import io
import json
import math
import os
from pathlib import Path
import tempfile
import stat

from .request_errors import RequestValidationError

MAX_CSV_BYTES = 256 * 1024
MAX_ROWS = 1000
MAX_SNAPSHOT_BYTES = 1024 * 1024
REQUIRED = {'callsign', 'latitude', 'longitude', 'output_mhz'}
OPTIONAL = {'input_mhz', 'tone', 'mode', 'name'}


def text(value, limit, required=False):
    if not isinstance(value, str) or len(value) > limit or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise RequestValidationError('Invalid directory text field')
    value = value.strip()
    if required and not value:
        raise RequestValidationError('Required directory text field is empty')
    return value


def number(value, minimum, maximum):
    try:
        result = float(value)
    except (ValueError, TypeError, OverflowError) as exc:
        raise RequestValidationError('Invalid directory numeric field') from exc
    if not math.isfinite(result) or not minimum <= result <= maximum:
        raise RequestValidationError('Directory numeric field outside supported range')
    return result


def source_date(value):
    if value == '':
        return None
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value or parsed > datetime.now(timezone.utc).date():
            raise ValueError
    except (ValueError, TypeError) as exc:
        raise RequestValidationError('Source date must be YYYY-MM-DD, not in the future, or blank') from exc
    return value


def parse_import(body):
    if set(body) != {'csv', 'source', 'source_date', 'rights_confirmed', 'replace_confirmed'} or body['rights_confirmed'] is not True or body['replace_confirmed'] is not True:
        raise RequestValidationError('Explicit data rights and replacement confirmation required')
    source = text(body['source'], 200, True)
    as_of = source_date(body['source_date'])
    raw = body['csv']
    if not isinstance(raw, str) or len(raw.encode('utf-8', errors='replace')) > MAX_CSV_BYTES:
        raise RequestValidationError('CSV exceeds 256 KiB or is not text')
    rows = []
    seen = set()
    try:
        reader = csv.DictReader(io.StringIO(raw.removeprefix('\ufeff'), newline=''), strict=True)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not REQUIRED <= set(fields) <= REQUIRED | OPTIONAL:
            raise RequestValidationError('CSV requires callsign,latitude,longitude,output_mhz; optional input_mhz,tone,mode,name')
        for row in reader:
            if len(rows) >= MAX_ROWS or None in row or any(v is None for v in row.values()):
                raise RequestValidationError('CSV contains incomplete rows or exceeds 1000 records')
            item = {'callsign': text(row['callsign'], 32, True),
                    'latitude': number(row['latitude'], -85.05112878, 85.05112878),
                    'longitude': number(row['longitude'], -180, 180),
                    'output_mhz': number(row['output_mhz'], 0.001, 300000),
                    'input_mhz': number(row['input_mhz'], 0.001, 300000) if row.get('input_mhz', '').strip() else None,
                    **{k: text(row.get(k, ''), 120) for k in ('name', 'tone', 'mode')}}
            key = (item['callsign'].upper(), item['latitude'], item['longitude'], item['output_mhz'])
            if key in seen:
                raise RequestValidationError('Duplicate repeater record; original directory preserved')
            seen.add(key)
            rows.append(item)
    except csv.Error as exc:
        raise RequestValidationError('Invalid CSV syntax') from exc
    if not rows:
        raise RequestValidationError('CSV must contain at least one repeater')
    return {'format': 1, 'layer': 'amateur_repeaters', 'source': source, 'source_date': as_of,
            'imported_at': datetime.now(timezone.utc).isoformat(), 'records': rows}


def snapshot(folder: Path):
    path = folder / 'intelligence-repeaters.json'
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return {'layer': 'amateur_repeaters', 'state': 'empty', 'records': [], 'offline_available': False}
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise OSError('Unsafe reference file')
        raw = stream.read(MAX_SNAPSHOT_BYTES + 1)
    if len(raw) > MAX_SNAPSHOT_BYTES:
        raise ValueError('Reference snapshot too large')
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get('format') != 1 or data.get('layer') != 'amateur_repeaters' or not isinstance(data.get('records'), list) or not 1 <= len(data['records']) <= MAX_ROWS:
        raise ValueError('Invalid reference snapshot')
    if set(data) != {'format', 'layer', 'source', 'source_date', 'imported_at', 'records'}:
        raise ValueError('Invalid reference metadata')
    text(data['source'], 200, True)
    if datetime.fromisoformat(data['imported_at']).utcoffset() is None:
        raise ValueError('Missing import timezone')
    for item in data['records']:
        if not isinstance(item, dict) or set(item) != REQUIRED | OPTIONAL:
            raise ValueError('Invalid reference record')
        text(item['callsign'], 32, True)
        for key in ('name', 'tone', 'mode'):
            text(item[key], 120)
        for key, low, high in (('latitude', -85.05112878, 85.05112878), ('longitude', -180, 180),
                               ('output_mhz', 0.001, 300000), ('input_mhz', 0.001, 300000)):
            if key == 'input_mhz' and item[key] is None:
                continue
            if type(item[key]) not in (int, float):
                raise ValueError('Invalid reference coordinate or frequency')
            number(item[key], low, high)
    # Treat the original source date, not import time, as freshness evidence.
    as_of = data['source_date']
    age = (datetime.now(timezone.utc).date() - date.fromisoformat(as_of)).days if as_of else None
    return {**data, 'state': 'cached', 'offline_available': True, 'source_age_days': age,
            'freshness': 'unknown' if age is None or age < 0 else 'stale' if age > 90 else 'dated',
            'verification': 'reported_not_verified', 'live': False}


def replace(folder: Path, body):
    data = parse_import(body)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / 'intelligence-repeaters.json'
    if target.is_symlink():
        raise OSError('Unsafe reference file')
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=folder, prefix='.intelligence-', delete=False) as stream:
            temp = Path(stream.name)
            json.dump(data, stream, ensure_ascii=True, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        if temp.stat().st_size > MAX_SNAPSHOT_BYTES:
            raise RequestValidationError('Normalized directory too large')
        os.replace(temp, target)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return snapshot(folder)
