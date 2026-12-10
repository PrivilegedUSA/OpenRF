"""Explicit single-frame consumer NEC infrared control through an opt-in USB bridge."""
from contextlib import nullcontext
import json
import os
import re
import secrets

from .drivers.serial_openrf import eligible_port, _configure, _exchange, _safe_text, SerialSensorError
from .remote_profiles import TEMPLATES
from .request_errors import RequestValidationError
from .storage import now_iso

PROTOCOL = 'openrf.ir.serial.v1'
ACTIONS = TEMPLATES['ir_remote']


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS ir_bindings (
        profile_id INTEGER NOT NULL REFERENCES remote_profiles(id) ON DELETE CASCADE,
        action TEXT NOT NULL, revision INTEGER NOT NULL, token TEXT NOT NULL,
        hardware_id TEXT NOT NULL, address INTEGER NOT NULL, command INTEGER NOT NULL,
        learned_at_utc TEXT NOT NULL, PRIMARY KEY(profile_id,action))''')


def _listing(db):
    profiles = [dict(r) for r in db.execute("SELECT id,name,revision FROM remote_profiles WHERE driver_key='ir_remote' ORDER BY id DESC")]
    bindings = [dict(r) for r in db.execute('''SELECT b.profile_id,b.action,b.token,b.hardware_id,b.learned_at_utc
        FROM ir_bindings b JOIN remote_profiles p ON p.id=b.profile_id AND p.revision=b.revision
        WHERE p.driver_key='ir_remote' ORDER BY b.profile_id,b.action''')]
    return dict(protocol=PROTOCOL, profiles=profiles, bindings=bindings, actions=list(ACTIONS),
                hardware_verified=False, automatic_transmission=False)


def listing(repo):
    with repo._connect() as db:
        return _listing(db)


def _byte(v):
    return type(v) is int and 0 <= v <= 255


def exchange(port, ports, operation, binding=None):
    path = eligible_port(port, ports)
    try:
        fd = os.open(str(path), os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | getattr(os, 'O_NOFOLLOW', 0))
    except OSError as exc:
        raise SerialSensorError('Cannot open selected IR bridge.', 'open_failed') from exc
    try:
        _configure(fd)
        hello = _exchange(fd, b'OPENRF IR HELLO 1\n')
        if (set(hello) != {'protocol','type','hardware_id','capabilities'} or hello['protocol'] != PROTOCOL
                or hello['type'] != 'hello' or hello['capabilities'] != ['nec_learn','nec_send']):
            raise SerialSensorError('Compatible consumer IR bridge required.', 'protocol_mismatch')
        ident = _safe_text(hello['hardware_id'], 'hardware ID', 64)
        if binding is not None and ident != binding['hardware_id']:
            raise SerialSensorError('Bridge identity differs from learned binding.', 'identity_mismatch')
        nonce = secrets.token_hex(16)
        packet = dict(protocol=PROTOCOL, type=operation, nonce=nonce)
        if operation == 'send':
            packet.update(address=binding['address'], command=binding['command'])
        result = _exchange(fd, (json.dumps(packet, separators=(',',':'))+'\n').encode('ascii'), 8 if operation == 'learn' else 3)
        base = {'protocol','type','nonce','hardware_id'}
        if (result.get('protocol') != PROTOCOL or result.get('nonce') != nonce or result.get('hardware_id') != ident):
            raise SerialSensorError('IR reply does not match this transaction.', 'invalid_frame')
        if operation == 'learn':
            if (set(result) != base | {'address','command'} or result['type'] != 'learned'
                    or not _byte(result['address']) or not _byte(result['command'])):
                raise SerialSensorError('Expected one standard NEC consumer IR frame.', 'invalid_frame')
            return result
        if set(result) != base or result['type'] != 'sent':
            raise SerialSensorError('No valid bridge send acknowledgment; outcome unknown.', 'invalid_frame')
        return result
    finally:
        os.close(fd)


def change(repo, server, body):
    from .serial_access import safe_serial_query
    if not isinstance(body, dict) or body.get('confirm') is not True:
        raise RequestValidationError('Confirm each operation on owned or authorized consumer IR equipment.')
    op = body.get('operation')
    fields = {'confirm','operation','id','revision','action'}
    if op == 'learn':
        fields |= {'port'}
    elif op == 'send':
        fields |= {'port','token'}
    elif op == 'forget':
        fields |= {'token'}
    else:
        raise RequestValidationError('Unsupported IR operation.')
    if (set(body) != fields or body['action'] not in ACTIONS or
            any(type(body[k]) is not int or not 1 <= body[k] <= 2**53-1 for k in ('id','revision'))):
        raise RequestValidationError('Invalid IR operation fields.')
    if 'port' in fields and (not isinstance(body['port'],str) or not re.fullmatch(r'tty(?:ACM|USB)\d{1,3}',body['port'])):
        raise RequestValidationError('Select one inventoried USB serial port.')
    if 'token' in fields and (not isinstance(body['token'],str) or not re.fullmatch(r'[0-9a-f]{32}',body['token'])):
        raise RequestValidationError('Refresh the learned binding.')
    ident, rev, action = body['id'], body['revision'], body['action']
    # Keep profile revision and binding stable throughout the bounded operation.
    with (nullcontext() if op == 'forget' else server.messaging_port_lock), repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if not db.execute("SELECT 1 FROM remote_profiles WHERE id=? AND revision=? AND driver_key='ir_remote'", (ident,rev)).fetchone():
            raise RequestValidationError('IR profile changed or missing; refresh first.')
        binding = db.execute('SELECT * FROM ir_bindings WHERE profile_id=? AND action=? AND revision=?', (ident,action,rev)).fetchone()
        if op != 'learn' and (binding is None or binding['token'] != body['token']):
            raise RequestValidationError('Binding changed or missing; refresh first.')
        if op == 'forget':
            db.execute('DELETE FROM ir_bindings WHERE profile_id=? AND action=?',(ident,action))
            outcome = 'forgotten'
        else:
            if op == 'learn' and binding is not None:
                raise RequestValidationError('Forget the existing binding before learning another.')
            port = body['port']
            result = safe_serial_query(server,port,lambda ports: exchange(port,ports,op,binding))
            if op == 'learn':
                db.execute('INSERT INTO ir_bindings VALUES(?,?,?,?,?,?,?,?)',
                           (ident,action,rev,secrets.token_hex(16),result['hardware_id'],result['address'],result['command'],now_iso()))
                outcome = 'learned_unverified'
            else:
                outcome = 'bridge_reported_sent'
        return {**_listing(db),'outcome':outcome,'appliance_state_verified':False}
