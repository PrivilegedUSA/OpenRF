"""Explicit point-to-point, authenticated manual forwarding of a local collar fix.

No network listener, background transfer, persisted pair keys or transitive forwarding.
"""
import hashlib
import hmac
import json
import re
import time

from ..device_peers import _unique, _uuid
from ..device_messages import _hex
from ..request_errors import RequestValidationError
from . import positions

KIND = 'OPENRF_ANIMAL_GATEWAY_POSITION'
MAX_ENVELOPE = 2048
MAX_AGE_MS = 900_000
FIELDS = {'kind', 'schema_version', 'sender', 'recipient', 'receiver_scope', 'collar_id',
          'fix_utc_ms', 'received_utc_ms', 'latitude', 'longitude', 'prepared_utc_ms'}


def _fail(message):
    raise RequestValidationError(message)


def _tag(key, envelope):
    raw = json.dumps(envelope, sort_keys=True, ensure_ascii=True, separators=(',', ':'), allow_nan=False).encode('ascii')
    return hmac.new(key, b'OpenRF animal gateway position v1\x00' + raw, hashlib.sha256).hexdigest()


def _scope(sender, receiver):
    return 'gateway-' + sender + '-' + receiver.removeprefix('meshtastic-')


def _validate(value, now):
    if not isinstance(value, dict) or set(value) != FIELDS or value['kind'] != KIND or type(value['schema_version']) is not int or value['schema_version'] != 1:
        _fail('Invalid gateway envelope format.')
    _uuid(value['sender']); _uuid(value['recipient'])
    receiver, collar = value['receiver_scope'], value['collar_id']
    if (not isinstance(receiver, str) or not re.fullmatch(r'meshtastic-[0-9a-f]{8}', receiver)
            or not isinstance(collar, str) or not re.fullmatch(r'![0-9a-f]{8}', collar)
            or int(receiver[11:], 16) in (0, 0xffffffff) or int(collar[1:], 16) in (0, 0xffffffff)
            or receiver[11:] == collar[1:]):
        _fail('Invalid original receiver or collar identity.')
    fix, receipt, prepared = (value[k] for k in ('fix_utc_ms', 'received_utc_ms', 'prepared_utc_ms'))
    if (any(type(v) is not int for v in (fix, receipt, prepared)) or not 0 < fix <= receipt <= prepared <= now
            or now - prepared > MAX_AGE_MS or now - fix > MAX_AGE_MS):
        _fail('Gateway report expired, future-dated or has inconsistent timestamps.')
    lat, lon = value['latitude'], value['longitude']
    if (type(lat) not in (int, float) or type(lon) not in (int, float)
            or not -90 <= lat <= 90 or not -180 <= lon <= 180 or (lat == 0 and lon == 0)):
        _fail('Invalid gateway coordinates.')
    return value


def operate(repo, body, *, now_ms=None):
    now = time.time_ns() // 1_000_000 if now_ms is None else now_ms
    if not isinstance(body, dict) or body.get('confirm') is not True:
        _fail('Confirm the authorized private gateway operation.')
    action = body.get('action')
    common = {'action', 'confirm', 'peer_id', 'key'}
    if action == 'prepare':
        fields = common | {'animal_id'}
    elif action in ('preview', 'import'):
        fields = common | {'envelope'}
    else:
        _fail('Unknown gateway operation.')
    if set(body) != fields or not _hex(body['key'], 64) or body['key'] == '0' * 64:
        _fail('Use a dedicated random 32-byte pair key in lowercase hex and valid operation fields.')
    peer = _uuid(body['peer_id'])
    key = bytes.fromhex(body['key'])
    result = dict(kind='OPENRF_ANIMAL_GATEWAY_RESULT', schema_version=1, encrypted=False,
                  transmitted=False, identity_verified=False)
    # Serialize enrollment, source selection and destination ingestion against local profile edits.
    with repo._lock:
        with repo._connect() as db:
            db.execute('BEGIN')
            local = db.execute('SELECT installation_id FROM ecosystem_profile WHERE singleton=1').fetchone()
            if not local or peer == local['installation_id'] or not db.execute('SELECT 1 FROM ecosystem_peers WHERE installation_id=?', (peer,)).fetchone():
                _fail('Create a local device profile and enroll the other device first.')
            local_id = local['installation_id']
            if action == 'prepare':
                ident = body['animal_id']
                if type(ident) is not int or not 1 <= ident < 2**53:
                    _fail('Invalid animal ID.')
                row = db.execute('''SELECT a.receiver_scope,a.collar_id,p.fix_utc_ms,p.received_utc_ms,p.latitude,p.longitude
                    FROM animal_collar_assignments a JOIN animal_latest_positions p ON p.assignment_id=a.id
                    WHERE a.animal_id=? AND a.retired_at_utc IS NULL AND p.conflict=0''', (ident,)).fetchone()
                if not row:
                    _fail('No eligible local position to forward.')
                value = _validate(dict(kind=KIND, schema_version=1, sender=local_id, recipient=peer,
                                       prepared_utc_ms=now, **dict(row)), now)
                value['tag'] = _tag(key, value)
                return dict(result, status='prepared', target_scope=_scope(local_id, value['receiver_scope']),
                            collar_id=value['collar_id'], envelope=json.dumps(value, separators=(',', ':')))
            raw = body['envelope']
            if not isinstance(raw, str) or not 1 <= len(raw) <= MAX_ENVELOPE:
                _fail('Invalid gateway envelope size.')
            try:
                value = json.loads(raw, object_pairs_hook=_unique)
            except (ValueError, RecursionError):
                _fail('Invalid gateway envelope JSON.')
            if not isinstance(value, dict) or not _hex(value.get('tag'), 64):
                _fail('Invalid gateway tag.')
            tag = value.pop('tag')
            _validate(value, now)
            if value['sender'] != peer or value['recipient'] != local_id or not hmac.compare_digest(tag, _tag(key, value)):
                _fail('Gateway authentication or device binding failed.')
            scope = _scope(peer, value['receiver_scope'])
            collar = value['collar_id']
            assignment = db.execute('''SELECT animal_id FROM animal_collar_assignments
                WHERE receiver_scope=? AND collar_id=? AND retired_at_utc IS NULL''', (scope, collar)).fetchone()
            if not assignment:
                _fail('Enroll this collar with the exact gateway scope before importing: ' + scope)
            details = dict(result, target_scope=scope, collar_id=collar, animal_id=assignment['animal_id'],
                           fix_utc_ms=value['fix_utc_ms'], original_received_utc_ms=value['received_utc_ms'],
                           latitude=value['latitude'], longitude=value['longitude'])
            if action == 'preview':
                return dict(details, status='preview')
        # Reuse assignment-time, duplicate, ordering, conflict and retention rules. Keep original receipt.
        fix = value['fix_utc_ms']
        packet = {'from': int(collar[1:], 16), 'fromId': collar, 'decoded': {'portnum': 'POSITION_APP',
                  'position': {'timestamp': fix // 1000, 'timestampMillisAdjust': fix % 1000,
                               'latitude': value['latitude'], 'longitude': value['longitude']}}}
        outcome = positions.ingest(repo, scope, packet, received_ms=value['received_utc_ms'])
        return dict(details, status=outcome)
