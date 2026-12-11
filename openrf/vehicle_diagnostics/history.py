"""Bounded local archive of server-produced completed USB diagnostic results."""
import json
from ..storage import now_iso
from ..request_errors import RequestValidationError

LIMIT = 128
MAX_BYTES = 128 * 1024


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS vehicle_recordings (
        id INTEGER PRIMARY KEY AUTOINCREMENT, saved_at_utc TEXT NOT NULL,
        captured_at_utc TEXT NOT NULL, scan TEXT NOT NULL, payload TEXT NOT NULL)''')


def save(repo, result):
    # Internal only: no API accepts uploaded result data as vehicle observations.
    if (result.get('source') not in ('USB_SENSOR_SERIES', 'USB_DIAGNOSTIC_SNAPSHOT')
            or result.get('vehicle_identity_verified') is not False
            or result.get('ecu_identity_available') is not False
            or result.get('schema_version') != 1):
        raise RequestValidationError('Unsupported recording result.')
    payload = json.dumps(result, ensure_ascii=True, allow_nan=False, separators=(',', ':'))
    if len(payload.encode('utf-8')) > MAX_BYTES:
        raise RequestValidationError('Diagnostic result exceeds recording size limit.')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT count(*) FROM vehicle_recordings').fetchone()[0] >= LIMIT:
            raise RequestValidationError('Recording limit reached; delete a saved record before recording again.')
        cursor = db.execute('INSERT INTO vehicle_recordings(saved_at_utc,captured_at_utc,scan,payload) VALUES(?,?,?,?)',
                            (now_iso(), result['captured_at_utc'], result['scan'], payload))
        return cursor.lastrowid


def listing(repo):
    with repo._connect() as db:
        rows = db.execute('SELECT id,saved_at_utc,captured_at_utc,scan FROM vehicle_recordings ORDER BY id DESC LIMIT ?', (LIMIT,))
        return {'kind': 'OPENRF_VEHICLE_HISTORY', 'schema_version': 1, 'limit': LIMIT,
                'records': [dict(row) for row in rows]}


def operate(repo, body):
    if (not isinstance(body, dict) or set(body) != {'action', 'id', 'confirm'}
            or body['action'] not in ('read', 'delete') or body['confirm'] is not True
            or type(body['id']) is not int or not 1 <= body['id'] < 2**53):
        raise RequestValidationError('Choose a saved record and confirm the local operation.')
    ident = body['id']
    with repo._lock, repo._connect() as db:
        if body['action'] == 'delete':
            if db.execute('DELETE FROM vehicle_recordings WHERE id=?', (ident,)).rowcount != 1:
                raise RequestValidationError('Saved record no longer exists.')
            return {'deleted': ident}
        row = db.execute('SELECT * FROM vehicle_recordings WHERE id=?', (ident,)).fetchone()
        if row is None:
            raise RequestValidationError('Saved record no longer exists.')
        return {'kind': 'OPENRF_VEHICLE_HISTORICAL_REPORT', 'schema_version': 1,
                'historical': True, 'id': ident, 'saved_at_utc': row['saved_at_utc'],
                'vehicle_identity_verified': False, 'result': json.loads(row['payload'])}
