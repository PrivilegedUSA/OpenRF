"""Manual, pair-key authenticated text envelopes; no transport or trust grant."""
import hashlib
import hmac
import json
import re
import secrets
import time

from .device_peers import _unique, _uuid
from .request_errors import RequestValidationError

KIND = 'OPENRF_PEER_TEXT'
MAX_VERIFICATIONS = 4096


def init(db):
    # Never evict automatically: old envelopes must not become acceptable again.
    db.execute('''CREATE TABLE IF NOT EXISTS ecosystem_text_verifications (
        sender TEXT NOT NULL, nonce TEXT NOT NULL,
        PRIMARY KEY(sender,nonce))''')


FIELDS = {'kind', 'schema_version', 'sender', 'recipient', 'nonce', 'created_unix', 'text'}


def _hex(value, length):
    return isinstance(value, str) and len(value) == length and re.fullmatch(r'[0-9a-f]+', value) is not None


def _text(value):
    if not isinstance(value, str) or not 1 <= len(value) <= 512 or not value.strip():
        raise RequestValidationError('Enter nonempty text of at most 512 UTF-8 bytes')
    try:
        size = len(value.encode('utf-8'))
    except UnicodeError:
        raise RequestValidationError('Invalid text encoding') from None
    if size > 512 or any(ord(c) < 32 and c not in '\n\t' or 127 <= ord(c) <= 159 for c in value):
        raise RequestValidationError('Text exceeds limits or contains unsupported controls')
    return value


def _tag(key, envelope):
    canonical = json.dumps(envelope, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')
    return hmac.new(key, b'OpenRF peer text v1\x00' + canonical, hashlib.sha256).hexdigest()


def _parse(raw):
    if not isinstance(raw, str) or not 1 <= len(raw) <= 8192:
        raise RequestValidationError('Invalid peer envelope size')
    try:
        value = json.loads(raw, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise RequestValidationError('Invalid peer envelope JSON') from None
    if (not isinstance(value, dict) or set(value) != FIELDS | {'tag'} or value['kind'] != KIND
            or type(value['schema_version']) is not int or value['schema_version'] != 1
            or not _hex(value['nonce'], 32) or not _hex(value['tag'], 64)
            or type(value['created_unix']) is not int or not 0 <= value['created_unix'] <= 253402300799):
        raise RequestValidationError('Invalid peer envelope format')
    _uuid(value['sender'])
    _uuid(value['recipient'])
    _text(value['text'])
    return value


def operate(repo, body):
    if not isinstance(body, dict) or body.get('confirmed') is not True:
        raise RequestValidationError('Confirm the local test operation')
    action = body.get('action')
    if action not in ('prepare', 'verify') or set(body) != {'action', 'confirmed', 'peer_id', 'key', 'text' if action == 'prepare' else 'envelope'}:
        raise RequestValidationError('Invalid peer text operation')
    peer_id = _uuid(body['peer_id'])
    if not _hex(body['key'], 64) or body['key'] == '0' * 64:
        raise RequestValidationError('Use a randomly generated 32-byte pair key as 64 lowercase hexadecimal characters')
    key = bytes.fromhex(body['key'])
    with repo._lock, repo._connect() as db:
        # Check enrollment and consume the nonce in one transaction, including
        # when another process is concurrently removing a peer or verifying.
        db.execute('BEGIN IMMEDIATE' if action == 'verify' else 'BEGIN')
        local = db.execute('SELECT installation_id FROM ecosystem_profile WHERE singleton=1').fetchone()
        peer = db.execute('SELECT 1 FROM ecosystem_peers WHERE installation_id=?', (peer_id,)).fetchone()
        if not local or not peer or local['installation_id'] == peer_id:
            raise RequestValidationError('Create a local profile and enroll the other device first')
        local_id = local['installation_id']
        result = dict(kind='OPENRF_MANUAL_PEER_TEXT_RESULT', schema_version=1, local_only=True,
                      encrypted=False, trust_granted=False, replay_checked=False, transmitted=False, stored=False)
        if action == 'prepare':
            envelope = dict(kind=KIND, schema_version=1, sender=local_id, recipient=peer_id,
                            nonce=secrets.token_hex(16), created_unix=int(time.time()), text=_text(body['text']))
            envelope['tag'] = _tag(key, envelope)
            return dict(result, status='prepared', envelope=json.dumps(envelope, ensure_ascii=True, separators=(',', ':')))
        envelope = _parse(body['envelope'])
        tag = envelope.pop('tag')
        if envelope['sender'] != peer_id or envelope['recipient'] != local_id or not hmac.compare_digest(tag, _tag(key, envelope)):
            raise RequestValidationError('Envelope authentication or device binding failed')
        nonce = envelope['nonce']
        if db.execute('SELECT 1 FROM ecosystem_text_verifications WHERE sender=? AND nonce=?', (peer_id, nonce)).fetchone():
            raise RequestValidationError('Envelope nonce already verified; prepare a new message')
        if db.execute('SELECT COUNT(*) FROM ecosystem_text_verifications').fetchone()[0] >= MAX_VERIFICATIONS:
            raise RequestValidationError('Text verification history full; no nonce consumed')
        db.execute('INSERT INTO ecosystem_text_verifications VALUES(?,?)', (peer_id, nonce))
        return dict(result, status='key_verified', text=envelope['text'], sender=peer_id,
                    created_unix=envelope['created_unix'], replay_checked=True)
