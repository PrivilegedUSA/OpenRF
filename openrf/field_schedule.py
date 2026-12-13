"""Private offline calendar and bounded, persistent local-only reminders."""
from datetime import date, datetime, timedelta, timezone
import logging
import threading

from . import automation_notifications as inbox, supply_inventory
from .field_journal import positive, text
from .request_errors import RequestValidationError as Invalid
from .trip_planning import current, parse, stamp

LIMIT = 500
INTERVAL = 15
KINDS = ('event', 'task', 'alarm', 'birthday', 'anniversary', 'rotation', 'timer')
REPEATS = ('none', 'daily', 'weekly', 'yearly')
FIELDS = {'title', 'kind', 'start', 'repeat', 'notify'}


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS field_schedule (
        id INTEGER PRIMARY KEY AUTOINCREMENT, revision INTEGER NOT NULL DEFAULT 1,
        title TEXT NOT NULL, kind TEXT NOT NULL, start_utc TEXT NOT NULL,
        repeat TEXT NOT NULL, notify INTEGER NOT NULL, next_due TEXT,
        completed INTEGER NOT NULL DEFAULT 0, last_notice TEXT)''')
    db.execute('''CREATE TABLE IF NOT EXISTS field_schedule_settings (
        id INTEGER PRIMARY KEY CHECK(id=1), inventory_enabled INTEGER NOT NULL,
        inventory_checked TEXT)''')
    db.execute('INSERT OR IGNORE INTO field_schedule_settings VALUES(1,0,NULL)')


def next_after(start, repeat, now):
    """First occurrence strictly after now; missed intervals are coalesced."""
    if start > now:
        return start
    if repeat == 'none':
        return None
    if repeat in ('daily', 'weekly'):
        step = timedelta(days=1 if repeat == 'daily' else 7)
        result = start + (1 + (now - start) // step) * step
        return result if result.year <= 2099 else None
    for year in range(now.year, 2100):
        try:
            result = start.replace(year=year)
        except ValueError:  # Feb 29 occurs only in leap years.
            continue
        if result > now:
            return result
    return None


def _title(value):
    title = text(value, 'title', 80, True)
    if any(ord(c) < 32 or ord(c) == 127 for c in title):
        raise Invalid('Schedule titles must be single-line text')
    return title


def _normalize(body, now):
    title = _title(body['title'])
    kind, repeat, notify = body['kind'], body['repeat'], body['notify']
    if kind not in KINDS[:-1] or repeat not in REPEATS or type(notify) is not bool:
        raise Invalid('Invalid schedule kind, recurrence or notification choice')
    start = parse(body['start'])
    if kind == 'task' and repeat != 'none':
        raise Invalid('Tasks do not recur; use an event or rotation')
    if notify and start <= now and repeat == 'none':
        raise Invalid('New one-time reminders must be in the future')
    due = (start if start > now else next_after(start, repeat, now)) if notify else None
    return title, kind, stamp(start), repeat, int(notify), stamp(due) if due else None


def _listing(db, now):
    settings = dict(db.execute('SELECT inventory_enabled,inventory_checked FROM field_schedule_settings WHERE id=1').fetchone())
    return {'items': [dict(r) for r in db.execute('SELECT * FROM field_schedule ORDER BY start_utc,id LIMIT ?', (LIMIT,))],
            'now_utc': stamp(now), 'limit': LIMIT, 'settings': settings, 'delivery': 'local_inbox_only'}


def listing(repo, *, now=None):
    with repo._connect() as db:
        return _listing(db, current(now))


def change(repo, body, *, now=None):
    now = current(now)
    if not isinstance(body, dict) or body.get('confirmed') is not True:
        raise Invalid('Confirm schedule changes')
    action = body.get('action')
    base = {'action', 'confirmed'}
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if action in ('create', 'timer', 'import'):
            if action == 'create' and set(body) == base | FIELDS:
                values = [_normalize(body, now)]
            elif action == 'timer' and set(body) == base | {'title', 'seconds'}:
                seconds = body['seconds']
                if type(seconds) is not int or not 1 <= seconds <= 604800:
                    raise Invalid('Timer duration must be 1–604800 seconds')
                end = now + timedelta(seconds=seconds)
                if end.year > 2099:
                    raise Invalid('Timer exceeds supported date range')
                values = [(_title(body['title']), 'timer', stamp(end), 'none', 1, stamp(end))]
            elif action == 'import' and set(body) == base | {'items'}:
                if not isinstance(body['items'], list) or not 1 <= len(body['items']) <= 100:
                    raise Invalid('Import 1–100 events at a time')
                values = []
                for item in body['items']:
                    if not isinstance(item, dict) or set(item) != {'title','start','repeat'}:
                        raise Invalid('Invalid imported event')
                    values.append(_normalize({**item, 'kind':'event', 'notify':False}, now))
            else:
                raise Invalid('Invalid create fields')
            if db.execute('SELECT count(*) FROM field_schedule').fetchone()[0] + len(values) > LIMIT:
                raise Invalid('Schedule limit reached')
            db.executemany('INSERT INTO field_schedule(title,kind,start_utc,repeat,notify,next_due) VALUES(?,?,?,?,?,?)', values)
        elif action == 'inventory' and set(body) == base | {'enabled'} and type(body['enabled']) is bool:
            db.execute('UPDATE field_schedule_settings SET inventory_enabled=?,inventory_checked=NULL WHERE id=1', (int(body['enabled']),))
        elif action in ('update','delete','complete','disarm'):
            if set(body) != base | {'id','revision'} | (FIELDS if action == 'update' else set()):
                raise Invalid('Invalid schedule action fields')
            ident, revision = positive(body['id'], 'id'), positive(body['revision'], 'revision')
            row = db.execute('SELECT * FROM field_schedule WHERE id=? AND revision=?', (ident,revision)).fetchone()
            if row is None:
                raise Invalid('Schedule changed or removed; refresh before retrying')
            if action == 'delete':
                db.execute('DELETE FROM field_schedule WHERE id=?', (ident,))
            elif action == 'update' and row['kind'] != 'timer' and not row['completed']:
                db.execute('UPDATE field_schedule SET title=?,kind=?,start_utc=?,repeat=?,notify=?,next_due=?,last_notice=NULL,revision=revision+1 WHERE id=?', (*_normalize(body,now),ident))
            elif action == 'complete' and row['kind'] == 'task' and not row['completed']:
                db.execute('UPDATE field_schedule SET completed=1,next_due=NULL,revision=revision+1 WHERE id=?', (ident,))
            elif action == 'disarm' and row['next_due']:
                db.execute('UPDATE field_schedule SET notify=0,next_due=NULL,revision=revision+1 WHERE id=?', (ident,))
            else:
                raise Invalid('Action not allowed for this schedule entry')
        else:
            raise Invalid('Invalid schedule action')
        return _listing(db, now)


def check(repo, *, now=None):
    now = current(now)
    delivered = pending = 0
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        for row in db.execute('SELECT * FROM field_schedule WHERE next_due<=? ORDER BY next_due,id', (stamp(now),)):
            if not inbox.insert_schedule_notice(db, 'Local '+row['kind']+' reminder',
                    f"{row['title']} — scheduled {row['next_due']}. Device clock; delivery may be late. Missed recurring intervals coalesced.", stamp(now)):
                pending += 1
                break
            next_due = next_after(parse(row['start_utc']), row['repeat'], now)
            db.execute('UPDATE field_schedule SET next_due=?,last_notice=?,revision=revision+1 WHERE id=?',
                       (stamp(next_due) if next_due else None,row['next_due'],row['id']))
            delivered += 1
    return {'delivered':delivered,'pending':pending}


def check_inventory(repo, *, today=None):
    today = today or date.today()
    # Check opt-in and run the existing reminder transaction under the same
    # reentrant repository lock. Recheck authorization before any notices.
    with repo._lock:
        with repo._connect() as db:
            s = db.execute('SELECT * FROM field_schedule_settings WHERE id=1').fetchone()
            if not s['inventory_enabled'] or s['inventory_checked'] == today.isoformat():
                return None
        result = supply_inventory.change(repo, {'action':'check_reminders','confirmed':True}, today=today)['reminders']
        if not result['pending_inbox_full']:
            with repo._connect() as db:
                db.execute('UPDATE field_schedule_settings SET inventory_checked=? WHERE id=1', (today.isoformat(),))
        return result


class ScheduleMonitor:
    def __init__(self, repo):
        self.repo = repo
        self.stop = threading.Event()
        self.error = False
        self.last_checked = None
        self.worker = threading.Thread(target=self.run, name='openrf-field-schedule', daemon=True)
        self.worker.start()

    def run(self):
        ticks = 0
        while not self.stop.is_set():
            try:
                with self.repo._connect() as db:
                    due = db.execute('SELECT 1 FROM field_schedule WHERE next_due<=? LIMIT 1', (stamp(datetime.now(timezone.utc)),)).fetchone()
                if due:
                    check(self.repo)
                if ticks % 20 == 0:
                    check_inventory(self.repo)
                ticks += 1
                self.last_checked = stamp(datetime.now(timezone.utc))
                self.error = False
            except Exception as exc:
                self.error = True
                logging.warning('Field schedule check failed (%s)', type(exc).__name__)
            self.stop.wait(INTERVAL)

    def status(self):
        return {'running':self.worker.is_alive() and not self.stop.is_set(), 'error':self.error,
                'last_checked_utc':self.last_checked, 'interval_seconds':INTERVAL}

    def close(self):
        self.stop.set()
        self.worker.join(timeout=2)
        return not self.worker.is_alive()
