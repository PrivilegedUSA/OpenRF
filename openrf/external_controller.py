"""Experimental authenticated USB bridge for a configured low-voltage indicator.

No GPIO/pin selection, arbitrary RF frames, relays, access controls or retries.
A dedicated pre-provisioned key authenticates the bridge, not downstream hardware.
"""
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
import re
import secrets

from . import wireless_remote
from .drivers.serial_openrf import eligible_port, _configure, _exchange, SerialSensorError
from .request_errors import RequestValidationError

PROTOCOL = 'openrf.external.indicator.v1'
TRANSPORTS = ('esp32', 'lora', 'wired')
OPERATIONS = wireless_remote.OPERATIONS
PROFILE_KEY = 'external_controller'
DEVICE_CLASS = 'low_voltage_indicator'
KEY_PATTERN = re.compile(r'[0-9a-fA-F]{64}')


def listing(repo):
    return wireless_remote.listing(repo, profile_key=PROFILE_KEY, protocol=PROTOCOL)


def _canonical(packet):
    return json.dumps(packet, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')


def _signed(key, packet):
    return {**packet, 'mac': hmac.new(key, _canonical(packet), hashlib.sha256).hexdigest()}


def _verified(key, response, expected):
    """Verify exact expected fields and MAC; never include received data in errors."""
    if set(response) != set(expected) | {'mac'} or any(response[k] != v for k, v in expected.items()):
        return False
    mac = response['mac']
    return isinstance(mac, str) and re.fullmatch(r'[0-9a-f]{64}', mac) is not None and hmac.compare_digest(mac, _signed(key, expected)['mac'])


def exchange(port, ports, operation, hardware_id, device_id, transport, key):
    path = eligible_port(port, ports)
    try:
        fd = os.open(str(path), os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | getattr(os, 'O_NOFOLLOW', 0))
    except OSError as exc:
        raise SerialSensorError('Cannot open selected indicator controller.', 'open_failed') from exc
    try:
        _configure(fd)
        target = dict(protocol=PROTOCOL, hardware_id=hardware_id, device_id=device_id,
                      transport=transport, device_class=DEVICE_CLASS)
        nonce = secrets.token_hex(32)
        challenge = dict(**target, type='challenge', nonce=nonce)
        hello = _exchange(fd, _canonical(challenge) + b'\n')
        bridge_nonce = hello.get('bridge_nonce')
        expected = dict(**target, type='hello', nonce=nonce, bridge_nonce=bridge_nonce, capabilities=list(OPERATIONS))
        if (not isinstance(bridge_nonce, str) or not re.fullmatch(r'[0-9a-f]{64}', bridge_nonce)
                or not _verified(key, hello, expected)):
            raise SerialSensorError('Controller authentication or target mismatch; no operation sent.', 'authentication_failed')
        request = dict(**target, type='request', nonce=nonce, bridge_nonce=bridge_nonce, operation=operation)
        response = _exchange(fd, _canonical(_signed(key, request)) + b'\n')
        outcome, state = response.get('outcome'), response.get('state')
        if (outcome not in ('reported_ok', 'reported_failed', 'unknown') or state not in ('on', 'off', 'unknown')
                or not _verified(key, response, dict(**target, type='result', nonce=nonce, bridge_nonce=bridge_nonce, operation=operation,
                                                    outcome=outcome, state=state))):
            raise SerialSensorError('Unauthenticated or invalid controller result; physical outcome unknown.', 'invalid_frame')
        return dict(hardware_id=hardware_id, device_id=device_id, transport=transport,
                    device_class=DEVICE_CLASS, operation=operation, outcome=outcome, state=state,
                    bridge_authenticated=True, received_at_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'))
    finally:
        os.close(fd)


def operate(repo, server, body):
    if not isinstance(body, dict) or not isinstance(body.get('bridge_key'), str) or not KEY_PATTERN.fullmatch(body['bridge_key']):
        raise RequestValidationError('Enter the dedicated 32-byte bridge key as 64 hexadecimal characters.')
    key = bytes.fromhex(body['bridge_key'])
    # No persistence or echo of key; shared profile validation/serial ownership guard.
    request = {k: v for k, v in body.items() if k != 'bridge_key'}
    def adapter(port, ports, operation, hardware_id, device_id, transport):
        return exchange(port, ports, operation, hardware_id, device_id, transport, key)
    return wireless_remote.operate(repo, server, request, profile_key=PROFILE_KEY, protocol=PROTOCOL,
                                   transports=TRANSPORTS, adapter=adapter, device_label="indicator")
