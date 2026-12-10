"""Read-only enrollment receipts from an explicitly selected authorized controller.

No RF transmission, capture, enrollment command, credential import or replay.
The controller's assertion is not independent proof of pairing or identity.
"""
import json
import os
import re
import secrets

from .drivers.serial_openrf import eligible_port, _configure, _exchange, SerialSensorError
from .request_errors import RequestValidationError
from .storage import now_iso

PROTOCOL = 'openrf.subghz.enrollment.v1'
IDENTIFIER = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\Z')


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS subghz_enrollments (
        profile_id INTEGER PRIMARY KEY REFERENCES remote_profiles(id) ON DELETE CASCADE,
        revision INTEGER NOT NULL, token TEXT NOT NULL,
        hardware_id TEXT NOT NULL, enrollment_id TEXT NOT NULL,
        recorded_at_utc TEXT NOT NULL,
        UNIQUE(hardware_id,enrollment_id))''')


def _listing(db):
    profiles = [dict(r) for r in db.execute("SELECT id,name,revision FROM remote_profiles WHERE driver_key='subghz_remote' ORDER BY id DESC")]
    receipts = [dict(r) for r in db.execute('''SELECT e.profile_id,e.token,e.hardware_id,e.enrollment_id,e.recorded_at_utc
        FROM subghz_enrollments e JOIN remote_profiles p ON p.id=e.profile_id AND p.revision=e.revision
        WHERE p.driver_key='subghz_remote' ORDER BY e.profile_id''')]
    return dict(protocol=PROTOCOL, profiles=profiles, receipts=receipts,
                hardware_verified=False, performs_transmission=False, control_authorized=False)


def listing(repo):
    with repo._connect() as db:
        return _listing(db)


def _identifier(value):
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise SerialSensorError('Invalid non-secret controller or enrollment identifier.', 'invalid_frame')
    return value


def exchange(port, ports):
    path = eligible_port(port, ports)
    try:
        fd = os.open(str(path), os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | getattr(os, 'O_NOFOLLOW', 0))
    except OSError as exc:
        raise SerialSensorError('Cannot open selected enrollment controller.', 'open_failed') from exc
    try:
        _configure(fd)
        hello = _exchange(fd, b'OPENRF SUBGHZ ENROLLMENT HELLO 1\n')
        if (set(hello) != {'protocol','type','hardware_id','capabilities'} or hello['protocol'] != PROTOCOL
                or hello['type'] != 'hello' or hello['capabilities'] != ['read_enrollment']):
            raise SerialSensorError('Compatible read-only enrollment controller required.', 'protocol_mismatch')
        hardware_id = _identifier(hello['hardware_id'])
        nonce = secrets.token_hex(16)
        packet = dict(protocol=PROTOCOL, type='read_enrollment', nonce=nonce)
        result = _exchange(fd, (json.dumps(packet, separators=(',', ':'))+'\n').encode('ascii'))
        if (set(result) != {'protocol','type','nonce','hardware_id','state','enrollment_id','device_class'}
                or result['protocol'] != PROTOCOL or result['type'] != 'enrollment'
                or result['nonce'] != nonce or result['hardware_id'] != hardware_id
                or result['device_class'] != 'consumer_non_access' or result['state'] != 'paired'):
            raise SerialSensorError('No matching manufacturer-enrolled consumer device reported; no receipt saved.', 'invalid_frame')
        return dict(hardware_id=hardware_id, enrollment_id=_identifier(result['enrollment_id']))
    finally:
        os.close(fd)


def change(repo, server, body):
    from .serial_access import safe_serial_query
    if not isinstance(body, dict) or body.get('confirm') is not True:
        raise RequestValidationError('Confirm this owned or authorized non-access consumer device.')
    op = body.get('operation')
    fields = {'confirm','operation','id','revision'}
    if op == 'record':
        fields.add('port')
    elif op == 'forget':
        fields.add('token')
    else:
        raise RequestValidationError('Only enrollment record and local forget are supported.')
    if set(body) != fields or any(type(body[k]) is not int or not 1 <= body[k] <= 2**53-1 for k in ('id','revision')):
        raise RequestValidationError('Invalid enrollment operation fields.')
    if op == 'record' and (not isinstance(body['port'],str) or not re.fullmatch(r'tty(?:ACM|USB)\d{1,3}',body['port'])):
        raise RequestValidationError('Select one inventoried USB serial controller.')
    if op == 'forget' and (not isinstance(body['token'],str) or not re.fullmatch(r'[0-9a-f]{32}',body['token'])):
        raise RequestValidationError('Refresh enrollment receipt.')
    ident, rev = body['id'], body['revision']
    # Read outside the write transaction; recheck revision and receipt under lock.
    def check(db):
        if not db.execute("SELECT 1 FROM remote_profiles WHERE id=? AND revision=? AND driver_key='subghz_remote'", (ident,rev)).fetchone():
            raise RequestValidationError('Sub-GHz profile changed or missing; refresh first.')
        return db.execute('SELECT * FROM subghz_enrollments WHERE profile_id=?', (ident,)).fetchone()
    if op == 'record':
        with repo._connect() as db:
            if check(db) is not None:
                raise RequestValidationError('Forget the existing local receipt first.')
        port = body['port']
        result = safe_serial_query(server,port,lambda ports: exchange(port,ports))
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        current = check(db)
        if op == 'forget':
            if current is None or current['token'] != body['token']:
                raise RequestValidationError('Enrollment changed or missing; refresh first.')
            db.execute('DELETE FROM subghz_enrollments WHERE profile_id=?',(ident,))
            outcome = 'forgotten_local_only'
        else:
            if current is not None or db.execute('SELECT 1 FROM subghz_enrollments WHERE hardware_id=? AND enrollment_id=?',(result['hardware_id'],result['enrollment_id'])).fetchone():
                raise RequestValidationError('Enrollment already recorded; review existing receipts.')
            db.execute('INSERT INTO subghz_enrollments VALUES(?,?,?,?,?,?)',
                       (ident,rev,secrets.token_hex(16),result['hardware_id'],result['enrollment_id'],now_iso()))
            outcome = 'recorded_unverified'
        return {**_listing(db), 'outcome':outcome}
