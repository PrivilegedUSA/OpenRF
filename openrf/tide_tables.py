"""Explicit NOAA CO-OPS prediction downloads; not observations or navigation aids."""
from __future__ import annotations

import json
import math
import re
import threading
import time
from datetime import date, datetime, timedelta, timezone
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .request_errors import RequestValidationError as Invalid

HOST = 'https://api.tidesandcurrents.noaa.gov'
MAX_PACKS = 100
MAX_BYTES = 2_000_000
_DOWNLOAD = threading.Lock()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(path):
    # Only internal, fixed-host paths constructed below; no user-supplied URLs.
    start = time.monotonic()
    try:
        with build_opener(ProxyHandler({}), NoRedirect()).open(
                Request(HOST + path, headers={'User-Agent': 'OpenRF tide predictions', 'Accept': 'application/json'}), timeout=12) as response:
            raw = bytearray()
            while True:
                chunk = response.read(65536)
                raw.extend(chunk)
                if len(raw) > MAX_BYTES or time.monotonic() - start > 30:
                    raise Invalid('NOAA response exceeds download limits')
                if not chunk:
                    break
        data = json.loads(raw)
        if not isinstance(data, dict) or 'error' in data:
            raise Invalid('NOAA did not provide the requested predictions')
        return data
    except (URLError, OSError, ValueError) as exc:
        raise Invalid('NOAA download failed or returned invalid data; existing packs unchanged') from exc


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS tide_prediction_packs (
        station TEXT NOT NULL, year INTEGER NOT NULL, metadata TEXT NOT NULL,
        hilo TEXT NOT NULL, hourly TEXT NOT NULL, fetched TEXT NOT NULL,
        favorite INTEGER NOT NULL DEFAULT 0 CHECK(favorite IN (0,1)),
        PRIMARY KEY(station,year))''')


def key(station, year):
    if not isinstance(station, str) or not re.fullmatch(r'[0-9]{7}', station):
        raise Invalid('Enter a seven-digit NOAA tide station ID')
    if type(year) is not int or not 1900 <= year <= 2100:
        raise Invalid('Year must be between 1900 and 2100')
    return station, year


def metadata(data, station):
    rows = data.get('stations')
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise Invalid('NOAA station metadata unavailable')
    r = rows[0]
    if r.get('id') != station or not isinstance(r.get('name'), str) or not 1 <= len(r['name']) <= 200:
        raise Invalid('NOAA station metadata mismatch')
    try:
        lat, lon = float(r['lat']), float(r['lng'])
    except (KeyError, TypeError, ValueError) as exc:
        raise Invalid('NOAA station coordinates unavailable') from exc
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise Invalid('Invalid NOAA station coordinates')
    return {'name': r['name'], 'state': str(r.get('state') or '')[:80], 'latitude': lat, 'longitude': lon}


def rows(data, year, hourly=False):
    raw = data.get('predictions')
    if not isinstance(raw, list) or not 1 <= len(raw) <= (8784 if hourly else 3000):
        raise Invalid('Missing or oversized NOAA prediction series')
    result = []
    previous = None
    for r in raw:
        if not isinstance(r, dict) or not isinstance(r.get('t'), str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}', r['t']):
            raise Invalid('Invalid NOAA prediction time')
        try:
            t = datetime.strptime(r['t'], '%Y-%m-%d %H:%M')
            h = float(r['v'])
        except (ValueError, TypeError, KeyError) as exc:
            raise Invalid('Invalid NOAA prediction value') from exc
        if t.year != year or (previous is not None and t <= previous) or not math.isfinite(h) or abs(h) > 100:
            raise Invalid('Out-of-range or unordered NOAA predictions')
        if hourly and (t.minute or (previous is not None and t - previous != timedelta(hours=1))):
            raise Invalid('Hourly predictions contain gaps or invalid timestamps')
        kind = None if hourly else r.get('type')
        if not hourly and kind not in ('H', 'L'):
            raise Invalid('Invalid high/low prediction type')
        result.append([r['t'], h, kind])
        previous = t
    if hourly and (result[0][0] != f'{year}-01-01 00:00' or result[-1][0] != f'{year}-12-31 23:00'):
        raise Invalid('Hourly prediction year is incomplete')
    # High/low series need not have events every UTC day. Report exact extent.
    return result


def _summary(r):
    meta = json.loads(r['metadata'])
    events = json.loads(r['hilo'])
    hourly = json.loads(r['hourly'])
    return {**meta, 'station': r['station'], 'year': r['year'], 'favorite': bool(r['favorite']),
            'fetched_utc': r['fetched'], 'first_event': events[0][0], 'last_event': events[-1][0],
            'event_count': len(events), 'hourly_count': len(hourly), 'datum': 'MLLW', 'units': 'm', 'timezone': 'UTC',
            'expired': datetime.now(timezone.utc).year > r['year'], 'source': 'NOAA CO-OPS PREDICTIONS (not measured water levels)'}


def listing(repo):
    with repo._connect() as db:
        return [_summary(r) for r in db.execute('SELECT * FROM tide_prediction_packs ORDER BY favorite DESC,station,year DESC')]


def day(repo, station, year, selected):
    key(station, year)
    try:
        if not isinstance(selected, str) or date.fromisoformat(selected).isoformat() != selected or date.fromisoformat(selected).year != year:
            raise ValueError()
    except ValueError as exc:
        raise Invalid('Choose a UTC date in the saved year') from exc
    with repo._connect() as db:
        r = db.execute('SELECT * FROM tide_prediction_packs WHERE station=? AND year=?', (station, year)).fetchone()
        if not r:
            raise Invalid('No saved prediction pack for this station and year')
        return {'pack': _summary(r), 'date': selected,
                'events': [v for v in json.loads(r['hilo']) if v[0].startswith(selected + ' ')],
                'hourly': [v for v in json.loads(r['hourly']) if v[0].startswith(selected + ' ')]}


def change(repo, body):
    if not isinstance(body, dict) or body.get('confirmed') is not True:
        raise Invalid('Confirm the requested tide pack operation')
    action = body.get('action')
    station, year = key(body.get('station'), body.get('year'))
    base = {'action','confirmed','station','year'}
    if action == 'download' and set(body) == base | {'hourly'} and type(body['hourly']) is bool:
        if not _DOWNLOAD.acquire(blocking=False):
            raise Invalid('Another tide download is running')
        try:
            with repo._connect() as db:
                if not db.execute('SELECT 1 FROM tide_prediction_packs WHERE station=? AND year=?',(station,year)).fetchone() and db.execute('SELECT COUNT(*) FROM tide_prediction_packs').fetchone()[0] >= MAX_PACKS:
                    raise Invalid('Saved pack limit reached; delete an unused pack first')
            meta = metadata(fetch(f'/mdapi/prod/webapi/stations/{station}.json'), station)
            params = {'product':'predictions','application':'OpenRF','begin_date':f'{year}0101','end_date':f'{year}1231',
                      'datum':'MLLW','station':station,'time_zone':'gmt','units':'metric','format':'json'}
            def download(interval):
                return fetch('/api/prod/datagetter?' + urlencode({**params,'interval':interval}))
            hilo = rows(download('hilo'), year)
            hourly = rows(download('h'), year, True) if body['hourly'] else []
            # Atomic replacement; requesting hourly at a subordinate station may fail.
            with repo._connect() as db:
                db.execute('''INSERT INTO tide_prediction_packs(station,year,metadata,hilo,hourly,fetched) VALUES(?,?,?,?,?,?)
                    ON CONFLICT(station,year) DO UPDATE SET metadata=excluded.metadata,hilo=excluded.hilo,hourly=excluded.hourly,fetched=excluded.fetched''',
                    (station,year,json.dumps(meta),json.dumps(hilo),json.dumps(hourly),datetime.now(timezone.utc).isoformat()))
        finally:
            _DOWNLOAD.release()
    elif action in ('favorite','delete') and set(body) == (base | {'favorite'} if action == 'favorite' else base):
        if not _DOWNLOAD.acquire(blocking=False):
            raise Invalid('Wait for the active tide download')
        try:
            with repo._connect() as db:
                if action == 'favorite' and type(body['favorite']) is bool:
                    db.execute('UPDATE tide_prediction_packs SET favorite=? WHERE station=? AND year=?',(int(body['favorite']),station,year))
                elif action == 'delete':
                    db.execute('DELETE FROM tide_prediction_packs WHERE station=? AND year=?',(station,year))
                else:
                    raise Invalid('Invalid favorite selection')
        finally:
            _DOWNLOAD.release()
    else:
        raise Invalid('Invalid tide pack operation')
    return {'packs': listing(repo)}
