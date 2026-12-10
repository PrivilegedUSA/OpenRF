"""Operator-selected LXMF handoff candidates; never forward or queue automatically."""
from datetime import datetime, timezone
import re

from .request_errors import RequestValidationError
from .satellite_text import PROFILE, prepare_outbound

LIMIT = 20


def validate_request(body):
    if (not isinstance(body, dict) or set(body) != {'review_confirmed'}
            or body['review_confirmed'] is not True):
        raise RequestValidationError('Confirm private local LXMF text review first')


def candidates(snapshot):
    """Use existing manager's local snapshot, not a client-supplied message claim."""
    if not isinstance(snapshot, dict) or not isinstance(snapshot.get('messages'), list):
        raise RequestValidationError('Local LXMF snapshot unavailable')
    rows = []
    for row in snapshot['messages'][-1000:]:
        if (not isinstance(row, dict) or row.get('direction') != 'IN'
                or row.get('status') != 'RECEIVED_VALID_SIGNATURE' or row.get('attachment') is not None):
            continue
        sender, stamp, text = row.get('destination'), row.get('utc'), row.get('text')
        if (not isinstance(sender, str) or not re.fullmatch(r'[0-9a-fA-F]{32}', sender)
                or not isinstance(stamp, str) or not 1 <= len(stamp) <= 50):
            continue
        try:
            when = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
            if when.utcoffset() is None:
                continue
            when = when.astimezone(timezone.utc)
            size = prepare_outbound(text)['payload_bytes']
        except (ValueError, OverflowError):
            continue
        rows.append((when, {'sender': sender.lower(), 'received_at': when.isoformat(),
                            'text': text, 'payload_bytes': size}))
    rows.sort(key=lambda item: item[0], reverse=True)
    return {'kind': 'SATELLITE_LXMF_HANDOFF', 'schema_version': 1, 'profile': PROFILE,
            'limit': LIMIT, 'messages': [row for _, row in rows[:LIMIT]],
            'live_forwarding': False, 'queues_messages': False, 'contacts_provider': False,
            'performs_transmission': False, 'delivery_verified': False, 'pocket_identity_verified': False}
