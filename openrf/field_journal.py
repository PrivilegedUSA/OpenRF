"""Private local notes; no sensor collection, network access or markup rendering."""
import json
from .request_errors import RequestValidationError
from .storage import now_iso

CATEGORIES = ('General', 'Radio', 'Travel', 'Weather', 'Emergency', 'Equipment', 'Other')
PAGE_SIZE = 20
MAX_ENTRIES = 10000


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS field_journal (
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
        note TEXT NOT NULL, category TEXT NOT NULL, tags TEXT NOT NULL,
        created_at_utc TEXT NOT NULL, updated_at_utc TEXT NOT NULL,
        revision INTEGER NOT NULL DEFAULT 1 CHECK(revision >= 1))''')
    db.execute('CREATE INDEX IF NOT EXISTS idx_field_journal_category ON field_journal(category, id DESC)')


def text(value, name, limit, required=False):
    if not isinstance(value, str):
        raise RequestValidationError(f'{name} must be text')
    value = value.strip()
    if len(value) > limit or (required and not value) or '\x00' in value:
        raise RequestValidationError(f'Invalid {name} length or content')
    try:
        value.encode('utf-8')
    except UnicodeError:
        raise RequestValidationError(f'Invalid {name} encoding') from None
    return value


def positive(value, name):
    if type(value) is not int or not 1 <= value <= 2**53-1:
        raise RequestValidationError(f'Invalid {name}')
    return value


def normalize(body):
    if set(body) != {'title', 'note', 'category', 'tags'}:
        raise RequestValidationError('Expected title, note, category and tags')
    title = text(body['title'], 'title', 120, True)
    note = text(body['note'], 'note', 8000, True)
    category = text(body['category'], 'category', 32, True)
    if category not in CATEGORIES:
        raise RequestValidationError('Unknown journal category')
    if not isinstance(body['tags'], list) or len(body['tags']) > 12:
        raise RequestValidationError('Use at most 12 tags')
    tags = []
    seen = set()
    for raw in body['tags']:
        tag = text(raw, 'tag', 32, True)
        if ',' in tag:
            raise RequestValidationError('Tags cannot contain commas')
        if tag.casefold() not in seen:
            tags.append(tag)
            seen.add(tag.casefold())
    return title, note, category, json.dumps(tags, ensure_ascii=False)


def entry(row):
    result = dict(row)
    result['tags'] = json.loads(result['tags'])
    return result


def list_entries(repo, query='', category='', page=1):
    query = text(query, 'search', 120)
    if category and category not in CATEGORIES:
        raise RequestValidationError('Unknown journal category')
    if type(page) is not int or not 1 <= page <= MAX_ENTRIES // PAGE_SIZE:
        raise RequestValidationError('Invalid journal page')
    clauses, args = [], []
    if category:
        clauses.append('category=?')
        args.append(category)
    if query:
        clauses.append('instr(casefold(title || char(10) || note || char(10) || tag_text(tags)), ?) > 0')
        args.append(query.casefold())
    where = ' WHERE ' + ' AND '.join(clauses) if clauses else ''
    with repo._lock, repo._connect() as db:
        db.create_function('casefold', 1, str.casefold, deterministic=True)
        db.create_function('tag_text', 1, lambda value: '\n'.join(json.loads(value)), deterministic=True)
        db.execute('BEGIN')
        rows = db.execute('SELECT * FROM field_journal' + where + ' ORDER BY id DESC LIMIT ? OFFSET ?',
                          (*args, PAGE_SIZE + 1, (page-1)*PAGE_SIZE)).fetchall()
    return {'entries': [entry(row) for row in rows[:PAGE_SIZE]], 'page': page,
            'has_more': len(rows) > PAGE_SIZE, 'page_size': PAGE_SIZE}


def create(repo, body):
    values = normalize(body)
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT COUNT(*) FROM field_journal').fetchone()[0] >= MAX_ENTRIES:
            raise RequestValidationError('Journal entry limit reached (10,000)')
        timestamp = now_iso()
        ident = db.execute('''INSERT INTO field_journal(title,note,category,tags,created_at_utc,updated_at_utc)
                             VALUES(?,?,?,?,?,?)''', (*values, timestamp, timestamp)).lastrowid
        return entry(db.execute('SELECT * FROM field_journal WHERE id=?', (ident,)).fetchone())


def change(repo, body, *, delete=False):
    expected = {'id', 'revision'} if delete else {'id', 'revision', 'title', 'note', 'category', 'tags'}
    if set(body) != expected:
        raise RequestValidationError('Invalid journal change fields')
    ident = positive(body['id'], 'entry ID')
    revision = positive(body['revision'], 'revision')
    values = None if delete else normalize({k: v for k, v in body.items() if k not in ('id', 'revision')})
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        current = db.execute('SELECT revision FROM field_journal WHERE id=?', (ident,)).fetchone()
        if current is None:
            return 404, {'error': 'Journal entry not found'}
        if current['revision'] != revision:
            return 409, {'error': 'Entry changed. Reload before editing or deleting.'}
        if delete:
            db.execute('DELETE FROM field_journal WHERE id=?', (ident,))
            return 200, {'deleted': True}
        db.execute('''UPDATE field_journal SET title=?,note=?,category=?,tags=?,updated_at_utc=?,revision=revision+1
                      WHERE id=?''', (*values, now_iso(), ident))
        return 200, {'entry': entry(db.execute('SELECT * FROM field_journal WHERE id=?', (ident,)).fetchone())}
