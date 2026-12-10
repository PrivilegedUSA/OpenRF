"""Bounded, explicit lightning/radiation bridge snapshots; not safety alarms."""
from datetime import datetime, timezone
import os
import re

from .drivers.serial_openrf import eligible_port, _configure, _exchange, _safe_text, SerialSensorError
from .request_errors import RequestValidationError

PROTOCOL = 'openrf.hazard.serial.v1'
KINDS = ('lightning', 'radiation')


def _number(value, maximum, name, *, integer=False):
    if value is None:
        return None
    allowed = (int,) if integer else (int, float)
    if type(value) not in allowed or not 0 <= value <= maximum:
        raise RequestValidationError(f'Invalid {name}; expected a bounded nonnegative number or null.')
    return value


def parse_snapshot(packet, *, hardware_id=None, expected_kind=None, now=None):
    fields = {'protocol', 'type', 'hardware_id', 'kind', 'captured_at_utc', 'measurements'}
    if (not isinstance(packet, dict) or set(packet) != fields or packet['protocol'] != PROTOCOL
            or packet['type'] != 'snapshot' or packet['kind'] not in KINDS):
        raise RequestValidationError('Expected an OpenRF Hazard Serial v1 snapshot with exact fields.')
    kind = packet['kind']
    if expected_kind is not None and kind != expected_kind:
        raise RequestValidationError('Unexpected sensor kind during exchange.')
    try:
        ident = _safe_text(packet['hardware_id'], 'hardware ID', 64)
    except SerialSensorError as exc:
        raise RequestValidationError('Invalid reported hardware ID.') from exc
    if hardware_id is not None and ident != hardware_id:
        raise RequestValidationError('Hardware ID changed during exchange.')
    m = packet['measurements']
    if not isinstance(m, dict):
        raise RequestValidationError('Measurements must be an object.')
    if kind == 'lightning':
        if set(m) != {'event', 'distance_km'} or m['event'] not in ('strike_reported', 'noise', 'disturber', 'no_event_reported', 'unknown'):
            raise RequestValidationError('Invalid lightning event fields.')
        _number(m['distance_km'], 1000, 'reported distance')
        if m['event'] != 'strike_reported' and m['distance_km'] is not None:
            raise RequestValidationError('Only a reported strike may have a distance estimate.')
    else:
        if set(m) != {'counts', 'window_seconds', 'dose_rate_usv_h'}:
            raise RequestValidationError('Invalid radiation fields.')
        counts = _number(m['counts'], 1000000000, 'counts', integer=True)
        window = _number(m['window_seconds'], 86400, 'counting window')
        dose = _number(m['dose_rate_usv_h'], 1000000000, 'reported dose rate')
        if (counts is None) != (window is None) or (window is not None and window < 1):
            raise RequestValidationError('Counts require a counting window of at least one second, or both must be null.')
        if counts is None and dose is None:
            raise RequestValidationError('No radiation measurement reported.')
    received = now or datetime.now(timezone.utc)
    stamp = packet['captured_at_utc']
    age = None
    if stamp is not None:
        if not isinstance(stamp, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z', stamp):
            raise RequestValidationError('Capture time must be UTC YYYY-MM-DDTHH:MM:SSZ or null.')
        try:
            age = (received - datetime.fromisoformat(stamp.replace('Z', '+00:00'))).total_seconds()
        except ValueError as exc:
            raise RequestValidationError('Invalid capture UTC time.') from exc
    freshness = ('HISTORICAL_IMPORT' if hardware_id is None else 'TIME_UNKNOWN' if age is None else
                 'CLOCK_SKEW' if age < -5 else 'STALE' if age > 60 else 'DEVICE_TIME_UNVERIFIED')
    cpm = None
    if kind == 'radiation' and m['counts'] is not None:
        cpm = m['counts'] * 60 / m['window_seconds']
    return dict(protocol=PROTOCOL, source='HISTORICAL_IMPORT' if hardware_id is None else 'USB_SNAPSHOT',
                kind=kind, hardware_id=ident, measurements=m.copy(), counts_per_minute=cpm,
                captured_at_utc=stamp, received_at_utc=received.isoformat(timespec='seconds'),
                freshness=freshness, age_seconds=round(age, 1) if age is not None and age >= 0 else None,
                identity_verified=False, calibration_verified=False, safety_assessment=False)


def query_hazard_port(port, allowed_ports, kind, *, timeout_s=3):
    if kind not in KINDS:
        raise RequestValidationError('Choose lightning or radiation.')
    path = eligible_port(port, allowed_ports)
    try:
        fd = os.open(str(path), os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | getattr(os, 'O_NOFOLLOW', 0))
    except OSError as exc:
        raise SerialSensorError('Cannot open selected hazard USB port; check access and connection.', 'open_failed') from exc
    try:
        _configure(fd)
        hello = _exchange(fd, b'OPENRF HAZARD HELLO 1\n', timeout_s)
        capabilities = hello.get('capabilities')
        if (set(hello) != {'protocol', 'type', 'hardware_id', 'capabilities'} or hello['protocol'] != PROTOCOL
                or hello['type'] != 'hello' or not isinstance(capabilities, list)
                or not 1 <= len(capabilities) <= 2 or any(c not in KINDS for c in capabilities)
                or capabilities.count(kind) != 1 or len(set(capabilities)) != len(capabilities)):
            raise SerialSensorError('Hazard bridge handshake or selected capability not recognized.', 'protocol_mismatch')
        ident = _safe_text(hello['hardware_id'], 'hardware ID', 64)
        command = b'OPENRF HAZARD LIGHTNING 1\n' if kind == 'lightning' else b'OPENRF HAZARD RADIATION 1\n'
        return parse_snapshot(_exchange(fd, command, timeout_s), hardware_id=ident, expected_kind=kind)
    finally:
        os.close(fd)
