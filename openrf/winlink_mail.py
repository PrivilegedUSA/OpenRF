"""Private offline message preparation. Never executes Pat or contacts a gateway."""
import shutil
from .request_errors import RequestValidationError
from .storage import now_iso

LIMIT = 200
FIELDS = {'address', 'subject', 'message', 'gateway'}
STATES = {'draft', 'queued_not_sent', 'handed_off_unverified', 'received_operator_reported'}


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS winlink_mail (
        id INTEGER PRIMARY KEY AUTOINCREMENT, revision INTEGER NOT NULL,
        state TEXT NOT NULL CHECK(state IN ('draft','queued_not_sent','handed_off_unverified','received_operator_reported')),
        address TEXT NOT NULL, subject TEXT NOT NULL, message TEXT NOT NULL,
        gateway TEXT NOT NULL, created_at_utc TEXT NOT NULL, updated_at_utc TEXT NOT NULL)''')


def _listing(db):
    return {'kind': 'WINLINK_LOCAL_MAIL', 'limit': LIMIT,
            'pat_executable_found': bool(shutil.which('pat') or shutil.which('pat-winlink')),
            'gateway_verified': False, 'delivery_verified': False, 'transmission_enabled': False,
            'encrypted': False, 'items': [dict(row) for row in db.execute(
                'SELECT * FROM winlink_mail ORDER BY id DESC LIMIT ?', (LIMIT,))]}


def listing(repo):
    with repo._connect() as db:
        return _listing(db)


def _content(body):
    values = []
    for key, limit in [('address', 160), ('subject', 160), ('message', 8000), ('gateway', 160)]:
        value = body.get(key)
        if not isinstance(value, str):
            raise RequestValidationError('Invalid message field')
        value = value.replace('\r\n', '\n') if key == 'message' else value
        if any(ord(c) < 32 and not (key == 'message' and c in '\n\t') or ord(c) == 127 for c in value):
            raise RequestValidationError('Invalid control character')
        try:
            size = len(value.encode('utf-8'))
        except UnicodeError as exc:
            raise RequestValidationError('Invalid message encoding') from exc
        if size > limit or (key != 'gateway' and not value.strip()):
            raise RequestValidationError('Missing or oversized message field')
        values.append(value.strip() if key != 'message' else value)
    return values


def change(repo, body):
    if not isinstance(body, dict) or body.get('confirmed') is not True:
        raise RequestValidationError('Confirm private local unencrypted message storage')
    action = body.get('action')
    common = {'action', 'confirmed'}
    if action in ('create', 'record_incoming') and set(body) == common | FIELDS:
        values = _content(body)
        now = now_iso()
        with repo._lock, repo._connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT count(*) FROM winlink_mail').fetchone()[0] >= LIMIT:
                raise RequestValidationError('Local mailbox full; delete old records first')
            db.execute('INSERT INTO winlink_mail(revision,state,address,subject,message,gateway,created_at_utc,updated_at_utc) VALUES(1,?,?,?,?,?,?,?)',
                       ('draft' if action == 'create' else 'received_operator_reported', *values, now, now))
            return _listing(db)
    if action not in ('update', 'queue', 'unqueue', 'handoff', 'delete') or set(body) != common | {'id','revision'} | (FIELDS if action == 'update' else set()):
        raise RequestValidationError('Unsupported mailbox action')
    ident, revision = body['id'], body['revision']
    if any(type(v) is not int or not 1 <= v <= 2**63-1 for v in (ident, revision)):
        raise RequestValidationError('Invalid record identifier or revision')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT * FROM winlink_mail WHERE id=?', (ident,)).fetchone()
        if row is None or row['revision'] != revision:
            raise RequestValidationError('Record changed or missing; refresh mailbox')
        state = row['state']
        if action == 'delete':
            db.execute('DELETE FROM winlink_mail WHERE id=?', (ident,))
        elif action == 'update' and state in ('draft','received_operator_reported'):
            db.execute('UPDATE winlink_mail SET address=?,subject=?,message=?,gateway=?,revision=revision+1,updated_at_utc=? WHERE id=?',
                       (*_content(body), now_iso(), ident))
        else:
            transition = {('draft','queue'):'queued_not_sent', ('queued_not_sent','unqueue'):'draft',
                          ('queued_not_sent','handoff'):'handed_off_unverified'}.get((state,action))
            if not transition:
                raise RequestValidationError('Action not permitted for current local state')
            db.execute('UPDATE winlink_mail SET state=?,revision=revision+1,updated_at_utc=? WHERE id=?', (transition, now_iso(), ident))
        return _listing(db)
