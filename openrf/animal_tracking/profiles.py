"""Private profiles and explicit, scoped, unverified collar assignments."""
import re
import unicodedata
import uuid
from ..request_errors import RequestValidationError
from ..storage import now_iso
from . import positions, telemetry, history, zones, direct_wifi

LIMIT = 128
ASSIGNMENT_LIMIT = 4096
FIELDS = {'name', 'species', 'notes', 'receiver_scope', 'collar_id'}


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS animal_profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT, revision INTEGER NOT NULL DEFAULT 1,
        name TEXT NOT NULL, species TEXT NOT NULL, notes TEXT NOT NULL,
        updated_at_utc TEXT NOT NULL)''')
    db.execute('''CREATE TABLE IF NOT EXISTS animal_collar_assignments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        animal_id INTEGER NOT NULL REFERENCES animal_profiles(id) ON DELETE CASCADE,
        receiver_scope TEXT NOT NULL, collar_id TEXT NOT NULL,
        assigned_at_utc TEXT NOT NULL, retired_at_utc TEXT)''')
    db.execute('''CREATE UNIQUE INDEX IF NOT EXISTS animal_active_collar
        ON animal_collar_assignments(receiver_scope, collar_id) WHERE retired_at_utc IS NULL''')
    db.execute('''CREATE UNIQUE INDEX IF NOT EXISTS animal_active_assignment
        ON animal_collar_assignments(animal_id) WHERE retired_at_utc IS NULL''')
    positions.init(db)
    telemetry.init(db)
    history.init(db)
    zones.init(db)
    direct_wifi.init(db)
    from . import exchange
    exchange.init(db)


def _listing(db):
    rows = db.execute('''SELECT p.*, a.id AS assignment_id, a.receiver_scope, a.collar_id,
        a.assigned_at_utc FROM animal_profiles p LEFT JOIN animal_collar_assignments a
        ON p.id=a.animal_id AND a.retired_at_utc IS NULL ORDER BY p.id DESC LIMIT ?''', (LIMIT,))
    return dict(kind='OPENRF_ANIMAL_PROFILES', schema_version=1, limit=LIMIT,
                collar_identity_verified=False, tracking_available=False, map_available=True, history_policy=history.policy(db),
                safe_zones=zones.listing(db),
                profiles=[dict(row, latest_position=positions.snapshot(db, row['assignment_id']),
                               latest_telemetry=telemetry.snapshot(db, row['assignment_id'])) for row in rows])


def listing(repo):
    with repo._connect() as db:
        db.execute('BEGIN')
        return _listing(db)


def _text(value, limit, required=False):
    if not isinstance(value, str) or len(value) > limit or any(unicodedata.category(c).startswith('C') for c in value):
        raise RequestValidationError('Use bounded plain text without control characters.')
    value = value.strip()
    if required and not value:
        raise RequestValidationError('Enter an animal name.')
    return value


def _assignment(body):
    scope, collar = body['receiver_scope'], body['collar_id']
    if scope == '' and collar == '':
        return None
    if not isinstance(scope, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}', scope):
        raise RequestValidationError('Enter a receiver scope label (letters, numbers, dot, dash or underscore).')
    if scope.lower() in direct_wifi.UUID_SCOPES:
        try:
            ident = uuid.UUID(collar) if isinstance(collar, str) else None
        except ValueError:
            ident = None
        if ident is None or not ident.int or str(ident) != collar:
            raise RequestValidationError('Enter the canonical nonzero direct collar UUID.')
        return scope.lower(), collar
    if not isinstance(collar, str) or not re.fullmatch(r'![0-9a-fA-F]{8}', collar) or int(collar[1:], 16) in (0, 0xffffffff):
        raise RequestValidationError('Enter a Meshtastic node ID such as !a1b2c3d4 (not a broadcast ID).')
    return scope.lower(), collar.lower()


def change(repo, body):
    if not isinstance(body, dict) or body.get('confirm') is not True:
        raise RequestValidationError('Confirm the authorized local profile change.')
    action = body.get('action')
    base, identity = {'action', 'confirm'}, {'id', 'revision'}
    if action == 'create' and set(body) == base | FIELDS or action == 'update' and set(body) == base | FIELDS | identity:
        stamp = now_iso()
        values = (_text(body['name'], 80, True), _text(body['species'], 60), _text(body['notes'], 500), stamp)
        assignment = _assignment(body)
    elif action != 'delete' or set(body) != base | identity:
        raise RequestValidationError('Invalid animal profile operation or fields.')
    if action != 'create':
        ident, revision = body['id'], body['revision']
        if any(type(v) is not int or not 1 <= v < 2**53-1 for v in (ident, revision)):
            raise RequestValidationError('Invalid animal identity or revision.')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if action == 'create':
            if db.execute('SELECT count(*) FROM animal_profiles').fetchone()[0] >= LIMIT:
                raise RequestValidationError('Animal profile limit reached.')
            ident = db.execute('INSERT INTO animal_profiles(name,species,notes,updated_at_utc) VALUES(?,?,?,?)', values).lastrowid
        elif action == 'update':
            result = db.execute('UPDATE animal_profiles SET name=?,species=?,notes=?,updated_at_utc=?,revision=revision+1 WHERE id=? AND revision=?', (*values, ident, revision))
            if result.rowcount != 1:
                raise RequestValidationError('Animal changed or missing; refresh before retrying.')
        else:
            result = db.execute('DELETE FROM animal_profiles WHERE id=? AND revision=?', (ident, revision))
            if result.rowcount != 1:
                raise RequestValidationError('Animal changed or missing; refresh before retrying.')
            return _listing(db)
        old = db.execute('SELECT receiver_scope,collar_id FROM animal_collar_assignments WHERE animal_id=? AND retired_at_utc IS NULL', (ident,)).fetchone()
        if (tuple(old) if old else None) != assignment:
            if assignment:
                if db.execute('SELECT 1 FROM animal_collar_assignments WHERE receiver_scope=? AND collar_id=? AND retired_at_utc IS NULL', assignment).fetchone():
                    raise RequestValidationError('This collar is already assigned in this receiver scope.')
                if assignment[0] in direct_wifi.UUID_SCOPES and db.execute('''SELECT 1 FROM animal_collar_assignments
                        WHERE receiver_scope IN (?,?) AND collar_id=? AND retired_at_utc IS NULL AND animal_id<>?''',
                        (*direct_wifi.UUID_SCOPES, assignment[1], ident)).fetchone():
                    raise RequestValidationError('This UUID is already assigned to another animal across direct and relay scopes.')
                if db.execute('SELECT count(*) FROM animal_collar_assignments').fetchone()[0] >= ASSIGNMENT_LIMIT:
                    raise RequestValidationError('Assignment history limit reached; no new assignment saved.')
            db.execute('DELETE FROM animal_latest_positions WHERE assignment_id IN (SELECT id FROM animal_collar_assignments WHERE animal_id=? AND retired_at_utc IS NULL)', (ident,))
            db.execute('DELETE FROM animal_latest_telemetry WHERE assignment_id IN (SELECT id FROM animal_collar_assignments WHERE animal_id=? AND retired_at_utc IS NULL)', (ident,))
            db.execute('DELETE FROM animal_direct_events WHERE assignment_id IN (SELECT id FROM animal_collar_assignments WHERE animal_id=? AND retired_at_utc IS NULL)', (ident,))
            db.execute('UPDATE animal_collar_assignments SET retired_at_utc=? WHERE animal_id=? AND retired_at_utc IS NULL', (stamp, ident))
            if assignment:
                db.execute('INSERT INTO animal_collar_assignments(animal_id,receiver_scope,collar_id,assigned_at_utc) VALUES(?,?,?,?)', (ident, *assignment, stamp))
        return _listing(db)
