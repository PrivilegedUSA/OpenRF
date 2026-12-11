"""Experimental RoamRF RRP1/RRF1 manual, pinned-TLS pull adapter.

No discovery, persistent secrets, network listener or background polling.
"""
import hashlib
import hmac
import ipaddress
import re
import secrets
import socket
import ssl
import struct
import threading
import time
import uuid
from datetime import datetime

from ..request_errors import RequestValidationError
from . import positions

SCOPE = 'direct-wifi'
RELAY_SCOPE = 'cellular-relay'
UUID_SCOPES = (SCOPE, RELAY_SCOPE)
VPN_RANGE = ipaddress.IPv4Network('100.64.0.0/10')
EVENT_LIMIT = 1024
POLL_LOCK = threading.Lock()
PRIVATE = tuple(ipaddress.IPv4Network(n) for n in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'))


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS animal_direct_events (
        assignment_id INTEGER NOT NULL REFERENCES animal_collar_assignments(id) ON DELETE CASCADE,
        event_id TEXT NOT NULL, fix_utc_ms INTEGER NOT NULL, digest TEXT NOT NULL,
        PRIMARY KEY(assignment_id,event_id))''')


def fail(message):
    raise RequestValidationError(message)


def _uuid(value):
    try:
        ident = uuid.UUID(value) if isinstance(value, str) else None
    except ValueError:
        ident = None
    if not ident or not ident.int or str(ident) != value:
        fail('Invalid direct collar UUID.')
    return ident


def request_frame(device, server_nonce, client_nonce, key):
    if len(server_nonce) != 16 or len(client_nonce) != 16 or len(key) != 32:
        fail('Invalid direct protocol challenge.')
    raw = b'RRP1' + device.bytes + server_nonce + client_nonce
    return raw + hmac.digest(key, raw, 'sha256')


def verify_frame(raw, device, nonce, key, now):
    if (len(raw) != 103 or raw[:4] != b'RRF1' or raw[4:20] != device.bytes
            or not hmac.compare_digest(raw[20:36], nonce)
            or not hmac.compare_digest(raw[71:], hmac.digest(key, raw[:71], 'sha256'))):
        fail('Direct report authentication or framing failed.')
    event = uuid.UUID(bytes=raw[36:52])
    fix, lat, lon, battery, mv = struct.unpack('>qiiBH', raw[52:71])
    if (not event.int or not 0 < fix <= now or abs(lat) > 900000000 or abs(lon) > 1800000000
            or (lat == 0 and lon == 0) or not (0 <= battery <= 100 or battery == 255)):
        fail('Invalid direct report fields or GPS time.')
    return dict(event_id=str(event), fix_utc_ms=fix, latitude=lat/1e7, longitude=lon/1e7,
                battery_percent=None if battery == 255 else battery, battery_mv=mv or None,
                digest=hashlib.sha256(raw[36:71]).hexdigest())


def _tls_context(pem, fingerprint):
    if (not isinstance(pem, str) or len(pem) > 8192 or not re.fullmatch(
            r'-----BEGIN CERTIFICATE-----\r?\n[A-Za-z0-9+/=\r\n]+-----END CERTIFICATE-----\s*', pem)
            or not isinstance(fingerprint, str) or not re.fullmatch(r'[0-9a-f]{64}', fingerprint)):
        fail('Provision one trusted PEM leaf certificate and its SHA-256 fingerprint.')
    try:
        der = ssl.PEM_cert_to_DER_cert(pem.strip())
        if not hmac.compare_digest(hashlib.sha256(der).hexdigest(), fingerprint):
            fail('Provisioned certificate fingerprint mismatch.')
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False  # Exact provisioned leaf, not DNS identity.
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_verify_locations(cadata=pem)
        if hasattr(ssl, 'VERIFY_X509_PARTIAL_CHAIN'):
            ctx.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
        return ctx, der
    except (ssl.SSLError, ValueError):
        fail('Invalid provisioned TLS certificate.')


def _remaining(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError()
    return min(4, remaining)


def _read(sock, count, deadline):
    data = bytearray()
    while len(data) < count:
        sock.settimeout(_remaining(deadline))
        part = sock.recv(count-len(data))
        if not part:
            fail('Incomplete direct collar response.')
        data.extend(part)
    return bytes(data)


def _poll(address, port, device, key, ctx, der):
    deadline = time.monotonic() + 12
    nonce = secrets.token_bytes(16)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as tcp:
            tcp.settimeout(_remaining(deadline))
            tcp.connect((address, port))
            tcp.settimeout(_remaining(deadline))
            with ctx.wrap_socket(tcp, server_hostname=None) as conn:
                if not hmac.compare_digest(conn.getpeercert(binary_form=True), der):
                    fail('Connected TLS certificate differs from the provisioned leaf.')
                challenge = _read(conn, 16, deadline)
                conn.settimeout(_remaining(deadline))
                conn.sendall(request_frame(device, challenge, nonce, key))
                raw = _read(conn, 103, deadline)
                # One frame per connection; require peer EOF, not trailing bytes.
                conn.settimeout(_remaining(deadline))
                if conn.recv(1):
                    fail('Unexpected trailing direct report data.')
        now = time.time_ns() // 1_000_000
        return verify_frame(raw, device, nonce, key, now), now
    except OSError:
        fail('Direct collar TLS connection or bounded read failed. Check endpoint, certificate and device.')


def _assignment(db, body, scope=SCOPE):
    row = db.execute('''SELECT a.id,a.collar_id,a.assigned_at_utc FROM animal_collar_assignments a
        JOIN animal_profiles p ON p.id=a.animal_id WHERE a.id=? AND p.id=? AND p.revision=?
        AND a.receiver_scope=? AND a.retired_at_utc IS NULL''',
        (body['assignment_id'],body['animal_id'],body['revision'],scope)).fetchone()
    if row is None:
        fail('Direct collar assignment changed or missing; refresh first.')
    return row


def _store(db, row, report, receipt):
    ident, fix = row['id'], report['fix_utc_ms']
    if fix // 1000 <= int(datetime.fromisoformat(row['assigned_at_utc']).timestamp()):
        return 'BEFORE_ASSIGNMENT'
    event = report['event_id']
    old = db.execute('SELECT fix_utc_ms,digest FROM animal_direct_events WHERE assignment_id=? AND event_id=?', (ident,event)).fetchone()
    if old:
        if old['digest'] == report['digest']:
            return 'DUPLICATE'
        db.execute('UPDATE animal_latest_positions SET conflict=1 WHERE assignment_id=? AND fix_utc_ms=?', (ident,old['fix_utc_ms']))
        db.execute('UPDATE animal_history_fixes SET conflict=1 WHERE assignment_id=? AND fix_utc_ms=?', (ident,old['fix_utc_ms']))
        return 'EVENT_CONFLICT'
    status = positions.store_fix(db, ident, fix, receipt, report['latitude'], report['longitude'])
    if status in ('ACCEPTED','CONFLICT','DUPLICATE'):
        db.execute('INSERT INTO animal_direct_events VALUES(?,?,?,?)', (ident,event,fix,report['digest']))
        db.execute('''DELETE FROM animal_direct_events WHERE assignment_id=? AND event_id IN
            (SELECT event_id FROM animal_direct_events WHERE assignment_id=? ORDER BY fix_utc_ms DESC,event_id LIMIT -1 OFFSET ?)''', (ident,ident,EVENT_LIMIT))
    return status


def operate(repo, body, *, scope=SCOPE):
    if scope not in UUID_SCOPES:
        fail('Unsupported collar transport.')
    fields = {'action','confirm','animal_id','assignment_id','revision','address','port','key','certificate','fingerprint'}
    if (not isinstance(body, dict) or set(body) != fields or body['action'] != 'poll' or body['confirm'] is not True
            or any(type(body[k]) is not int or not 1 <= body[k] < 2**53-1 for k in ('animal_id','assignment_id','revision'))
            or type(body['port']) is not int or not 1 <= body['port'] <= 65535
            or not isinstance(body['key'],str) or not re.fullmatch(r'[0-9a-f]{64}',body['key']) or body['key']=='0'*64):
        fail('Confirm a manual poll with the enrolled collar and a dedicated 32-byte key.')
    try:
        addr = ipaddress.IPv4Address(body['address']) if isinstance(body['address'],str) else None
    except ValueError:
        addr = None
    if addr is None or not (any(addr in net for net in PRIVATE) or scope == RELAY_SCOPE and addr in VPN_RANGE):
        fail('Use a manually provisioned private IPv4 endpoint; shared-address VPN range is relay-only; no DNS or public addresses.')
    ctx, der = _tls_context(body['certificate'],body['fingerprint'])
    if not POLL_LOCK.acquire(blocking=False):
        fail('Another direct collar poll is active.')
    try:
        with repo._lock, repo._connect() as db:
            row = _assignment(db,body,scope)
            device = _uuid(row['collar_id'])
        report, receipt = _poll(str(addr),body['port'],device,bytes.fromhex(body['key']),ctx,der)
        with repo._lock, repo._connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row = _assignment(db,body,scope)  # Recheck after network I/O, before storing.
            status = _store(db,row,report,receipt)
        return dict(kind='OPENRF_DIRECT_COLLAR_RESULT' if scope == SCOPE else 'OPENRF_CELLULAR_RELAY_RESULT',
                    transport=scope, direct_contact_verified=False, upload_utc_ms=None,
                    schema_version=1,status=status,
                    animal_id=body['animal_id'],fix_utc_ms=report['fix_utc_ms'],received_utc_ms=receipt,
                    identity_verified=False,battery_percent=report['battery_percent'],battery_mv=report['battery_mv'],
                    battery_time_verified=False)
    finally:
        POLL_LOCK.release()
