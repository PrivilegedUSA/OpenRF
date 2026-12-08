"""Explicit, bounded historical references to existing private local records."""
import hashlib
import json
import math
from . import field_journal as journal
from .request_errors import RequestValidationError
from .storage import now_iso

# Fixed SQL projections: never accept a table, column, path or snapshot from a client.
SOURCES = {
    'weather': '''SELECT r.id,s.name AS label,r.station_id,r.observed_at_utc,r.recorded_at_utc,
        r.source_kind,r.source_device,r.timestamp_basis,r.sensor_reported_at_utc,r.measurement_age_seconds,r.freshness,
        r.temperature_c,r.humidity_pct,r.pressure_hpa,r.wind_speed_mps,r.wind_gust_mps,r.wind_direction_deg,
        r.rain_interval_mm,r.rain_rate_mm_h,r.uv_index,r.solar_wm2
        FROM weather_readings r JOIN weather_stations s ON r.station_id=s.id''',
    'observation': '''SELECT id,label,kind,source,source_device,frequency_mhz,rssi_dbm,
        signal_quality_percent,latitude,longitude,accuracy_m,location_source,fix_age_seconds,observed_at,session_id,
        survey_capture_id,timestamp_basis,device_reported_at_utc,hardware_id FROM observations''',
    'investigation': '''SELECT id,name AS label,started_at,ended_at,status FROM sessions''',
    'survey': '''SELECT id,sensor_id AS label,interface,retrieved_at_utc,saved_at_utc,freshness,
        result_count,saved_count,session_id,location_source,latitude,longitude,accuracy_m,fix_age_seconds,
        timestamp_basis,device_reported_at_utc,hardware_id FROM survey_captures''',
    'trip': '''SELECT s.id,s.label,s.state,s.started_utc,s.stopped_utc,s.source_device,s.travel_mode,
        (SELECT COUNT(*) FROM breadcrumb_points p WHERE p.session_id=s.id) AS point_count FROM breadcrumb_sessions s''',
}
PAGE_SIZE = 30
MAX_PER_ENTRY = 12
MAX_TOTAL = 5000


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS field_journal_links (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        entry_id INTEGER NOT NULL REFERENCES field_journal(id) ON DELETE CASCADE,
        kind TEXT NOT NULL, source_id INTEGER NOT NULL,
        snapshot TEXT NOT NULL, fingerprint TEXT NOT NULL, attached_at_utc TEXT NOT NULL,
        UNIQUE(entry_id,kind,source_id,fingerprint))''')


def _kind(value):
    if not isinstance(value, str) or value not in SOURCES:
        raise RequestValidationError('Unknown journal record type')
    return value


def _snapshot(row):
    # Keep a bounded summary, not raw RF frames, note bodies or trip geometry.
    result = {}
    for name, value in dict(row).items():
        if isinstance(value, str):
            result[name] = value[:512]
        elif isinstance(value, float) and not math.isfinite(value):
            result[name] = None
        else:
            result[name] = value
    return result


def _encode(snapshot):
    return json.dumps(snapshot, ensure_ascii=True, sort_keys=True, allow_nan=False, separators=(',', ':'))


def _fingerprint(snapshot):
    return hashlib.sha256(_encode(snapshot).encode('ascii')).hexdigest()


def _rows(db, kind, where='', args=(), limit=PAGE_SIZE+1):
    # Source tables are initialized by the relevant services at application startup.
    # A reduced repository/test fixture can have no such tables.
    tables = {'weather': ('weather_readings','weather_stations'), 'observation': ('observations',),
              'investigation': ('sessions',), 'survey': ('survey_captures',), 'trip': ('breadcrumb_sessions','breadcrumb_points')}
    if any(not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone() for t in tables[kind]):
        return []
    return db.execute('SELECT * FROM (' + SOURCES[kind] + ') AS source ' + where + ' ORDER BY id DESC LIMIT ?', (*args, limit)).fetchall()


def _current(db, kind, ident):
    rows = _rows(db, kind, 'WHERE id=?', (ident,), 1)
    return _snapshot(rows[0]) if rows else None


def candidates(repo, kind, before=None):
    kind = _kind(kind)
    if before is not None:
        before = journal.positive(before, 'record cursor')
    with repo._lock, repo._connect() as db:
        rows = _rows(db, kind, 'WHERE id<?' if before is not None else '', (before,) if before is not None else ())
    records = [_snapshot(row) for row in rows[:PAGE_SIZE]]
    return {'records': [{'snapshot': r, 'fingerprint': _fingerprint(r)} for r in records],
            'next_before': records[-1]['id'] if len(rows) > PAGE_SIZE else None}


def list_links(repo, ident):
    ident = journal.positive(ident, 'entry ID')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN')
        failure = journal._media_current(db, ident)
        if failure:
            return failure
        revision = db.execute('SELECT revision FROM field_journal WHERE id=?', (ident,)).fetchone()[0]
        links = []
        for row in db.execute('SELECT * FROM field_journal_links WHERE entry_id=? ORDER BY id DESC', (ident,)):
            link = dict(row)
            link['snapshot'] = json.loads(link['snapshot'])
            current = _current(db, link['kind'], link['source_id'])
            link['source_state'] = ('missing' if current is None else
                'matches' if _fingerprint(current) == link['fingerprint'] else 'changed')
            links.append(link)
    return 200, {'links': links, 'revision': revision, 'limit': MAX_PER_ENTRY}


def add(repo, body):
    if set(body) != {'id','revision','kind','source_id','fingerprint'}:
        raise RequestValidationError('Invalid journal reference fields')
    ident, rev, source_id = (journal.positive(body[k], k) for k in ('id','revision','source_id'))
    kind = _kind(body['kind'])
    proof = body['fingerprint']
    if not isinstance(proof, str) or len(proof) != 64 or any(c not in '0123456789abcdef' for c in proof):
        raise RequestValidationError('Invalid record fingerprint')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        failure = journal._media_current(db, ident, rev)
        if failure:
            return failure
        snapshot = _current(db, kind, source_id)
        if snapshot is None:
            return 404, {'error': 'Source record no longer available'}
        if _fingerprint(snapshot) != proof:
            return 409, {'error': 'Source record changed. Refresh the record list before attaching.'}
        if db.execute('SELECT 1 FROM field_journal_links WHERE entry_id=? AND kind=? AND source_id=? AND fingerprint=?', (ident,kind,source_id,proof)).fetchone():
            return 409, {'error': 'This snapshot is already attached'}
        if (db.execute('SELECT COUNT(*) FROM field_journal_links WHERE entry_id=?', (ident,)).fetchone()[0] >= MAX_PER_ENTRY or
                db.execute('SELECT COUNT(*) FROM field_journal_links').fetchone()[0] >= MAX_TOTAL):
            raise RequestValidationError('Journal reference limit reached')
        stamp = now_iso()
        link_id = db.execute('INSERT INTO field_journal_links(entry_id,kind,source_id,snapshot,fingerprint,attached_at_utc) VALUES(?,?,?,?,?,?)',
                             (ident,kind,source_id,_encode(snapshot),proof,stamp)).lastrowid
        db.execute('UPDATE field_journal SET revision=revision+1,updated_at_utc=? WHERE id=?', (stamp,ident))
    return 201, {'link_id': link_id, 'revision': rev+1}


def remove(repo, body):
    if set(body) != {'id','revision','link_id'}:
        raise RequestValidationError('Invalid journal reference removal fields')
    ident, rev, link_id = (journal.positive(body[k], k) for k in ('id','revision','link_id'))
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        failure = journal._media_current(db, ident, rev)
        if failure:
            return failure
        if not db.execute('DELETE FROM field_journal_links WHERE entry_id=? AND id=?', (ident,link_id)).rowcount:
            return 404, {'error': 'Journal reference not found'}
        db.execute('UPDATE field_journal SET revision=revision+1,updated_at_utc=? WHERE id=?', (now_iso(),ident))
    return 200, {'deleted': True, 'revision': rev+1}
