"""Explicit manual journal text exchange. No remote writes or trust grants."""
import hashlib
import hmac
import json

from . import field_journal as journal
from .device_messages import _hex
from .device_peers import _unique, _uuid
from .request_errors import RequestValidationError
from .storage import now_iso

KIND = 'OPENRF_PEER_JOURNAL'
MAX_IMPORTS = 1024
MAX_ENVELOPE = 18000
FIELDS = {'kind', 'schema_version', 'sender', 'recipient', 'source_id', 'revision', 'record'}


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS ecosystem_journal_imports (
        sender TEXT NOT NULL, source_id INTEGER NOT NULL, revision INTEGER NOT NULL,
        local_id INTEGER NOT NULL, imported_utc TEXT NOT NULL,
        PRIMARY KEY(sender,source_id))''')


def _record(record):
    if not isinstance(record, dict) or set(record) != {'title', 'note', 'category'}:
        raise RequestValidationError('Expected journal title, note and category only')
    values = journal.normalize(dict(record, tags=[]))
    if dict(zip(('title', 'note', 'category'), values[:3])) != record:
        raise RequestValidationError('Noncanonical journal text')
    if sum(len(v.encode('utf-8')) for v in values[:3]) > 2048:
        raise RequestValidationError('Journal text exceeds 2048 UTF-8 bytes')
    return record


def _tag(key, envelope):
    raw = json.dumps(envelope, sort_keys=True, ensure_ascii=True, separators=(',', ':')).encode('ascii')
    return hmac.new(key, b'OpenRF peer journal v1\x00' + raw, hashlib.sha256).hexdigest()


def _parse(raw):
    if not isinstance(raw, str) or not 1 <= len(raw) <= MAX_ENVELOPE:
        raise RequestValidationError('Invalid journal envelope size')
    try:
        value = json.loads(raw, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise RequestValidationError('Invalid journal envelope JSON') from None
    if (not isinstance(value, dict) or set(value) != FIELDS | {'tag'} or value['kind'] != KIND
            or type(value['schema_version']) is not int or value['schema_version'] != 1 or not _hex(value['tag'], 64)):
        raise RequestValidationError('Invalid journal envelope format')
    _uuid(value['sender'])
    _uuid(value['recipient'])
    journal.positive(value['source_id'], 'source ID')
    journal.positive(value['revision'], 'revision')
    _record(value['record'])
    return value


def operate(repo, body):
    if not isinstance(body, dict) or body.get('confirmed') is not True:
        raise RequestValidationError('Confirm the local journal exchange operation')
    action = body.get('action')
    result = dict(kind='OPENRF_MANUAL_JOURNAL_SYNC_RESULT', schema_version=1, local_only=True,
                  encrypted=False, trust_granted=False, transmitted=False)
    if action == 'list' and set(body) == {'action', 'confirmed'}:
        with repo._connect() as db:
            rows = db.execute('''SELECT id,revision,title FROM field_journal WHERE id NOT IN
                (SELECT local_id FROM ecosystem_journal_imports) ORDER BY id DESC LIMIT 20''').fetchall()
        return dict(result, status='listed', entries=[dict(row) for row in rows])
    fields = {'action', 'confirmed', 'peer_id', 'key'}
    if action == 'prepare':
        fields |= {'source_id', 'revision'}
    elif action in ('preview', 'import'):
        fields |= {'envelope'}
    else:
        raise RequestValidationError('Invalid journal exchange operation')
    if set(body) != fields:
        raise RequestValidationError('Invalid journal exchange fields')
    peer_id = _uuid(body['peer_id'])
    if not _hex(body['key'], 64) or body['key'] == '0' * 64:
        raise RequestValidationError('Use a random 32-byte pair key in lowercase hex')
    key = bytes.fromhex(body['key'])
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE' if action == 'import' else 'BEGIN')
        local = db.execute('SELECT installation_id FROM ecosystem_profile WHERE singleton=1').fetchone()
        peer = db.execute('SELECT 1 FROM ecosystem_peers WHERE installation_id=?', (peer_id,)).fetchone()
        if not local or not peer or local['installation_id'] == peer_id:
            raise RequestValidationError('Create local profile and enroll the other device first')
        local_id = local['installation_id']
        if action == 'prepare':
            ident = journal.positive(body['source_id'], 'source ID')
            revision = journal.positive(body['revision'], 'revision')
            row = db.execute('SELECT title,note,category,revision FROM field_journal WHERE id=?', (ident,)).fetchone()
            if not row or row['revision'] != revision or db.execute('SELECT 1 FROM ecosystem_journal_imports WHERE local_id=?', (ident,)).fetchone():
                raise RequestValidationError('Entry changed, unavailable or previously imported; reload selection')
            record = _record({k: row[k] for k in ('title', 'note', 'category')})
            envelope = dict(kind=KIND, schema_version=1, sender=local_id, recipient=peer_id,
                            source_id=ident, revision=revision, record=record)
            envelope['tag'] = _tag(key, envelope)
            return dict(result, status='prepared', envelope=json.dumps(envelope, ensure_ascii=True, separators=(',', ':')))
        envelope = _parse(body['envelope'])
        tag = envelope.pop('tag')
        if (envelope['sender'] != peer_id or envelope['recipient'] != local_id
                or not hmac.compare_digest(tag, _tag(key, envelope))):
            raise RequestValidationError('Journal envelope authentication or device binding failed')
        ident, revision, record = (envelope[k] for k in ('source_id', 'revision', 'record'))
        duplicate = db.execute('SELECT 1 FROM ecosystem_journal_imports WHERE sender=? AND source_id=?', (peer_id, ident)).fetchone() is not None
        if action == 'preview':
            return dict(result, status='preview', record=record, sender=peer_id, source_id=ident,
                        revision=revision, already_imported=duplicate)
        if duplicate:
            raise RequestValidationError('Source entry already imported; no overwrite or revision merge')
        if db.execute('SELECT COUNT(*) FROM ecosystem_journal_imports').fetchone()[0] >= MAX_IMPORTS:
            raise RequestValidationError('Import history full; no entries changed')
        if db.execute('SELECT COUNT(*) FROM field_journal').fetchone()[0] >= journal.MAX_ENTRIES:
            raise RequestValidationError('Journal entry limit reached')
        timestamp = now_iso()
        values = journal.normalize(dict(record, tags=['peer-import']))
        local_entry = db.execute('''INSERT INTO field_journal(title,note,category,tags,created_at_utc,updated_at_utc,location)
            VALUES(?,?,?,?,?,?,NULL)''', (*values, timestamp, timestamp)).lastrowid
        db.execute('INSERT INTO ecosystem_journal_imports VALUES(?,?,?,?,?)', (peer_id, ident, revision, local_entry, timestamp))
        return dict(result, status='imported', local_id=local_entry)
