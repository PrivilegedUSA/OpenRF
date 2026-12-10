"""Bounded historical import of authorized rtl_433 weather decoder JSON lines.

No raw RF decoding, executable invocation, device opening, persistence or alerts.
"""
from datetime import datetime, timezone
import json
import re

from .request_errors import RequestValidationError

MAX_TEXT = 4096  # ASCII; stays inside the default HTTP ceiling for escaped JSON.
MAX_LINES = 20
MAX_LINE = 1024
_MODEL = re.compile(r'[A-Za-z0-9][A-Za-z0-9 _.+-]{0,79}\Z', re.ASCII)


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('duplicate')
        obj[key] = value
    return obj


def _constant(_value):
    raise ValueError('nonfinite')


def _number(value, lower, upper):
    if type(value) not in (int, float) or not lower <= value <= upper:
        raise ValueError('range')
    return float(value)


def _reading(line):
    if len(line) > MAX_LINE:
        raise ValueError('length')
    obj = json.loads(line, object_pairs_hook=_unique, parse_constant=_constant)
    if not isinstance(obj, dict) or not isinstance(obj.get('model'), str) or not _MODEL.fullmatch(obj['model']):
        raise ValueError('model')
    c, f, h = 'temperature_C', 'temperature_F', 'humidity'
    if c in obj and f in obj:
        raise ValueError('ambiguous units')
    temp = None
    if c in obj:
        temp = _number(obj[c], -100, 150)
    elif f in obj:
        temp = (_number(obj[f], -148, 302) - 32) * 5 / 9
    humidity = _number(obj[h], 0, 100) if h in obj else None
    if temp is None and humidity is None:
        raise ValueError('no supported fields')
    # Drop all device IDs, timestamps of uncertain provenance, coordinates and
    # other raw data. This does not authenticate the decoder or sensor.
    return {'model': obj['model'], 'temperature_c': temp,
            'relative_humidity_pct': humidity}


def preview(body):
    if (not isinstance(body, dict) or set(body) != {'text', 'authorized'}
            or body['authorized'] is not True or not isinstance(body['text'], str)
            or not 1 <= len(body['text']) <= MAX_TEXT
            or any(not (32 <= ord(ch) <= 126 or ch in '\r\n\t') for ch in body['text'])):
        raise RequestValidationError('Confirm authorized sensor data and provide up to 4096 ASCII characters of JSON lines.')
    lines = [(n, line.strip()) for n, line in enumerate(body['text'].splitlines(), 1) if line.strip()]
    if not 1 <= len(lines) <= MAX_LINES:
        raise RequestValidationError('Provide 1–20 nonempty JSON lines.')
    readings, rejected = [], []
    for n, line in lines:
        try:
            readings.append({'line': n, **_reading(line)})
        except (ValueError, RecursionError):
            rejected.append({'line': n, 'reason': 'Malformed or unsupported weather reading'})
    return {'kind': 'HISTORICAL_DECODER_PREVIEW', 'schema_version': 1,
            'decoder': 'rtl_433', 'previewed_at_utc': datetime.now(timezone.utc).isoformat(),
            'live': False, 'rf_verified': False, 'persisted': False,
            'performs_transmission': False, 'readings': readings, 'rejected': rejected}
