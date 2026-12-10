"""Opt-in installation profile. An identifier is not an authentication credential."""
from uuid import uuid4

from . import __version__
from .request_errors import RequestValidationError
from .storage import now_iso

ROLES = ('field', 'base', 'relay', 'development')
CAPABILITIES = (
    ('local_profile', 'local_only'),
    ('manual_library_manifest_comparison', 'local_only'),
    ('manual_lxmf_satellite_draft_handoff', 'local_only'),
    ('manual_peer_cards', 'local_only'),
    ('manual_pair_key_text', 'local_only'),
    ('pocket_lxmf_address_handoff', 'local_only'),
    ('device_discovery', 'planned'),
    ('trusted_pairing', 'planned'),
    ('peer_transport', 'planned'),
    ('manual_journal_text_copy', 'local_only'),
    ('device_sync', 'planned'),
    ('manual_sensor_history_copy', 'local_only'),
    ('remote_sensor_ingestion', 'planned'),
    ('local_ecosystem_diagnostics', 'local_only'),
)


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS ecosystem_profile (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1),
        installation_id TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL, role TEXT NOT NULL,
        created_utc TEXT NOT NULL, updated_utc TEXT NOT NULL)''')


def _listing(db):
    row = db.execute('SELECT installation_id,name,role,created_utc,updated_utc FROM ecosystem_profile WHERE singleton=1').fetchone()
    return {'kind': 'OPENRF_LOCAL_DEVICE_PROFILE', 'schema_version': 1,
            'app_version': __version__, 'profile': dict(row) if row else None,
            'roles': list(ROLES), 'capabilities': [dict(id=k,state=v) for k,v in CAPABILITIES],
            'local_only': True, 'identity_verified': False, 'hardware_verified': False,
            'discovery_enabled': False, 'sharing_enabled': False, 'paired': False}


def listing(repo):
    with repo._connect() as db:
        return _listing(db)


def change(repo, body):
    if (not isinstance(body, dict) or set(body) != {'action','confirmed','name','role'}
            or body['confirmed'] is not True or body['action'] not in ('create','edit')):
        raise RequestValidationError('Confirm a local profile create or edit')
    name, role = body['name'], body['role']
    # Intentionally simple portable display names; no controls or bidi spoofing.
    if (not isinstance(name, str) or not 1 <= len(name) <= 48 or name != name.strip()
            or not name.isascii() or not all(c.isalnum() or c in ' -_' for c in name)
            or not any(c.isalnum() for c in name)):
        raise RequestValidationError('Use 1–48 ASCII letters, numbers, spaces, hyphens or underscores')
    if role not in ROLES:
        raise RequestValidationError('Choose a supported intended device role')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        exists = db.execute('SELECT 1 FROM ecosystem_profile WHERE singleton=1').fetchone() is not None
        now = now_iso()
        if body['action'] == 'create':
            if exists:
                raise RequestValidationError('Local profile already exists; refresh before editing')
            db.execute('INSERT INTO ecosystem_profile VALUES(1,?,?,?,?,?)', (str(uuid4()),name,role,now,now))
        else:
            if not exists:
                raise RequestValidationError('Create a local profile first')
            db.execute('UPDATE ecosystem_profile SET name=?,role=?,updated_utc=? WHERE singleton=1', (name,role,now))
        return _listing(db)
