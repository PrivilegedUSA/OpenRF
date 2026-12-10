"""Local presentation preferences only; no hardware or command dispatch."""
import json

from .remote_profiles import LIMIT, TEMPLATES, _text
from .request_errors import RequestValidationError
from .storage import now_iso


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS remote_layouts (
        profile_id INTEGER PRIMARY KEY REFERENCES remote_profiles(id) ON DELETE CASCADE,
        profile_revision INTEGER NOT NULL, layout_revision INTEGER NOT NULL,
        buttons_json TEXT NOT NULL, updated_at_utc TEXT NOT NULL)''')


def defaults(key):
    return [{'action': action, 'label': action.replace('_', ' ').title(), 'visible': True}
            for action in TEMPLATES[key]]


def validate_buttons(buttons, key):
    allowed = TEMPLATES[key]
    if not isinstance(buttons, list) or len(buttons) != len(allowed):
        raise RequestValidationError('Include each template action exactly once.')
    seen = set()
    clean = []
    for item in buttons:
        if not isinstance(item, dict) or set(item) != {'action', 'label', 'visible'}:
            raise RequestValidationError('Layout accepts only action, label and visibility.')
        action = item['action']
        if not isinstance(action, str) or action not in allowed or action in seen or type(item['visible']) is not bool:
            raise RequestValidationError('Invalid or duplicate template action or visibility.')
        seen.add(action)
        clean.append({'action': action, 'label': _text(item['label'], 32, True), 'visible': item['visible']})
    return clean


def _listing(db):
    rows = []
    for r in db.execute('''SELECT p.id,p.name,p.driver_key,p.revision,
        l.layout_revision,l.buttons_json FROM remote_profiles p LEFT JOIN remote_layouts l
        ON l.profile_id=p.id AND l.profile_revision=p.revision ORDER BY p.id DESC LIMIT ?''', (LIMIT,)):
        key = r['driver_key']
        if key not in TEMPLATES:
            continue
        rows.append(dict(id=r['id'], name=r['name'], driver_key=key, revision=r['revision'],
                         layout_revision=r['layout_revision'] or 0,
                         buttons=validate_buttons(json.loads(r['buttons_json']), key)
                         if r['layout_revision'] else defaults(key)))
    return dict(kind='OPENRF_REMOTE_LAYOUTS', schema_version=1, performs_transmission=False,
                control_authorized=False, profiles=rows)


def listing(repo):
    with repo._connect() as db:
        return _listing(db)


def change(repo, body):
    if (not isinstance(body, dict) or body.get('confirm') is not True or
            body.get('action') not in ('save', 'reset')):
        raise RequestValidationError('Confirm a local-only layout save or reset.')
    fields = {'action', 'confirm', 'id', 'revision', 'layout_revision'}
    if set(body) != (fields | {'buttons'} if body['action'] == 'save' else fields):
        raise RequestValidationError('Invalid layout fields.')
    ident, rev, layout_rev = (body[k] for k in ('id', 'revision', 'layout_revision'))
    if any(type(v) is not int or not low <= v < 2**53-1
           for v, low in ((ident, 1), (rev, 1), (layout_rev, 0))):
        raise RequestValidationError('Invalid layout identity or revision.')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        profile = db.execute('SELECT driver_key,revision FROM remote_profiles WHERE id=?', (ident,)).fetchone()
        if not profile or profile['revision'] != rev or profile['driver_key'] not in TEMPLATES:
            raise RequestValidationError('Profile changed or missing; refresh layouts.')
        row = db.execute('SELECT profile_revision,layout_revision FROM remote_layouts WHERE profile_id=?', (ident,)).fetchone()
        current = row['layout_revision'] if row and row['profile_revision'] == rev else 0
        if current != layout_rev:
            raise RequestValidationError('Layout changed; refresh and review before retrying.')
        key = profile['driver_key']
        buttons = validate_buttons(body['buttons'], key) if body['action'] == 'save' else defaults(key)
        db.execute('''INSERT INTO remote_layouts(profile_id,profile_revision,layout_revision,buttons_json,updated_at_utc)
            VALUES(?,?,?,?,?) ON CONFLICT(profile_id) DO UPDATE SET profile_revision=excluded.profile_revision,
            layout_revision=excluded.layout_revision,buttons_json=excluded.buttons_json,updated_at_utc=excluded.updated_at_utc''',
                   (ident, rev, current+1, json.dumps(buttons, ensure_ascii=False), now_iso()))
        return _listing(db)
