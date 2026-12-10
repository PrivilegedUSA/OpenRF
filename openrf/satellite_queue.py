"""Bounded local satellite outbox. No transport, retry, or delivery claims."""
from .request_errors import RequestValidationError
from .satellite_text import PROFILE, prepare_outbound
from .storage import now_iso

LIMIT = 64


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS satellite_outbox (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        text TEXT NOT NULL, payload_bytes INTEGER NOT NULL CHECK(payload_bytes BETWEEN 1 AND 340),
        created_at_utc TEXT NOT NULL, canceled_at_utc TEXT)''')


def _listing(db):
    rows = [dict(row) for row in db.execute('SELECT * FROM satellite_outbox ORDER BY id DESC LIMIT ?', (LIMIT,))]
    for row in rows:
        row['state'] = 'queued_not_sent' if row['canceled_at_utc'] is None else 'canceled_not_sent'
        row['delivery_verified'] = False
    return {'kind': 'SATELLITE_LOCAL_OUTBOX', 'schema_version': 1, 'profile': PROFILE,
            'limit': LIMIT, 'live': False, 'performs_transmission': False,
            'contacts_provider': False, 'delivery_verified': False, 'encrypted': False,
            'messages': rows}


def listing(repo):
    with repo._connect() as db:
        return _listing(db)


def change(repo, body):
    if not isinstance(body, dict) or body.get('local_only_confirmed') is not True:
        raise RequestValidationError('Confirm local-only unencrypted draft changes')
    action = body.get('action')
    if action == 'queue' and set(body) == {'action', 'local_only_confirmed', 'text', 'profile'} and body['profile'] == PROFILE:
        payload_bytes = prepare_outbound(body['text'])['payload_bytes']
        with repo._lock, repo._connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT count(*) FROM satellite_outbox').fetchone()[0] >= LIMIT:
                raise RequestValidationError('Outbox full; cancel and delete old drafts first')
            db.execute('INSERT INTO satellite_outbox(text,payload_bytes,created_at_utc) VALUES(?,?,?)',
                       (body['text'], payload_bytes, now_iso()))
            return _listing(db)
    if action not in ('cancel', 'delete') or set(body) != {'action', 'local_only_confirmed', 'id'}:
        raise RequestValidationError('Unsupported local outbox action')
    ident = body['id']
    if type(ident) is not int or not 1 <= ident <= 2**63-1:
        raise RequestValidationError('Invalid draft ID')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT canceled_at_utc FROM satellite_outbox WHERE id=?', (ident,)).fetchone()
        if row is None:
            raise RequestValidationError('Draft not found')
        if action == 'cancel':
            if row['canceled_at_utc'] is None:
                db.execute('UPDATE satellite_outbox SET canceled_at_utc=? WHERE id=?', (now_iso(), ident))
        else:
            if row['canceled_at_utc'] is None:
                raise RequestValidationError('Cancel draft before deleting')
            db.execute('DELETE FROM satellite_outbox WHERE id=?', (ident,))
        return _listing(db)
