"""Manual ecosystem card exchange. Saved claims confer no trust or permissions."""
import json
from uuid import UUID

from .device_profile import ROLES
from .request_errors import RequestValidationError
from .storage import now_iso

MAX_PEERS = 32
CARD_KIND = 'OPENRF_DEVICE_CARD'


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS ecosystem_peers (
        installation_id TEXT PRIMARY KEY,
        name TEXT NOT NULL, role TEXT NOT NULL, saved_utc TEXT NOT NULL)''')


def _uuid(value):
    if not isinstance(value, str) or len(value) != 36:
        raise RequestValidationError('Invalid installation ID')
    try:
        parsed = UUID(value)
    except ValueError as exc:
        raise RequestValidationError('Invalid installation ID') from exc
    if parsed.version != 4 or str(parsed) != value:
        raise RequestValidationError('Use a canonical UUIDv4 installation ID')
    return value


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise RequestValidationError('Duplicate device card field')
        result[key] = value
    return result


def parse_card(text):
    if not isinstance(text, str) or not 1 <= len(text) <= 1024:
        raise RequestValidationError('Paste a device card of at most 1024 characters')
    try:
        card = json.loads(text, object_pairs_hook=_unique)
    except (ValueError, RecursionError) as exc:
        raise RequestValidationError('Invalid device card JSON') from exc
    if (not isinstance(card, dict) or set(card) != {'kind', 'schema_version', 'installation_id', 'name', 'role'}
            or card['kind'] != CARD_KIND or type(card['schema_version']) is not int or card['schema_version'] != 1):
        raise RequestValidationError('Unsupported device card format')
    _uuid(card['installation_id'])
    name = card['name']
    if (not isinstance(name, str) or not 1 <= len(name) <= 48 or name != name.strip()
            or not name.isascii() or not all(c.isalnum() or c in ' -_' for c in name)
            or not any(c.isalnum() for c in name) or card['role'] not in ROLES):
        raise RequestValidationError('Invalid device card name or role')
    return card


def _local(db):
    return db.execute('SELECT installation_id,name,role FROM ecosystem_profile WHERE singleton=1').fetchone()


def _listing(db):
    local = _local(db)
    card = json.dumps(dict(kind=CARD_KIND, schema_version=1, **dict(local)), separators=(',', ':')) if local else None
    peers = [dict(row, state='unverified', permissions=[]) for row in db.execute(
        'SELECT installation_id,name,role,saved_utc FROM ecosystem_peers ORDER BY saved_utc DESC,installation_id')]
    return dict(kind='OPENRF_LOCAL_PEER_REGISTRY', schema_version=1, local_card=card,
                peers=peers, capacity=MAX_PEERS, local_only=True, discovery_enabled=False,
                transport_enabled=False, trusted_pairing_enabled=False)


def listing(repo):
    with repo._connect() as db:
        return _listing(db)


def change(repo, body):
    if not isinstance(body, dict) or body.get('confirmed') is not True:
        raise RequestValidationError('Confirm the local peer operation')
    action = body.get('action')
    if action == 'enroll' and set(body) == {'action','confirmed','card'}:
        card = parse_card(body['card'])
        peer_id = card['installation_id']
    elif action == 'remove' and set(body) == {'action','confirmed','installation_id'}:
        peer_id = _uuid(body['installation_id'])
    else:
        raise RequestValidationError('Invalid peer operation')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        local = _local(db)
        if action == 'enroll':
            if local is None:
                raise RequestValidationError('Create a local device profile first')
            if peer_id == local['installation_id']:
                raise RequestValidationError('Cannot enroll this installation or a cloned ID')
            if db.execute('SELECT 1 FROM ecosystem_peers WHERE installation_id=?', (peer_id,)).fetchone():
                raise RequestValidationError('Peer ID already saved; remove it before replacing a claim')
            if db.execute('SELECT COUNT(*) FROM ecosystem_peers').fetchone()[0] >= MAX_PEERS:
                raise RequestValidationError('Peer registry full; remove an entry first')
            db.execute('INSERT INTO ecosystem_peers VALUES(?,?,?,?)', (peer_id, card['name'], card['role'], now_iso()))
        elif not db.execute('DELETE FROM ecosystem_peers WHERE installation_id=?', (peer_id,)).rowcount:
            raise RequestValidationError('Peer not found; refresh the registry')
        return _listing(db)
