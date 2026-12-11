"""Private, operator-entered vehicle profiles; no vehicle identification or I/O."""
import unicodedata
from ..request_errors import RequestValidationError
from ..storage import now_iso

LIMIT = 64
FIELDS = {'name', 'year', 'make', 'model', 'notes'}


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS vehicle_garage (
        id INTEGER PRIMARY KEY AUTOINCREMENT, revision INTEGER NOT NULL DEFAULT 1,
        name TEXT NOT NULL, year INTEGER, make TEXT NOT NULL, model TEXT NOT NULL,
        notes TEXT NOT NULL, updated_at_utc TEXT NOT NULL)''')


def _listing(db):
    return dict(kind='OPENRF_VEHICLE_GARAGE', schema_version=1, limit=LIMIT,
                vehicle_identity_verified=False, profiles=[dict(r) for r in db.execute(
                    'SELECT * FROM vehicle_garage ORDER BY id DESC LIMIT ?', (LIMIT,))])


def listing(repo):
    with repo._connect() as db:
        return _listing(db)


def _text(value, limit, required=False):
    if not isinstance(value, str) or len(value) > limit or any(unicodedata.category(c).startswith('C') for c in value):
        raise RequestValidationError('Use bounded plain text without control characters.')
    value = value.strip()
    if required and not value:
        raise RequestValidationError('Enter a vehicle name.')
    return value


def change(repo, body):
    if not isinstance(body, dict) or body.get('confirm') is not True:
        raise RequestValidationError('Confirm the local garage change.')
    action = body.get('action')
    base = {'action', 'confirm'}
    identity = {'id', 'revision'}
    if action == 'create' and set(body) == base | FIELDS or action == 'update' and set(body) == base | FIELDS | identity:
        year = body['year']
        if year is not None and (type(year) is not int or not 1886 <= year <= 2100):
            raise RequestValidationError('Enter a model year between 1886 and 2100, or leave it blank.')
        values = (_text(body['name'], 80, True), year, _text(body['make'], 60), _text(body['model'], 60), _text(body['notes'], 240), now_iso())
    elif action != 'delete' or set(body) != base | identity:
        raise RequestValidationError('Invalid garage operation or fields.')
    if action != 'create':
        ident, revision = body['id'], body['revision']
        if any(type(v) is not int or not 1 <= v < 2**53-1 for v in (ident, revision)):
            raise RequestValidationError('Invalid profile identity or revision.')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if action == 'create':
            if db.execute('SELECT count(*) FROM vehicle_garage').fetchone()[0] >= LIMIT:
                raise RequestValidationError('Garage limit reached.')
            db.execute('INSERT INTO vehicle_garage(name,year,make,model,notes,updated_at_utc) VALUES(?,?,?,?,?,?)', values)
        elif action == 'update':
            result = db.execute('UPDATE vehicle_garage SET name=?,year=?,make=?,model=?,notes=?,updated_at_utc=?,revision=revision+1 WHERE id=? AND revision=?', (*values, ident, revision))
            if result.rowcount != 1:
                raise RequestValidationError('Vehicle changed or missing; refresh before retrying.')
        else:
            result = db.execute('DELETE FROM vehicle_garage WHERE id=? AND revision=?', (ident, revision))
            if result.rowcount != 1:
                raise RequestValidationError('Vehicle changed or missing; refresh before retrying.')
        return _listing(db)
