"""Manual exchange of saved receiver-reported weather readings, never live ingestion."""
import hashlib
import hmac
import json

from .device_messages import _hex
from .device_peers import _unique, _uuid
from .field_journal import positive
from .request_errors import RequestValidationError
from .storage import now_iso
from .weather import AIR_QUALITY_FIELDS, LEGACY_WEATHER_FIELDS, WeatherError, normalize_measurements, normalize_time

KIND = 'OPENRF_PEER_SENSOR'
SOURCES = ('ECOWITT_GATEWAY_REPORTED', 'RTL433_RECEIVER_REPORTED', 'OPENRF_SERIAL_WEATHER_REPORTED')
MAX_REPORTS = 128
MAX_ENVELOPE = 4096


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS ecosystem_sensor_reports (
        sender TEXT NOT NULL, source_id INTEGER NOT NULL, report TEXT NOT NULL,
        imported_utc TEXT NOT NULL, PRIMARY KEY(sender,source_id))''')


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def _record(value):
    if (not isinstance(value, dict) or set(value) != {'source_kind', 'observed_at_utc', 'measurements'}
            or value['source_kind'] not in SOURCES or not isinstance(value['measurements'], dict)
            or set(value['measurements']) != set(LEGACY_WEATHER_FIELDS)
            or any(v is not None and type(v) not in (int, float) for v in value['measurements'].values())):
        raise RequestValidationError('Expected a supported receiver-reported weather record')
    try:
        timestamp = normalize_time(value['observed_at_utc'])
        normalized = normalize_measurements(value['measurements'])
        measurements = {k: normalized[k] for k in LEGACY_WEATHER_FIELDS}
    except (WeatherError, OverflowError, TypeError) as exc:
        raise RequestValidationError('Invalid weather report time or measurements') from exc
    if timestamp != value['observed_at_utc'] or measurements != value['measurements']:
        raise RequestValidationError('Noncanonical weather report')
    return dict(source_kind=value['source_kind'], observed_at_utc=timestamp, measurements=measurements)


def _from_row(row):
    if any(row[k] is not None for k in AIR_QUALITY_FIELDS):
        raise RequestValidationError('Air-quality readings are not supported by peer sensor v1; use local CSV export')
    return _record(dict(source_kind=row['source_kind'], observed_at_utc=row['observed_at_utc'],
                        measurements={k: row[k] for k in LEGACY_WEATHER_FIELDS}))


def _digest(record):
    return hashlib.sha256(_canonical(record)).hexdigest()


def _tag(key, envelope):
    return hmac.new(key, b'OpenRF peer sensor v1\x00' + _canonical(envelope), hashlib.sha256).hexdigest()


def _parse(raw):
    if not isinstance(raw, str) or not 1 <= len(raw) <= MAX_ENVELOPE:
        raise RequestValidationError('Invalid sensor envelope size')
    try:
        value = json.loads(raw, object_pairs_hook=_unique)
    except (ValueError, RecursionError) as exc:
        raise RequestValidationError('Invalid sensor envelope JSON') from exc
    if (not isinstance(value, dict) or set(value) != {'kind', 'schema_version', 'sender', 'recipient', 'source_id', 'record', 'tag'}
            or value['kind'] != KIND or type(value['schema_version']) is not int or value['schema_version'] != 1
            or not _hex(value['tag'], 64)):
        raise RequestValidationError('Invalid sensor envelope format')
    _uuid(value['sender'])
    _uuid(value['recipient'])
    positive(value['source_id'], 'source ID')
    _record(value['record'])
    return value


def operate(repo, body):
    if not isinstance(body, dict) or body.get('confirmed') is not True:
        raise RequestValidationError('Confirm the local sensor exchange operation')
    action = body.get('action')
    result = dict(kind='OPENRF_MANUAL_SENSOR_RESULT', schema_version=1, local_only=True,
                  historical=True, hardware_verified=False, trust_granted=False,
                  encrypted=False, transmitted=False, live=False)
    if action in ('list', 'archive') and set(body) == {'action', 'confirmed'}:
        with repo._connect() as db:
            if action == 'archive':
                rows = db.execute('SELECT * FROM ecosystem_sensor_reports ORDER BY imported_utc DESC,sender,source_id').fetchall()
                return dict(result, status='archive', capacity=MAX_REPORTS, reports=[dict(sender=r['sender'], source_id=r['source_id'], imported_utc=r['imported_utc'], record=json.loads(r['report'])) for r in rows])
            rows = db.execute('''SELECT * FROM weather_readings WHERE source_kind IN (?,?,?)
                AND pm25_ug_m3 IS NULL AND pm10_ug_m3 IS NULL AND co2_ppm IS NULL
                ORDER BY observed_at_utc DESC,id DESC LIMIT 20''', SOURCES).fetchall()
            readings = []
            for row in rows:
                record = _from_row(row)
                readings.append(dict(source_id=row['id'], digest=_digest(record), record=record))
            return dict(result, status='listed', readings=readings)
    fields = {'action', 'confirmed', 'peer_id', 'key'}
    if action == 'prepare':
        fields |= {'source_id', 'digest'}
    elif action in ('preview', 'import'):
        fields |= {'envelope'}
    else:
        raise RequestValidationError('Invalid sensor exchange operation')
    if set(body) != fields:
        raise RequestValidationError('Invalid sensor exchange fields')
    peer_id = _uuid(body['peer_id'])
    if not _hex(body['key'], 64) or body['key'] == '0' * 64:
        raise RequestValidationError('Use a random 32-byte pair key in lowercase hex')
    key = bytes.fromhex(body['key'])
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE' if action == 'import' else 'BEGIN')
        local = db.execute('SELECT installation_id FROM ecosystem_profile WHERE singleton=1').fetchone()
        peer = db.execute('SELECT 1 FROM ecosystem_peers WHERE installation_id=?', (peer_id,)).fetchone()
        if not local or not peer or local['installation_id'] == peer_id:
            raise RequestValidationError('Create local profile and enroll the other device first')
        if action == 'prepare':
            ident = positive(body['source_id'], 'source ID')
            row = db.execute('SELECT * FROM weather_readings WHERE id=? AND source_kind IN (?,?,?)', (ident, *SOURCES)).fetchone()
            if row is None:
                raise RequestValidationError('Saved receiver reading unavailable')
            record = _from_row(row)
            if not _hex(body['digest'], 64) or not hmac.compare_digest(body['digest'], _digest(record)):
                raise RequestValidationError('Reading changed; reload selection')
            envelope = dict(kind=KIND, schema_version=1, sender=local['installation_id'], recipient=peer_id,
                            source_id=ident, record=record)
            envelope['tag'] = _tag(key, envelope)
            return dict(result, status='prepared', envelope=_canonical(envelope).decode('ascii'))
        envelope = _parse(body['envelope'])
        tag = envelope.pop('tag')
        if (envelope['sender'] != peer_id or envelope['recipient'] != local['installation_id']
                or not hmac.compare_digest(tag, _tag(key, envelope))):
            raise RequestValidationError('Sensor envelope authentication or device binding failed')
        ident, record = envelope['source_id'], _record(envelope['record'])
        duplicate = db.execute('SELECT 1 FROM ecosystem_sensor_reports WHERE sender=? AND source_id=?', (peer_id, ident)).fetchone() is not None
        if action == 'preview':
            return dict(result, status='preview', sender=peer_id, source_id=ident, record=record, already_imported=duplicate)
        if duplicate:
            raise RequestValidationError('Source reading already archived; no overwrite')
        if db.execute('SELECT COUNT(*) FROM ecosystem_sensor_reports').fetchone()[0] >= MAX_REPORTS:
            raise RequestValidationError('Sensor archive full; no reports changed')
        db.execute('INSERT INTO ecosystem_sensor_reports VALUES(?,?,?,?)', (peer_id, ident, _canonical(record).decode('ascii'), now_iso()))
        return dict(result, status='imported', source_id=ident)
