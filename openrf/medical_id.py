"""Explicitly selected, local-only emergency card. Never reads the Vault."""
from html import escape
import json
import unicodedata

from .request_errors import RequestValidationError as Invalid

FIELDS = {
    'name': ('Name', 100), 'birth_year': ('Birth year / age (optional)', 40),
    'allergies': ('Allergies', 500), 'medications': ('Medications', 500),
    'conditions': ('Medical conditions', 500), 'contact': ('Emergency contacts', 500),
    'other': ('Other emergency information', 500),
}
PUBLIC_PATH = '/medical-id'


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS medical_id (
        id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL,
        enabled INTEGER NOT NULL CHECK(enabled IN (0,1)), fields TEXT NOT NULL)''')
    db.execute("INSERT OR IGNORE INTO medical_id VALUES(1,0,0,'{}')")


def _fields(values):
    if not isinstance(values, dict) or not set(values) <= FIELDS.keys():
        raise Invalid('Invalid Medical ID fields')
    result = {}
    for key, value in values.items():
        if not isinstance(value, str) or len(value) > FIELDS[key][1]:
            raise Invalid('Medical ID field is invalid or too long')
        if any(unicodedata.category(c) in ('Cc', 'Cf', 'Cs') and c != '\n' for c in value):
            raise Invalid('Medical ID contains unsupported control characters')
        if value.strip():
            result[key] = value.strip()
    return result


def _read(db):
    row = db.execute('SELECT revision,enabled,fields FROM medical_id WHERE id=1').fetchone()
    # Fail closed if the stored projection is damaged.
    fields = _fields(json.loads(row['fields']))
    if row['enabled'] not in (0, 1) or (row['enabled'] and not fields):
        raise Invalid('Invalid stored Medical ID')
    return {'revision': row['revision'], 'enabled': bool(row['enabled']), 'fields': fields}


def listing(repo):
    with repo._connect() as db:
        return _read(db)


def change(repo, body):
    if not isinstance(body, dict) or body.get('confirmed') is not True:
        raise Invalid('Confirm Medical ID changes')
    action = body.get('action')
    base = {'action', 'confirmed', 'revision'}
    if type(body.get('revision')) is not int:
        raise Invalid('Invalid Medical ID revision')
    if action == 'save' and set(body) == base | {'fields', 'enabled'}:
        fields = _fields(body['fields'])
        enabled = body['enabled']
        if type(enabled) is not bool or (enabled and not fields):
            raise Invalid('Select at least one field before enabling access')
    elif action in ('disable', 'delete') and set(body) == base:
        enabled = False
    else:
        raise Invalid('Invalid Medical ID action')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        current = _read(db)
        if current['revision'] != body['revision']:
            raise Invalid('Medical ID changed; refresh before editing')
        if action == 'disable':
            fields = current['fields']
        elif action == 'delete':
            fields = {}
        db.execute('UPDATE medical_id SET revision=revision+1,enabled=?,fields=? WHERE id=1',
                   (int(enabled), json.dumps(fields, ensure_ascii=False)))
        return _read(db)


def document(repo, *, public):
    """Inert escaped HTML only, no links, scripts, images or private metadata."""
    data = listing(repo)
    if not data['fields'] or (public and not data['enabled']):
        return None
    rows = ''.join(f'<dt>{escape(label)}</dt><dd>{escape(data["fields"][key])}</dd>'
                   for key, (label, _) in FIELDS.items() if key in data['fields'])
    return ('''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Emergency Medical ID</title>
<style>body{font:18px/1.5 system-ui,sans-serif;background:#fff;color:#171717;margin:16px}main{max-width:42rem;margin:auto}h1{font-size:1.6rem;color:#9a201f}dt{font-weight:bold;margin-top:12px}dd{margin:0;white-space:pre-wrap;overflow-wrap:anywhere}p{font-size:0.85em} @media print{body{font-size:10pt;margin:0}main{width:3.375in;max-width:100%;border:1px solid #444;padding:0.1in;box-sizing:border-box}h1{font-size:14pt}dt{margin-top:4px}dt,dd{break-inside:avoid} .screen{display:none}}</style></head>
<body><main><h1>Emergency Medical ID</h1><p>Voluntarily provided information; not medically verified. Confirm current information where possible.</p><dl>'''
            + rows + '''</dl><p class="screen">For a paper copy, use your browser's Print command. Long cards may need multiple pages. Printed copies are not automatically updated.</p></main></body></html>''').encode('utf-8')
