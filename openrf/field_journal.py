"""Private local notes and explicitly attached location snapshots."""
import base64
import hashlib
import hmac
import json
from datetime import datetime, timezone
from .request_errors import RequestValidationError
from .storage import now_iso

CATEGORIES = ('General', 'Radio', 'Travel', 'Weather', 'Emergency', 'Equipment', 'Other')
PAGE_SIZE = 20
MAX_ENTRIES = 10000
SORT_ORDERS = {
    'newest': 'id DESC',
    'oldest': 'id ASC',
    'updated': 'updated_at_utc DESC, id DESC',
    'title_asc': 'casefold(title) ASC, id DESC',
    'title_desc': 'casefold(title) DESC, id DESC',
}


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS field_journal (
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
        note TEXT NOT NULL, category TEXT NOT NULL, tags TEXT NOT NULL,
        created_at_utc TEXT NOT NULL, updated_at_utc TEXT NOT NULL,
        revision INTEGER NOT NULL DEFAULT 1 CHECK(revision >= 1), location TEXT)''')
    if 'location' not in {row['name'] for row in db.execute('PRAGMA table_info(field_journal)')}:
        db.execute('ALTER TABLE field_journal ADD COLUMN location TEXT')
    db.execute('CREATE INDEX IF NOT EXISTS idx_field_journal_category ON field_journal(category, id DESC)')
    db.execute('''CREATE TABLE IF NOT EXISTS field_journal_media (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        entry_id INTEGER NOT NULL REFERENCES field_journal(id) ON DELETE CASCADE,
        name TEXT NOT NULL, mime TEXT NOT NULL, size INTEGER NOT NULL CHECK(size > 0),
        created_at_utc TEXT NOT NULL, data BLOB NOT NULL CHECK(length(data)=size))''')
    db.execute('CREATE INDEX IF NOT EXISTS idx_field_journal_media_entry ON field_journal_media(entry_id,id)')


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


# An in-memory per-server key attests only that this app received a fresh
# local gpsd report, not that the receiver or coordinates are independently trusted.
def _coordinate(value, name, minimum, maximum):
    if type(value) not in (int, float) or not minimum <= value <= maximum:
        raise RequestValidationError(f'Invalid {name}')
    return float(value)


def _signature(payload, key):
    return hmac.new(key, b'openrf-journal-location-v1\0' + payload, hashlib.sha256).hexdigest()


def gps_capture(report, key, *, now=None):
    """Issue an unsaved snapshot only for a fresh report with known accuracy."""
    if report.get('status') != 'fix' or report.get('source') != 'gpsd':
        return None
    try:
        captured = now or datetime.now(timezone.utc)
        fix = datetime.fromisoformat(report['utc_timestamp'].replace('Z', '+00:00'))
        age = (captured - fix).total_seconds()
        if not -3 <= age <= 15:
            return None
        location = {
            'source': 'gpsd',
            'latitude': _coordinate(report['latitude'], 'latitude', -90, 90),
            'longitude': _coordinate(report['longitude'], 'longitude', -180, 180),
            'accuracy_m': _coordinate(report['accuracy_m'], 'accuracy', 0, 150000),
            'source_device': text(report['source_device'], 'receiver', 160, True),
            'fix_at_utc': fix.astimezone(timezone.utc).isoformat(),
            'captured_at_utc': captured.astimezone(timezone.utc).isoformat(),
            'fix_age_s': round(max(0, age), 3),
        }
    except (RequestValidationError, KeyError, ValueError, TypeError, AttributeError, OverflowError):
        return None
    raw = json.dumps(location, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode('ascii')
    token = base64.urlsafe_b64encode(raw).decode('ascii') + '.' + _signature(raw, key)
    return {'snapshot': location, 'token': token}


def normalize_location(value, key):
    if value is None:
        return None
    if not isinstance(value, dict):
        raise RequestValidationError('Invalid journal location')
    if value.get('source') == 'manual' and set(value) == {'source', 'latitude', 'longitude'}:
        location = {'source': 'manual',
                    'latitude': _coordinate(value['latitude'], 'latitude', -90, 90),
                    'longitude': _coordinate(value['longitude'], 'longitude', -180, 180),
                    'accuracy_m': None, 'source_device': None, 'fix_at_utc': None,
                    'fix_age_s': None, 'captured_at_utc': now_iso()}
    elif value.get('source') == 'gpsd' and set(value) == {'source', 'token'}:
        token = value['token']
        if key is None or not isinstance(token, str) or len(token) > 4096 or not token.isascii():
            raise RequestValidationError('Read local GPS again to attach a verified snapshot')
        try:
            payload, proof = token.split('.')
            raw = base64.b64decode(payload, altchars=b'-_', validate=True)
            valid = hmac.compare_digest(proof, _signature(raw, key))
        except (ValueError, TypeError):
            valid = False
        if not valid:
            raise RequestValidationError('GPS snapshot changed or server restarted; read local GPS again')
        location = json.loads(raw)
    else:
        raise RequestValidationError('Invalid journal location fields')
    return json.dumps(location, ensure_ascii=True, allow_nan=False)


def entry(row):
    result = dict(row)
    result['tags'] = json.loads(result['tags'])
    result['location'] = json.loads(result['location']) if result['location'] is not None else None
    return result


def _filters(query='', category='', sort='newest', tag='', located='', media='', linked=''):
    query = text(query, 'search', 120)
    tag = text(tag, 'tag filter', 32)
    if not isinstance(sort, str) or sort not in SORT_ORDERS:
        raise RequestValidationError('Unknown journal sort order')
    if category and category not in CATEGORIES:
        raise RequestValidationError('Unknown journal category')
    clauses, args = [], []
    if category:
        clauses.append('category=?')
        args.append(category)
    if tag:
        clauses.append('has_tag(tags, ?) = 1')
        args.append(tag.casefold())
    if query:
        clauses.append('instr(casefold(title || char(10) || note || char(10) || tag_text(tags)), ?) > 0')
        args.append(query.casefold())
    for value, expression in ((located, 'location IS NOT NULL'),
                              (media, 'EXISTS (SELECT 1 FROM field_journal_media m WHERE m.entry_id=field_journal.id)'),
                              (linked, 'EXISTS (SELECT 1 FROM field_journal_links l WHERE l.entry_id=field_journal.id)')):
        if value not in ('', 'yes', 'no'):
            raise RequestValidationError('Invalid journal presence filter')
        if value:
            clauses.append(expression if value == 'yes' else 'NOT (' + expression + ')')
    return (' WHERE ' + ' AND '.join(clauses) if clauses else ''), args


def _filter_functions(db):
    db.create_function('casefold', 1, str.casefold, deterministic=True)
    db.create_function('tag_text', 1, lambda value: '\n'.join(json.loads(value)), deterministic=True)
    db.create_function('has_tag', 2, lambda value, target: int(any(t.casefold() == target for t in json.loads(value))), deterministic=True)


def list_entries(repo, query='', category='', page=1, sort='newest', tag='', located='', media='', linked=''):
    if type(page) is not int or not 1 <= page <= MAX_ENTRIES // PAGE_SIZE:
        raise RequestValidationError('Invalid journal page')
    where, args = _filters(query, category, sort, tag, located, media, linked)
    with repo._lock, repo._connect() as db:
        _filter_functions(db)
        db.execute('BEGIN')
        rows = db.execute('SELECT * FROM field_journal' + where + ' ORDER BY ' + SORT_ORDERS[sort] + ' LIMIT ? OFFSET ?',
                          (*args, PAGE_SIZE + 1, (page-1)*PAGE_SIZE)).fetchall()
    return {'entries': [entry(row) for row in rows[:PAGE_SIZE]], 'page': page,
            'has_more': len(rows) > PAGE_SIZE, 'page_size': PAGE_SIZE}


def create(repo, body, *, capture_key=None):
    values = normalize({k: v for k, v in body.items() if k != 'location'})
    location = normalize_location(body.get('location'), capture_key)
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT COUNT(*) FROM field_journal').fetchone()[0] >= MAX_ENTRIES:
            raise RequestValidationError('Journal entry limit reached (10,000)')
        timestamp = now_iso()
        ident = db.execute('''INSERT INTO field_journal(title,note,category,tags,created_at_utc,updated_at_utc,location)
                             VALUES(?,?,?,?,?,?,?)''', (*values, timestamp, timestamp, location)).lastrowid
        return entry(db.execute('SELECT * FROM field_journal WHERE id=?', (ident,)).fetchone())


def change(repo, body, *, delete=False, capture_key=None):
    expected = {'id', 'revision'} if delete else {'id', 'revision', 'title', 'note', 'category', 'tags'}
    if set(body) != expected and (delete or set(body) != expected | {'location'}):
        raise RequestValidationError('Invalid journal change fields')
    ident = positive(body['id'], 'entry ID')
    revision = positive(body['revision'], 'revision')
    values = None if delete else normalize({k: v for k, v in body.items() if k not in ('id', 'revision', 'location')})
    location = normalize_location(body['location'], capture_key) if not delete and 'location' in body else None
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        current = db.execute('SELECT revision,location FROM field_journal WHERE id=?', (ident,)).fetchone()
        if current is None:
            return 404, {'error': 'Journal entry not found'}
        if current['revision'] != revision:
            return 409, {'error': 'Entry changed. Reload before editing or deleting.'}
        if delete:
            db.execute('DELETE FROM field_journal WHERE id=?', (ident,))
            return 200, {'deleted': True}
        db.execute('''UPDATE field_journal SET title=?,note=?,category=?,tags=?,updated_at_utc=?,location=?,revision=revision+1
                      WHERE id=?''', (*values, now_iso(), location if 'location' in body else current['location'], ident))
        return 200, {'entry': entry(db.execute('SELECT * FROM field_journal WHERE id=?', (ident,)).fetchone())}


# Bound decoded bytes as well as JSON wire size. BLOBs share the journal's
# transaction and foreign-key lifecycle; they are not filesystem paths.
MAX_MEDIA_BYTES = 4 * 1024 * 1024
MAX_MEDIA_TOTAL = 32 * 1024 * 1024
MAX_MEDIA_PER_ENTRY = 8
MEDIA_TYPES = {
    'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp',
    'audio/wav': 'wav', 'audio/ogg': 'ogg', 'audio/webm': 'webm',
}
_MEDIA_COLUMNS = 'id,entry_id,name,mime,size,created_at_utc'


def _media_signature(mime, raw):
    # Container signatures are a cheap format gate, not decoder validation.
    if mime == 'image/jpeg':
        return raw.startswith(b'\xff\xd8\xff') and raw.endswith(b'\xff\xd9')
    if mime == 'image/png':
        return raw.startswith(b'\x89PNG\r\n\x1a\n') and raw.endswith(b'IEND\xaeB`\x82')
    if mime == 'image/webp':
        return raw[:4] == b'RIFF' and raw[8:12] == b'WEBP' and len(raw) >= 20
    if mime == 'audio/wav':
        return raw[:4] == b'RIFF' and raw[8:12] == b'WAVE' and len(raw) >= 44
    if mime == 'audio/ogg':
        return raw.startswith(b'OggS') and (b'OpusHead' in raw[:512] or b'\x01vorbis' in raw[:512])
    if mime == 'audio/webm':
        return raw.startswith(b'\x1a\x45\xdf\xa3') and b'webm' in raw[:128] and (b'A_OPUS' in raw[:65536] or b'A_VORBIS' in raw[:65536])
    return False


def _media_current(db, ident, revision=None):
    current = db.execute('SELECT revision FROM field_journal WHERE id=?', (ident,)).fetchone()
    if current is None:
        return 404, {'error': 'Journal entry not found'}
    if revision is not None and current['revision'] != revision:
        return 409, {'error': 'Entry changed. Reload before editing attachments.'}
    return None


def media_list(repo, ident):
    ident = positive(ident, 'entry ID')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN')
        failure = _media_current(db, ident)
        if failure:
            return failure
        rows = db.execute('SELECT '+_MEDIA_COLUMNS+' FROM field_journal_media WHERE entry_id=? ORDER BY id DESC', (ident,)).fetchall()
        total = db.execute('SELECT COALESCE(SUM(size),0) FROM field_journal_media').fetchone()[0]
        revision = db.execute('SELECT revision FROM field_journal WHERE id=?', (ident,)).fetchone()[0]
        return 200, {'attachments': [dict(row) for row in rows], 'revision': revision,
                     'used_bytes': total, 'limit_bytes': MAX_MEDIA_TOTAL}


def media_add(repo, body):
    if set(body) != {'id','revision','name','mime','data'}:
        raise RequestValidationError('Invalid attachment fields')
    ident, revision = positive(body['id'], 'entry ID'), positive(body['revision'], 'revision')
    name = text(body['name'], 'attachment name', 120, True)
    if any(ord(c) < 32 or ord(c) == 127 for c in name) or '/' in name or '\\' in name:
        raise RequestValidationError('Invalid attachment name')
    mime = body['mime']
    if not isinstance(mime, str) or mime not in MEDIA_TYPES:
        raise RequestValidationError('Unsupported photo or audio format')
    encoded = body['data']
    if not isinstance(encoded, str) or len(encoded) > 4*((MAX_MEDIA_BYTES+2)//3):
        raise RequestValidationError('Attachment exceeds 4 MiB')
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError):
        raise RequestValidationError('Invalid attachment encoding') from None
    if not 0 < len(raw) <= MAX_MEDIA_BYTES or not _media_signature(mime, raw):
        raise RequestValidationError('Invalid or unsupported attachment data (4 MiB maximum)')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        failure = _media_current(db, ident, revision)
        if failure:
            return failure
        count = db.execute('SELECT COUNT(*) FROM field_journal_media WHERE entry_id=?', (ident,)).fetchone()[0]
        total = db.execute('SELECT COALESCE(SUM(size),0) FROM field_journal_media').fetchone()[0]
        if count >= MAX_MEDIA_PER_ENTRY or total + len(raw) > MAX_MEDIA_TOTAL:
            raise RequestValidationError('Journal attachment storage limit reached')
        timestamp = now_iso()
        media_id = db.execute('INSERT INTO field_journal_media(entry_id,name,mime,size,created_at_utc,data) VALUES(?,?,?,?,?,?)',
                              (ident,name,mime,len(raw),timestamp,raw)).lastrowid
        db.execute('UPDATE field_journal SET revision=revision+1,updated_at_utc=? WHERE id=?', (timestamp,ident))
        return 201, {'attachment': dict(db.execute('SELECT '+_MEDIA_COLUMNS+' FROM field_journal_media WHERE id=?', (media_id,)).fetchone()), 'revision':revision+1}


def media_read(repo, ident, media_id):
    ident, media_id = positive(ident, 'entry ID'), positive(media_id, 'attachment ID')
    with repo._lock, repo._connect() as db:
        row = db.execute('SELECT mime,data FROM field_journal_media WHERE entry_id=? AND id=?', (ident,media_id)).fetchone()
        return (row['mime'], row['data']) if row is not None else None


def media_remove(repo, body):
    if set(body) != {'id','revision','attachment_id'}:
        raise RequestValidationError('Invalid attachment removal fields')
    ident, revision, media_id = (positive(body[k], k) for k in ('id','revision','attachment_id'))
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        failure = _media_current(db, ident, revision)
        if failure:
            return failure
        if not db.execute('DELETE FROM field_journal_media WHERE entry_id=? AND id=?', (ident,media_id)).rowcount:
            return 404, {'error':'Journal attachment not found'}
        db.execute('UPDATE field_journal SET revision=revision+1,updated_at_utc=? WHERE id=?', (now_iso(),ident))
        return 200, {'deleted':True,'revision':revision+1}
