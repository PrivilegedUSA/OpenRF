"""Private, bounded inventory and explicit date-based local reminders."""
from datetime import date
import math

from . import automation_notifications as inbox
from .field_journal import positive, text
from .request_errors import RequestValidationError
from .storage import now_iso

LIMIT = 1000
CATEGORIES = ('Food', 'Water', 'Medical supplies', 'Batteries', 'Fuel', 'Equipment', 'Other')
FIELDS = {'name', 'category', 'quantity', 'unit', 'expiration', 'maintenance', 'notes'}


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS supply_inventory (
        id INTEGER PRIMARY KEY AUTOINCREMENT, revision INTEGER NOT NULL DEFAULT 1,
        name TEXT NOT NULL, category TEXT NOT NULL, quantity REAL NOT NULL,
        unit TEXT NOT NULL, expiration TEXT, maintenance TEXT, notes TEXT NOT NULL,
        expiration_notified TEXT, maintenance_notified TEXT, updated_at_utc TEXT NOT NULL)''')


def _date(value):
    if value is None or value == '':
        return None
    if not isinstance(value, str) or len(value) != 10:
        raise RequestValidationError('Use YYYY-MM-DD for dates')
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value:
            raise ValueError()
    except ValueError:
        raise RequestValidationError('Invalid calendar date') from None
    return value


def normalize(body):
    value = body['quantity']
    if type(value) not in (int, float) or not 0 <= value <= 1e9 or not math.isfinite(value):
        raise RequestValidationError('Quantity must be between zero and one billion')
    return (text(body['name'], 'name', 80, True), text(body['category'], 'category', 40, True),
            value, text(body['unit'], 'unit', 24, True), _date(body['expiration']),
            _date(body['maintenance']), text(body['notes'], 'notes', 500))


def _state(value, today):
    if value is None:
        return 'not_set'
    days = (date.fromisoformat(value) - today).days
    return 'overdue' if days < 0 else 'due_today' if days == 0 else 'upcoming' if days <= 7 else 'later'


def _listing(db, today):
    items = []
    for row in db.execute('SELECT * FROM supply_inventory ORDER BY id DESC LIMIT ?', (LIMIT,)):
        item = dict(row)
        for kind in ('expiration', 'maintenance'):
            item[kind + '_state'] = _state(item[kind], today)
            item.pop(kind + '_notified')
        items.append(item)
    return {'items': items, 'limit': LIMIT, 'categories': sorted(set(CATEGORIES) | {i['category'] for i in items}),
            'today': today.isoformat(), 'reminder_days': 7}


def listing(repo, *, today=None):
    with repo._connect() as db:
        return _listing(db, today or date.today())


def change(repo, body, *, today=None):
    today = today or date.today()
    if not isinstance(body, dict) or body.get('confirmed') is not True:
        raise RequestValidationError('Confirm inventory changes')
    action = body.get('action')
    keys = {'action', 'confirmed'}
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if action == 'create' and set(body) == keys | FIELDS:
            values = normalize(body)
            if db.execute('SELECT count(*) FROM supply_inventory').fetchone()[0] >= LIMIT:
                raise RequestValidationError('Inventory full')
            db.execute('''INSERT INTO supply_inventory(name,category,quantity,unit,expiration,maintenance,notes,updated_at_utc)
                VALUES(?,?,?,?,?,?,?,?)''', (*values, now_iso()))
        elif action in ('update', 'delete') and set(body) == keys | {'id', 'revision'} | (FIELDS if action == 'update' else set()):
            ident, revision = positive(body['id'], 'id'), positive(body['revision'], 'revision')
            if action == 'delete':
                result = db.execute('DELETE FROM supply_inventory WHERE id=? AND revision=?', (ident, revision))
            else:
                values = normalize(body)
                result = db.execute('''UPDATE supply_inventory SET name=?, category=?, quantity=?, unit=?,
                    expiration_notified=CASE WHEN expiration IS ? THEN expiration_notified ELSE NULL END,
                    maintenance_notified=CASE WHEN maintenance IS ? THEN maintenance_notified ELSE NULL END,
                    expiration=?, maintenance=?, notes=?, updated_at_utc=?, revision=revision+1
                    WHERE id=? AND revision=?''', (*values[:4], values[4], values[5], *values[4:], now_iso(), ident, revision))
            if result.rowcount != 1:
                raise RequestValidationError('Item changed or removed; refresh before editing')
        elif action == 'check_reminders' and set(body) == keys:
            delivered = pending = 0
            for row in db.execute('SELECT * FROM supply_inventory ORDER BY id'):
                for kind in ('expiration', 'maintenance'):
                    due = row[kind]
                    state = _state(due, today)
                    if state not in ('overdue', 'due_today', 'upcoming') or row[kind + '_notified'] == due:
                        continue
                    if inbox.insert_supply_notice(db, f'Supply {kind} reminder',
                           f"{row['name']} (item {row['id']}): {kind} date {due}. Review inventory; date status at check: {state}.", now_iso()):
                        # Column names come solely from the fixed tuple above.
                        db.execute(f'UPDATE supply_inventory SET {kind}_notified=? WHERE id=?', (due, row['id']))
                        delivered += 1
                    else:
                        pending += 1
            return {**_listing(db, today), 'reminders': {'delivered': delivered, 'pending_inbox_full': pending}}
        else:
            raise RequestValidationError('Invalid inventory action')
        return _listing(db, today)
