"""Bounded authenticated plaintext schema. No paths, file I/O or rendering."""
import base64
import binascii
import json
import re
import secrets

from .request_errors import RequestValidationError

MAX_RECORDS = 32
MAX_DOCUMENT = 64 * 1024
MAX_TOTAL = 512 * 1024
MAX_TEXT = 8192


def text(value, limit, *, single=False):
    if not isinstance(value, str) or not value.strip():
        raise RequestValidationError('Invalid vault text')
    try:
        size = len(value.encode('utf-8'))
    except UnicodeError:
        raise RequestValidationError('Invalid vault text encoding') from None
    if size > limit or (single and any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise RequestValidationError('Invalid vault text length or characters')
    return value


def record(body):
    kind = body.get('kind')
    title = text(body.get('title'), 256, single=True)
    content = body.get('content')
    if kind in ('note', 'record'):
        text(content, MAX_TEXT)
    elif kind == 'document':
        if not isinstance(content, str) or len(content) > (MAX_DOCUMENT+2)//3*4:
            raise RequestValidationError('Invalid document size')
        try:
            raw = base64.b64decode(content, validate=True)
        except (ValueError, binascii.Error):
            raise RequestValidationError('Invalid document encoding') from None
        if not 0 < len(raw) <= MAX_DOCUMENT or base64.b64encode(raw).decode('ascii') != content:
            raise RequestValidationError('Invalid document size or encoding')
    else:
        raise RequestValidationError('Unsupported vault record type')
    return {'kind': kind, 'title': title, 'content': content}


def encode(records):
    raw = json.dumps({'format': 1, 'records': records}, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    if len(records) > MAX_RECORDS or len(raw) > MAX_TOTAL:
        raise RequestValidationError('Vault capacity reached; no changes saved')
    return raw


def strict_json(raw):
    """Accept only UTF-8 JSON with unique object keys and finite JSON constants."""
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON field')
            result[key] = value
        return result

    def reject_constant(_value):
        raise ValueError('Invalid JSON constant')

    return json.loads(raw.decode('utf-8', errors='strict'),
                      object_pairs_hook=unique, parse_constant=reject_constant)


def decode(raw, marker):
    if raw == marker:
        return []
    try:
        if len(raw) > MAX_TOTAL:
            raise ValueError()
        data = strict_json(raw)
        if not isinstance(data, dict) or set(data) != {'format', 'records'} or type(data['format']) is not int or data['format'] != 1:
            raise ValueError()
        records = data['records']
        if not isinstance(records, list) or len(records) > MAX_RECORDS:
            raise ValueError()
        seen = set()
        for item in records:
            if not isinstance(item, dict) or set(item) != {'id', 'kind', 'title', 'content'}:
                raise ValueError()
            ident = item['id']
            if not isinstance(ident, str) or not re.fullmatch('[0-9a-f]{32}', ident) or ident in seen:
                raise ValueError()
            seen.add(ident)
            record(item)
        return records
    except (ValueError, UnicodeError, RecursionError, TypeError):
        raise RequestValidationError('Unsupported or invalid authenticated vault contents') from None


def apply(records, body):
    action = body['action']
    if action == 'list':
        return {'records': [{k: v for k, v in item.items() if k != 'content'} for item in records]}, False
    if action == 'add':
        item = {'id': secrets.token_hex(16), **record(body)}
        records.append(item)
        return {'saved': True}, True
    item = next((r for r in records if r['id'] == body.get('id')), None)
    if item is None:
        raise RequestValidationError('Vault record not found')
    if action == 'read':
        return {'record': item}, False
    if action == 'update':
        item.update(record(body))
    elif action == 'delete':
        records.remove(item)
    return {'saved': True}, True
