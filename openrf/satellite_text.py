"""Offline candidate RockBLOCK SBD text codec. No transport or service client.

Frame layout: Ground Control RockBLOCK AT command reference, SBDWB/SBDRB.
https://docs.groundcontrol.com/iot/rockblock/user-manual/at-commands
"""
import re

from .request_errors import RequestValidationError

PROFILE = 'rockblock_sbd_9602_9603'
MO_LIMIT = 340
MT_LIMIT = 270


def _text_bytes(text, limit):
    if not isinstance(text, str) or not 1 <= len(text) <= limit or not text.strip():
        raise RequestValidationError('Enter nonempty test text within the byte limit')
    if any(not c.isprintable() and c != '\n' for c in text):
        raise RequestValidationError('Only printable UTF-8 text and line feeds are supported')
    try:
        payload = text.encode('utf-8', errors='strict')
    except UnicodeError as exc:
        raise RequestValidationError('Invalid UTF-8 text') from exc
    if len(payload) > limit:
        raise RequestValidationError('UTF-8 payload exceeds profile byte limit')
    return payload


def _checksum(payload):
    return (sum(payload) & 0xffff).to_bytes(2, 'big')


def prepare_outbound(text):
    payload = _text_bytes(text, MO_LIMIT)
    return {'state': 'prepared_not_sent', 'payload_bytes': len(payload),
            'limit_bytes': MO_LIMIT, 'frame_hex': (payload + _checksum(payload)).hex().upper()}


def decode_inbound(frame_hex):
    if (not isinstance(frame_hex, str) or not 8 <= len(frame_hex) <= 2*(MT_LIMIT+4)
            or len(frame_hex) % 2 or not re.fullmatch(r'[0-9A-Fa-f]+', frame_hex)):
        raise RequestValidationError('Expected a complete bounded hexadecimal test frame')
    frame = bytes.fromhex(frame_hex)
    length = int.from_bytes(frame[:2], 'big')
    payload = frame[2:-2]
    if length > MT_LIMIT or len(payload) != length or frame[-2:] != _checksum(payload):
        raise RequestValidationError('Test frame length or checksum mismatch')
    if not length:
        return {'state': 'empty_test_frame', 'payload_bytes': 0, 'limit_bytes': MT_LIMIT, 'text': None}
    try:
        text = payload.decode('utf-8', errors='strict')
    except UnicodeError as exc:
        raise RequestValidationError('Test frame does not contain UTF-8 text') from exc
    _text_bytes(text, MT_LIMIT)
    return {'state': 'decoded_test_frame', 'payload_bytes': length, 'limit_bytes': MT_LIMIT, 'text': text}


def preview(body):
    if (not isinstance(body, dict) or set(body) != {'profile', 'direction', 'value', 'test_only'}
            or body['profile'] != PROFILE or body['test_only'] is not True):
        raise RequestValidationError('Select the candidate profile and explicitly confirm test-only input')
    direction = body['direction']
    if direction == 'outbound':
        result = prepare_outbound(body['value'])
    elif direction == 'inbound':
        result = decode_inbound(body['value'])
    else:
        raise RequestValidationError('Unknown test direction')
    return {'schema_version': 1, 'kind': 'SATELLITE_TEXT_TEST_PREVIEW', 'profile': PROFILE,
            'direction': direction, 'test_only': True, 'live': False, 'persisted': False,
            'opens_serial_ports': False, 'contacts_provider': False, 'performs_transmission': False,
            'delivery_verified': False, 'monitored_sos_supported': False, **result}
