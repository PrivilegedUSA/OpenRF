"""Read-only power bridge telemetry and conditional energy estimates.

Never negotiates USB PD, changes power output, or enforces battery reserve.
"""
from datetime import datetime, timezone
import os
import re

from .drivers.serial_openrf import eligible_port, _configure, _exchange, _safe_text, SerialSensorError
from .request_errors import RequestValidationError

PROTOCOL = 'openrf.power.serial.v1'
# Transport sanity bounds only; not electrical ratings.
LIMITS = {'battery_percent': (0, 100), 'remaining_wh': (0, 100000),
          'full_wh': (0, 100000), 'battery_voltage_v': (0, 1000),
          'battery_power_w': (-10000, 10000), 'usb_input_w': (0, 10000),
          'solar_input_w': (0, 10000), 'usb_output_w': (0, 10000),
          'battery_temperature_c': (-100, 200)}
STATES = ('active', 'inactive', 'unsupported', 'unknown')


def parse_snapshot(packet, *, reserve_percent=20, hardware_id=None, now=None):
    if type(reserve_percent) is not int or not 0 <= reserve_percent <= 100:
        raise RequestValidationError('Reserve must be a whole percentage from 0 to 100.')
    if (not isinstance(packet, dict) or set(packet) != {'protocol', 'type', 'hardware_id', 'captured_at_utc', 'measurements', 'ports'}
            or packet['protocol'] != PROTOCOL or packet['type'] != 'snapshot'):
        raise RequestValidationError('Expected an exact OpenRF Power Serial v1 snapshot.')
    try:
        ident = _safe_text(packet['hardware_id'], 'hardware ID', 64)
    except SerialSensorError as exc:
        raise RequestValidationError('Invalid reported hardware ID.') from exc
    if hardware_id is not None and hardware_id != ident:
        raise RequestValidationError('Hardware ID changed during exchange.')
    m, ports = packet['measurements'], packet['ports']
    if not isinstance(m, dict) or set(m) != set(LIMITS):
        raise RequestValidationError('Expected exact power measurement fields; use null for missing readings.')
    for key, (low, high) in LIMITS.items():
        value = m[key]
        if value is not None and (type(value) not in (int, float) or not low <= value <= high):
            raise RequestValidationError(f'Invalid {key}; expected bounded numeric reading or null.')
    if all(value is None for value in m.values()):
        raise RequestValidationError('No power measurements reported.')
    remaining, full, watts = (m[k] for k in ('remaining_wh', 'full_wh', 'battery_power_w'))
    if full is not None and (full <= 0 or (remaining is not None and remaining > full)):
        raise RequestValidationError('Full energy must be positive and not below remaining energy.')
    if not isinstance(ports, dict) or set(ports) != {'usb_input', 'solar_input', 'usb_output'}:
        raise RequestValidationError('Expected exact input/output state fields.')
    for key, state in ports.items():
        if state not in STATES or (state in ('inactive', 'unsupported') and m[key+'_w'] not in (None, 0)):
            raise RequestValidationError('Invalid or contradictory power path state.')
        if state == 'unsupported' and m[key+'_w'] is not None:
            raise RequestValidationError('Unsupported power path must report null, not zero.')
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
    # A constant net battery-terminal power model only; not USB output power.
    # Suppress estimates for USB samples whose capture clock is unknown or stale.
    estimates = dict(available_above_reserve_wh=None, hours_to_reserve=None, hours_to_full=None,
                     reserve_status='unknown')
    if remaining is not None and full is not None and freshness in ('HISTORICAL_IMPORT', 'DEVICE_TIME_UNVERIFIED'):
        margin = remaining - full * reserve_percent / 100
        estimates['available_above_reserve_wh'] = round(max(0, margin), 3)
        estimates['reserve_status'] = 'at_or_below' if margin <= 0 else 'above'
        # Ignore tiny rates to avoid meaningless or overflowing projections.
        if watts is not None and watts <= -0.1:
            estimates['hours_to_reserve'] = round(max(0, margin) / -watts, 3)
        if watts is not None and watts >= 0.1:
            estimates['hours_to_full'] = round((full - remaining) / watts, 3)
    return dict(protocol=PROTOCOL, source='HISTORICAL_IMPORT' if hardware_id is None else 'USB_SNAPSHOT',
                hardware_id=ident, measurements=m.copy(), ports=ports.copy(), captured_at_utc=stamp,
                received_at_utc=received.isoformat(timespec='seconds'), freshness=freshness,
                age_seconds=round(age, 1) if age is not None and age >= 0 else None,
                reserve_percent=reserve_percent, estimates=estimates, identity_verified=False,
                calibration_verified=False, control_authorized=False, reserve_enforced=False)


def query_power_port(port, allowed_ports, *, reserve_percent=20, timeout_s=3):
    path = eligible_port(port, allowed_ports)
    try:
        fd = os.open(str(path), os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | getattr(os, 'O_NOFOLLOW', 0))
    except OSError as exc:
        raise SerialSensorError('Cannot open selected power bridge; check access and connection.', 'open_failed') from exc
    try:
        _configure(fd)
        hello = _exchange(fd, b'OPENRF POWER HELLO 1\n', timeout_s)
        if (set(hello) != {'protocol', 'type', 'hardware_id', 'capabilities'} or hello['protocol'] != PROTOCOL
                or hello['type'] != 'hello' or hello['capabilities'] != ['snapshot']):
            raise SerialSensorError('Power bridge handshake not recognized.', 'protocol_mismatch')
        ident = _safe_text(hello['hardware_id'], 'hardware ID', 64)
        return parse_snapshot(_exchange(fd, b'OPENRF POWER SNAPSHOT 1\n', timeout_s),
                              hardware_id=ident, reserve_percent=reserve_percent)
    finally:
        os.close(fd)
