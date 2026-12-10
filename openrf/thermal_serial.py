"""Explicit USB radiometric frame exchange; no automatic capture or persistence."""
from datetime import datetime, timezone
import math
import os
import re

from .drivers.serial_openrf import eligible_port, _configure, _exchange, _safe_text, SerialSensorError
from .request_errors import RequestValidationError

PROTOCOL = 'openrf.thermal.serial.v1'
MAX_PIXELS = 2048


def parse_frame(packet, *, hardware_id=None, now=None):
    """Validate a row-major Celsius grid; null is a missing pixel, not zero."""
    fields = {'protocol', 'type', 'hardware_id', 'width', 'height', 'unit', 'pixels', 'captured_at_utc'}
    if not isinstance(packet, dict) or set(packet) != fields or packet['protocol'] != PROTOCOL or packet['type'] != 'frame':
        raise RequestValidationError('Expected an OpenRF Thermal Serial v1 frame with exact fields.')
    try:
        ident = _safe_text(packet['hardware_id'], 'hardware ID', 64)
    except SerialSensorError as exc:
        raise RequestValidationError('Invalid reported thermal hardware ID.') from exc
    if hardware_id is not None and ident != hardware_id:
        raise RequestValidationError('Thermal hardware ID changed during exchange.')
    w, h = packet['width'], packet['height']
    if type(w) is not int or type(h) is not int or not 1 <= w <= 64 or not 1 <= h <= 64 or w*h > MAX_PIXELS:
        raise RequestValidationError('Thermal grid must be 1–64 pixels per side, at most 2048 total.')
    values = packet['pixels']
    if packet['unit'] != 'C' or not isinstance(values, list) or len(values) != w*h:
        raise RequestValidationError('Expected exactly width × height Celsius pixels.')
    for v in values:
        if v is not None and (type(v) not in (int, float) or not -273.15 <= v <= 2000 or not math.isfinite(v)):
            raise RequestValidationError('Pixels must be finite Celsius numbers within transport bounds or null.')
    valid = [v for v in values if v is not None]
    if not valid:
        raise RequestValidationError('No valid temperature pixels in frame.')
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
    return dict(protocol=PROTOCOL, source='HISTORICAL_IMPORT' if hardware_id is None else 'USB_SNAPSHOT',
                hardware_id=ident, width=w, height=h, unit='C', pixels=values, captured_at_utc=stamp,
                received_at_utc=received.isoformat(timespec='seconds'), freshness=freshness,
                age_seconds=round(age, 1) if age is not None and age >= 0 else None,
                minimum=min(valid), maximum=max(valid), mean=sum(valid)/len(valid), valid_pixels=len(valid),
                identity_verified=False, calibration_verified=False)


def query_thermal_port(port, allowed_ports, *, timeout_s=3):
    path = eligible_port(port, allowed_ports)
    try:
        fd = os.open(str(path), os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | getattr(os, 'O_NOFOLLOW', 0))
    except OSError as exc:
        raise SerialSensorError('Cannot open selected thermal USB port; check access and connection.', 'open_failed') from exc
    try:
        _configure(fd)
        hello = _exchange(fd, b'OPENRF THERMAL HELLO 1\n', timeout_s)
        if (set(hello) != {'protocol', 'type', 'hardware_id', 'capabilities'} or hello['protocol'] != PROTOCOL
                or hello['type'] != 'hello' or hello['capabilities'] != ['THERMAL_C_GRID']):
            raise SerialSensorError('Thermal bridge handshake not recognized.', 'protocol_mismatch')
        ident = _safe_text(hello['hardware_id'], 'hardware ID', 64)
        frame = _exchange(fd, b'OPENRF THERMAL FRAME 1\n', timeout_s)
        return parse_frame(frame, hardware_id=ident)
    finally:
        os.close(fd)
