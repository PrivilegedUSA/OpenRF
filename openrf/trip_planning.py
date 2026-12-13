"""Private trip plans, operator check-ins and persistent local-only overdue notices."""
from datetime import datetime, timedelta, timezone
import logging
import threading

from . import automation_notifications as inbox
from .field_journal import positive, text
from .request_errors import RequestValidationError

LIMIT = 100
FIELDS = {'name', 'destination', 'route', 'contact', 'departure', 'expected_return', 'interval_minutes', 'grace_minutes'}
INTERVAL = 30


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS field_trip_plans (
        id INTEGER PRIMARY KEY AUTOINCREMENT, revision INTEGER NOT NULL DEFAULT 1,
        name TEXT NOT NULL, destination TEXT NOT NULL, route TEXT NOT NULL, contact TEXT NOT NULL,
        departure TEXT NOT NULL, expected_return TEXT NOT NULL, interval_minutes INTEGER NOT NULL,
        grace_minutes INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'draft',
        last_checkin TEXT, last_location TEXT, last_location_utc TEXT, next_checkin TEXT,
        checkin_notified TEXT, return_notified TEXT)''')


def stamp(value):
    return value.astimezone(timezone.utc).isoformat(timespec='seconds')


def parse(value):
    if not isinstance(value, str) or len(value) > 35:
        raise RequestValidationError('Use an ISO date/time with explicit UTC offset')
    try:
        result = datetime.fromisoformat(value)
        if result.tzinfo is None or result.utcoffset() is None or 'T' not in value:
            raise ValueError()
        result = result.astimezone(timezone.utc).replace(microsecond=0)
        if not 2000 <= result.year <= 2099:
            raise ValueError()
        return result
    except (ValueError, OverflowError):
        raise RequestValidationError('Invalid date/time; use 2000–2099 and an explicit UTC offset') from None


def current(now=None):
    return parse(stamp(now if now is not None else datetime.now(timezone.utc)))


def normalize(body):
    depart, end = parse(body['departure']), parse(body['expected_return'])
    interval, grace = body['interval_minutes'], body['grace_minutes']
    if not depart < end or end - depart > timedelta(days=365):
        raise RequestValidationError('Return must follow departure, within 365 days')
    if type(interval) is not int or not 1 <= interval <= 10080 or type(grace) is not int or not 0 <= grace <= 1440:
        raise RequestValidationError('Check-in interval 1–10080 minutes; grace 0–1440 minutes')
    return (text(body['name'], 'name', 80, True), text(body['destination'], 'destination', 160, True),
            text(body['route'], 'route', 1000), text(body['contact'], 'contact', 160),
            stamp(depart), stamp(end), interval, grace)


def due(row, now):
    if row['state'] != 'armed':
        return False, False
    grace = timedelta(minutes=row['grace_minutes'])
    return (row['next_checkin'] is not None and now >= parse(row['next_checkin']) + grace,
            now >= parse(row['expected_return']) + grace)


def _listing(db, now):
    plans = []
    for row in db.execute('SELECT * FROM field_trip_plans ORDER BY id DESC LIMIT ?', (LIMIT,)):
        item = dict(row)
        item['checkin_overdue'], item['return_overdue'] = due(row, now)
        item['checkin_notice_recorded'] = bool(row['checkin_notified'] and row['checkin_notified'] == row['next_checkin'])
        item['return_notice_recorded'] = bool(row['return_notified'] and row['return_notified'] == row['expected_return'])
        item.pop('checkin_notified'); item.pop('return_notified')
        plans.append(item)
    return {'plans': plans, 'limit': LIMIT, 'now_utc': stamp(now), 'delivery': 'local_inbox_only', 'interval_seconds': INTERVAL}


def listing(repo, *, now=None):
    with repo._connect() as db:
        return _listing(db, current(now))


def change(repo, body, *, now=None):
    now = current(now)
    if not isinstance(body, dict) or body.get('confirmed') is not True:
        raise RequestValidationError('Confirm trip changes')
    action = body.get('action')
    base = {'action', 'confirmed'}
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if action == 'create' and set(body) == base | FIELDS:
            if db.execute('SELECT count(*) FROM field_trip_plans').fetchone()[0] >= LIMIT:
                raise RequestValidationError('Trip plan limit reached')
            db.execute('''INSERT INTO field_trip_plans(name,destination,route,contact,departure,expected_return,interval_minutes,grace_minutes)
                        VALUES(?,?,?,?,?,?,?,?)''', normalize(body))
        elif action in ('update', 'arm', 'checkin', 'complete', 'cancel', 'delete'):
            keys = base | {'id', 'revision'} | (FIELDS if action == 'update' else {'location'} if action == 'checkin' else set())
            if set(body) != keys:
                raise RequestValidationError('Invalid trip action fields')
            ident, revision = positive(body['id'], 'id'), positive(body['revision'], 'revision')
            row = db.execute('SELECT * FROM field_trip_plans WHERE id=? AND revision=?', (ident, revision)).fetchone()
            if row is None:
                raise RequestValidationError('Trip changed or removed; refresh before retrying')
            state = row['state']
            if action == 'update' and state == 'draft':
                db.execute('''UPDATE field_trip_plans SET name=?,destination=?,route=?,contact=?,departure=?,expected_return=?,interval_minutes=?,grace_minutes=?,revision=revision+1 WHERE id=?''', (*normalize(body), ident))
            elif action == 'arm' and state == 'draft':
                if now >= parse(row['expected_return']):
                    raise RequestValidationError('Return time already passed; update draft before arming')
                first = parse(row['departure']) + timedelta(minutes=row['interval_minutes'])
                db.execute("UPDATE field_trip_plans SET state='armed',next_checkin=?,revision=revision+1 WHERE id=?",
                           (stamp(first) if first < parse(row['expected_return']) else None, ident))
            elif action == 'checkin' and state == 'armed':
                if now < parse(row['departure']):
                    raise RequestValidationError('Departure time has not arrived')
                location = text(body['location'], 'reported location', 240)
                if row['last_checkin'] and now < parse(row['last_checkin']):
                    raise RequestValidationError('Clock precedes last check-in; verify device time')
                next_due = now + timedelta(minutes=row['interval_minutes'])
                db.execute('''UPDATE field_trip_plans SET last_checkin=?,last_location=COALESCE(?,last_location),last_location_utc=COALESCE(?,last_location_utc),next_checkin=?,
                           checkin_notified=NULL,revision=revision+1 WHERE id=?''',
                           (stamp(now), location or None, stamp(now) if location else None, stamp(next_due) if next_due < parse(row['expected_return']) else None, ident))
            elif action in ('complete','cancel') and state == 'armed':
                db.execute('UPDATE field_trip_plans SET state=?,revision=revision+1 WHERE id=?',
                           ('completed' if action == 'complete' else 'cancelled', ident))
            elif action == 'delete' and state != 'armed':
                db.execute('DELETE FROM field_trip_plans WHERE id=?', (ident,))
            else:
                raise RequestValidationError('Action not allowed for this trip state')
        else:
            raise RequestValidationError('Invalid trip action')
        return _listing(db, now)


def check(repo, *, now=None):
    now = current(now)
    delivered = pending = 0
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        for row in db.execute("SELECT * FROM field_trip_plans WHERE state='armed' ORDER BY id"):
            for overdue, deadline, marker, title in zip(due(row, now), ('next_checkin', 'expected_return'),
                        ('checkin_notified', 'return_notified'), ('Trip check-in overdue', 'Trip return overdue')):
                if not overdue or row[marker] == row[deadline]:
                    continue
                if inbox.insert_trip_notice(db, title, f"Trip {row['id']} ({row['name']}): deadline {row[deadline]}, grace {row['grace_minutes']} min. Review locally; no external contact notified.", stamp(now)):
                    db.execute(f'UPDATE field_trip_plans SET {marker}=? WHERE id=?', (row[deadline], row['id']))
                    delivered += 1
                else:
                    pending += 1
    return {'delivered': delivered, 'pending': pending}


class TripMonitor:
    """Bounded local-only check loop. Explicit trip arming survives restarts."""
    def __init__(self, repo):
        self.repo = repo
        self.stop = threading.Event()
        self.error = False
        self.last_checked = None
        self.worker = threading.Thread(target=self.run, name='openrf-trip-monitor', daemon=True)
        self.worker.start()

    def run(self):
        while not self.stop.is_set():
            try:
                # Avoid write transactions when no trip has been armed.
                with self.repo._connect() as db:
                    armed = db.execute("SELECT 1 FROM field_trip_plans WHERE state='armed' LIMIT 1").fetchone()
                if armed:
                    check(self.repo)
                self.last_checked = stamp(datetime.now(timezone.utc))
                self.error = False
            except Exception as exc:
                self.error = True
                logging.warning('Trip monitor check failed (%s)', type(exc).__name__)
            self.stop.wait(INTERVAL)

    def status(self):
        return {'running': self.worker.is_alive() and not self.stop.is_set(), 'error': self.error, 'last_checked_utc': self.last_checked}

    def close(self):
        self.stop.set()
        self.worker.join(timeout=2)
        return not self.worker.is_alive()
