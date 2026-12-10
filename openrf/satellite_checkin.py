"""Explicit, unsaved location check-in preview; no transport or background polling."""
from datetime import datetime, timezone
import math
from threading import Lock

from .gnss import read_local_gpsd
from .request_errors import RequestValidationError
from .satellite_text import PROFILE, prepare_outbound

_READ_LOCK = Lock()


def _number(value, lo, hi):
    if type(value) not in (int, float) or not lo <= value <= hi or not math.isfinite(value):
        raise RequestValidationError('Invalid check-in coordinate or accuracy')
    return float(value)


def preview(body):
    if not isinstance(body, dict) or body.get('location_confirmed') is not True:
        raise RequestValidationError('Explicit location preview consent required')
    source = body.get('source')
    if source == 'manual' and set(body) == {'source', 'location_confirmed', 'latitude', 'longitude'}:
        lat = _number(body['latitude'], -90, 90)
        lon = _number(body['longitude'], -180, 180)
        timestamp = datetime.now(timezone.utc).isoformat(timespec='seconds')
        text = (f'CHECK-IN (manual coordinates; not GPS verified)\n'
                f'Lat {lat:.5f}, Lon {lon:.5f}\nPrepared UTC {timestamp}\nAccuracy unknown')
    elif source == 'gpsd' and set(body) == {'source', 'location_confirmed'}:
        if not _READ_LOCK.acquire(blocking=False):
            raise RequestValidationError('Location preview already in progress')
        try:
            fix = read_local_gpsd()
        finally:
            _READ_LOCK.release()
        if fix.get('status') != 'fix' or fix.get('source') != 'gpsd':
            raise RequestValidationError('Fresh local gpsd fix with reported accuracy unavailable')
        lat = _number(fix.get('latitude'), -90, 90)
        lon = _number(fix.get('longitude'), -180, 180)
        accuracy = _number(fix.get('accuracy_m'), 0, 150000)
        try:
            stamp = datetime.fromisoformat(fix['utc_timestamp'])
            if stamp.tzinfo is None or not -3 <= (datetime.now(timezone.utc)-stamp).total_seconds() <= 15:
                raise ValueError()
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            raise RequestValidationError('Local gpsd fix timestamp stale or invalid') from exc
        timestamp = stamp.astimezone(timezone.utc).isoformat(timespec='seconds')
        # Round coordinates to five decimals; round reported error upward and
        # label as an estimate, not a guaranteed radius or verified position.
        text = (f'CHECK-IN (local gpsd reported; unverified)\n'
                f'Lat {lat:.5f}, Lon {lon:.5f}\nFix UTC {timestamp}\n'
                f'Reported horizontal error estimate {math.ceil(accuracy)} m')
    else:
        raise RequestValidationError('Unsupported check-in source or fields')
    return {'kind': 'SATELLITE_CHECKIN_PREVIEW', 'schema_version': 1, 'profile': PROFILE,
            'source': source, 'text': text, 'payload_bytes': prepare_outbound(text)['payload_bytes'],
            'state': 'prepared_not_sent', 'persisted': False, 'performs_transmission': False,
            'contacts_provider': False, 'delivery_verified': False, 'monitored_sos_supported': False}
