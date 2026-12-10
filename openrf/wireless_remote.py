"""Explicit one-shot control of a locally configured, authorized consumer lamp.
No discovery, network addresses, arbitrary payloads, access controls or retry.
The USB bridge must implement its own authenticated Wi-Fi/BLE device adapter.
"""
from datetime import datetime, timezone
import json
import os
import re
import secrets

from .drivers.serial_openrf import eligible_port, _configure, _exchange, SerialSensorError
from .request_errors import RequestValidationError

PROTOCOL = 'openrf.wireless.lamp.v1'
OPERATIONS = ('status', 'on', 'off')
TRANSPORTS = ('wifi', 'ble')
IDENTIFIER = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}')


def listing(repo, *, profile_key="local_wireless_control", protocol=PROTOCOL):
    with repo._connect() as db:
        profiles = [dict(r) for r in db.execute("SELECT id,name,revision FROM remote_profiles WHERE driver_key=? ORDER BY id DESC", (profile_key,))]
    return dict(protocol=protocol, profiles=profiles, operations=list(OPERATIONS),
                hardware_verified=False, automatic_transmission=False)


def exchange(port, ports, operation, hardware_id, device_id, transport, *,
             protocol=PROTOCOL, hello_command=b"OPENRF WIRELESS LAMP HELLO 1\n"):
    path = eligible_port(port, ports)
    try:
        fd = os.open(str(path), os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | getattr(os, 'O_NOFOLLOW', 0))
    except OSError as exc:
        raise SerialSensorError('Cannot open selected lamp controller.', 'open_failed') from exc
    try:
        _configure(fd)
        hello = _exchange(fd, hello_command)
        target = dict(hardware_id=hardware_id, device_id=device_id, transport=transport, device_class='consumer_lamp')
        expected = dict(protocol=protocol, type='hello', capabilities=list(OPERATIONS), **target)
        if hello != expected:
            raise SerialSensorError('Controller, configured lamp or transport does not match; no operation sent.', 'protocol_mismatch')
        nonce = secrets.token_hex(16)
        packet = dict(protocol=protocol, type='request', nonce=nonce, operation=operation, **target)
        response = _exchange(fd, (json.dumps(packet, separators=(',', ':'))+'\n').encode('ascii'))
        expected = dict(protocol=protocol, type='result', nonce=nonce, operation=operation, **target)
        if (set(response) != set(expected) | {'outcome', 'state'}
                or any(response[k] != v for k, v in expected.items())
                or response['outcome'] not in ('reported_ok', 'reported_failed', 'unknown')
                or response['state'] not in ('on', 'off', 'unknown')):
            raise SerialSensorError('Invalid controller response; physical outcome unknown.', 'invalid_frame')
        return dict(**target, operation=operation, outcome=response['outcome'], state=response['state'],
                    received_at_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))
    finally:
        os.close(fd)


def operate(repo, server, body, *, profile_key="local_wireless_control",
            protocol=PROTOCOL, transports=TRANSPORTS, adapter=None, device_label="lamp"):
    from .serial_access import safe_serial_query
    adapter = exchange if adapter is None else adapter
    if (not isinstance(body, dict) or set(body) != {'confirm','id','revision','port','operation','hardware_id','device_id','transport'}
            or body['confirm'] is not True
            or any(type(body[k]) is not int or not 1 <= body[k] <= 2**53-1 for k in ('id','revision'))
            or not isinstance(body['port'], str) or not re.fullmatch(r'tty(?:ACM|USB)\d{1,3}', body['port'])
            or body['operation'] not in OPERATIONS or body['transport'] not in transports
            or any(not isinstance(body[k], str) or not IDENTIFIER.fullmatch(body[k]) for k in ('hardware_id','device_id'))):
        raise RequestValidationError(f'Select an authorized {device_label} profile, exact configured controller/device IDs and transport; confirm one operation.')
    # Serialize against local profile edits; the two bounded exchanges can hold the lock for ~6 seconds.
    with repo._lock:
        with repo._connect() as db:
            if not db.execute("SELECT 1 FROM remote_profiles WHERE id=? AND revision=? AND driver_key=?", (body['id'],body['revision'],profile_key)).fetchone():
                raise RequestValidationError('Wireless profile changed or missing; refresh first.')
        port = body['port']
        result = safe_serial_query(server, port, lambda ports: adapter(port, ports, body['operation'], body['hardware_id'], body['device_id'], body['transport']))
    return dict(protocol=protocol, profile_id=body['id'], revision=body['revision'], result=result,
                hardware_verified=False, automatic_transmission=False)
