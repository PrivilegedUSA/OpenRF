"""Explicit read-only garage/gate status. No motion, pairing or safety decisions."""
from datetime import datetime, timezone
import json
import os
import re
import secrets

from .drivers.serial_openrf import eligible_port, _configure, _exchange, SerialSensorError
from .request_errors import RequestValidationError
from .subghz_pairing import _identifier

PROTOCOL = 'openrf.garage.status.v1'
POSITIONS = ('open', 'closed', 'opening', 'closing', 'stopped', 'unknown')
FAULTS = ('reported_fault', 'none_reported', 'unknown')


def listing(repo):
    with repo._connect() as db:
        profiles = [dict(r) for r in db.execute("SELECT id,name,revision FROM remote_profiles WHERE driver_key='garage_gate' ORDER BY id DESC")]
    return dict(protocol=PROTOCOL, profiles=profiles, control_authorized=False,
                hardware_verified=False, safety_verified=False)


def exchange(port, ports):
    path = eligible_port(port, ports)
    try:
        fd = os.open(str(path), os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | getattr(os, 'O_NOFOLLOW', 0))
    except OSError as exc:
        raise SerialSensorError('Cannot open selected status controller.', 'open_failed') from exc
    try:
        _configure(fd)
        hello = _exchange(fd, b'OPENRF GARAGE STATUS HELLO 1\n')
        if (set(hello) != {'protocol','type','hardware_id','capabilities'} or hello['protocol'] != PROTOCOL
                or hello['type'] != 'hello' or hello['capabilities'] != ['read_status']):
            raise SerialSensorError('Compatible read-only garage status controller required.', 'protocol_mismatch')
        ident = _identifier(hello['hardware_id'])
        nonce = secrets.token_hex(16)
        packet = dict(protocol=PROTOCOL, type='read_status', nonce=nonce)
        result = _exchange(fd, (json.dumps(packet, separators=(',', ':'))+'\n').encode('ascii'))
        if (set(result) != {'protocol','type','nonce','hardware_id','position','fault','captured_at_utc'}
                or result['protocol'] != PROTOCOL or result['type'] != 'status' or result['nonce'] != nonce
                or result['hardware_id'] != ident or result['position'] not in POSITIONS or result['fault'] not in FAULTS):
            raise SerialSensorError('Invalid controller status response.', 'invalid_frame')
        stamp = result['captured_at_utc']
        now = datetime.now(timezone.utc)
        age = None
        if stamp is not None:
            try:
                if not isinstance(stamp, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z', stamp):
                    raise ValueError('Invalid UTC format')
                age = (now - datetime.fromisoformat(stamp.replace('Z', '+00:00'))).total_seconds()
            except ValueError as exc:
                raise SerialSensorError('Invalid controller capture time.', 'invalid_frame') from exc
        freshness = ('TIME_UNKNOWN' if age is None else 'CLOCK_SKEW' if age < -5 else 'STALE' if age > 30 else 'DEVICE_TIME_UNVERIFIED')
        return dict(hardware_id=ident, position=result['position'], fault=result['fault'], captured_at_utc=stamp,
                    received_at_utc=now.isoformat(timespec='seconds'), freshness=freshness)
    finally:
        os.close(fd)


def read(repo, server, body):
    from .serial_access import safe_serial_query
    if (not isinstance(body, dict) or set(body) != {'confirm','id','revision','port'} or body['confirm'] is not True
            or any(type(body[k]) is not int or not 1 <= body[k] <= 2**53-1 for k in ('id','revision'))
            or not isinstance(body['port'], str) or not re.fullmatch(r'tty(?:ACM|USB)\d{1,3}',body['port'])):
        raise RequestValidationError('Select an authorized garage/gate profile and inventoried USB port; confirm one status read.')
    def check():
        with repo._connect() as db:
            if not db.execute("SELECT 1 FROM remote_profiles WHERE id=? AND revision=? AND driver_key='garage_gate'", (body['id'],body['revision'])).fetchone():
                raise RequestValidationError('Garage/gate profile changed or missing; refresh first.')
    check()
    port = body['port']
    result = safe_serial_query(server, port, lambda ports: exchange(port, ports))
    check()
    return dict(protocol=PROTOCOL, profile_id=body['id'], revision=body['revision'], snapshot=result,
                control_authorized=False, hardware_verified=False, safety_verified=False)
