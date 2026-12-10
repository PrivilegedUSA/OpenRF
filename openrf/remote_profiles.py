"""Private remote profile planning registry. No I/O to equipment or execution."""
from types import MappingProxyType
import unicodedata

from .drivers.expansion import DRIVERS
from .request_errors import RequestValidationError
from .storage import now_iso

LIMIT = 64
# Semantic intent identifiers only: never wire commands, addresses or driver imports.
TEMPLATES = MappingProxyType({
    'ir_remote': ('power', 'volume_up', 'volume_down', 'mute', 'input'),
    'subghz_remote': ('activate', 'deactivate'),
    'garage_gate': ('open', 'close', 'stop'),
    'local_wireless_control': ('on', 'off', 'status'),
    'external_controller': ('on', 'off', 'status'),
    'smart_home': ('on', 'off', 'status'),
})
LABELS = MappingProxyType({**{d.key: d.title for d in DRIVERS if d.key in TEMPLATES},
                          'smart_home': 'Smart home integration'})


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS remote_profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, driver_key TEXT NOT NULL, notes TEXT NOT NULL,
        revision INTEGER NOT NULL DEFAULT 1,
        created_at_utc TEXT NOT NULL, updated_at_utc TEXT NOT NULL)''')


def _listing(db):
    rows = [dict(row) for row in db.execute('SELECT * FROM remote_profiles ORDER BY id DESC LIMIT ?', (LIMIT,))]
    for row in rows:
        row.update(state='unpaired_plan', hardware_verified=False, control_authorized=False,
                   planned_actions=list(TEMPLATES.get(row['driver_key'], ())))
    return {'kind': 'OPENRF_REMOTE_PROFILES', 'schema_version': 1, 'limit': LIMIT,
            'control_authorized': False, 'performs_transmission': False, 'encrypted': False,
            'templates': [{'key': key, 'title': LABELS[key], 'planned_actions': list(actions),
                           'state': 'not_implemented'} for key, actions in TEMPLATES.items()],
            'profiles': rows}


def listing(repo):
    with repo._connect() as db:
        return _listing(db)


def _text(value, limit, required=False):
    if not isinstance(value, str) or len(value) > limit or any(unicodedata.category(c).startswith('C') for c in value):
        raise RequestValidationError('Invalid profile text; use plain text without control characters.')
    value = value.strip()
    if required and not value:
        raise RequestValidationError('Enter a profile name.')
    return value


def change(repo, body):
    if not isinstance(body, dict) or body.get('confirm') is not True:
        raise RequestValidationError('Confirm authorized equipment and local-only profile changes.')
    action = body.get('action')
    base = {'action', 'confirm'}
    fields = {'name', 'driver_key', 'notes'}
    identity = {'id', 'revision'}
    if ((action == 'create' and set(body) == base | fields) or
            (action == 'update' and set(body) == base | fields | identity)):
        name = _text(body['name'], 80, True)
        notes = _text(body['notes'], 240)
        key = body['driver_key']
        if not isinstance(key, str) or key not in TEMPLATES:
            raise RequestValidationError('Select a built-in remote template.')
    elif action != 'delete' or set(body) != base | identity:
        raise RequestValidationError('Unsupported profile action; execution is not implemented.')
    if action != 'create':
        ident, revision = body['id'], body['revision']
        if any(type(v) is not int or not 1 <= v <= 2**53-1 for v in (ident, revision)):
            raise RequestValidationError('Invalid profile identity or revision.')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if action == 'create':
            if db.execute('SELECT count(*) FROM remote_profiles').fetchone()[0] >= LIMIT:
                raise RequestValidationError('Profile limit reached; delete an unused profile first.')
            stamp = now_iso()
            db.execute('INSERT INTO remote_profiles(name,driver_key,notes,created_at_utc,updated_at_utc) VALUES(?,?,?,?,?)',
                       (name, key, notes, stamp, stamp))
        elif action == 'update':
            result = db.execute('UPDATE remote_profiles SET name=?,driver_key=?,notes=?,revision=revision+1,updated_at_utc=? WHERE id=? AND revision=?',
                                (name, key, notes, now_iso(), ident, revision))
            if result.rowcount != 1:
                raise RequestValidationError('Profile changed or missing; refresh and review before retrying.')
            db.execute('DELETE FROM remote_layouts WHERE profile_id=?', (ident,))
            db.execute('DELETE FROM ir_bindings WHERE profile_id=?', (ident,))
            db.execute('DELETE FROM subghz_enrollments WHERE profile_id=?', (ident,))
        else:
            result = db.execute('DELETE FROM remote_profiles WHERE id=? AND revision=?', (ident, revision))
            if result.rowcount != 1:
                raise RequestValidationError('Profile changed or missing; refresh and review before retrying.')
        return _listing(db)
