"""Bounded private in-app notification inbox. Includes authorized scheduled storage warnings."""
from datetime import datetime, timezone

from .automation import _id, _text
from .request_errors import RequestValidationError

LIMIT = 128
SEVERITIES = ('info', 'warning', 'critical')


def _create(db):
    db.execute('''CREATE TABLE IF NOT EXISTS automation_notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source TEXT NOT NULL CHECK(source IN ('operator','rule_test','scheduled_storage','animal_monitor','supply_inventory','trip_plan','weather_same','field_schedule')),
        severity TEXT NOT NULL CHECK(severity IN ('info','warning','critical')),
        title TEXT NOT NULL, message TEXT NOT NULL,
        rule_id INTEGER, created_at_utc TEXT NOT NULL,
        acknowledged_at_utc TEXT)''')


def init(db):
    # Upgrade the old source CHECK atomically, retaining IDs and AUTOINCREMENT
    # high-water mark even if the most recently issued notice was deleted.
    db.execute('SAVEPOINT notification_source_upgrade')
    try:
        old = db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='automation_notifications'").fetchone()
        if old is not None and "'field_schedule'" not in old[0]:
            sequence = db.execute("SELECT seq FROM sqlite_sequence WHERE name='automation_notifications'").fetchone()
            db.execute('ALTER TABLE automation_notifications RENAME TO automation_notifications_previous')
            _create(db)
            db.execute('INSERT INTO automation_notifications SELECT * FROM automation_notifications_previous')
            if sequence is not None:
                db.execute("DELETE FROM sqlite_sequence WHERE name='automation_notifications'")
                db.execute("INSERT INTO sqlite_sequence(name,seq) VALUES('automation_notifications',?)", (sequence[0],))
            db.execute('DROP TABLE automation_notifications_previous')
        else:
            _create(db)
    except BaseException:
        db.execute('ROLLBACK TO notification_source_upgrade')
        raise
    finally:
        db.execute('RELEASE notification_source_upgrade')


def insert_storage_warning(db, value, threshold, checked):
    """Internal only; caller owns the transaction and authorization checks."""
    if db.execute('SELECT count(*) FROM automation_notifications').fetchone()[0] >= LIMIT:
        return False
    db.execute('INSERT INTO automation_notifications(source,severity,title,message,created_at_utc) VALUES(?,?,?,?,?)',
               ('scheduled_storage', 'warning', 'Low storage capacity',
                f'Local database filesystem: {value:.2f}% available (rounded); threshold {threshold:g}%.', checked))
    return True


def insert_animal_notice(db, title, message, severity, checked):
    """Internal monitor only; bounded shared inbox, no public delivery."""
    if db.execute('SELECT count(*) FROM automation_notifications').fetchone()[0] >= LIMIT:
        return False
    db.execute('INSERT INTO automation_notifications(source,severity,title,message,created_at_utc) VALUES(?,?,?,?,?)',
               ('animal_monitor', severity, title, message, checked))
    return True


def insert_supply_notice(db, title, message, checked):
    """Explicit inventory check only; caller owns transaction."""
    if db.execute('SELECT count(*) FROM automation_notifications').fetchone()[0] >= LIMIT:
        return False
    db.execute('INSERT INTO automation_notifications(source,severity,title,message,created_at_utc) VALUES(?,?,?,?,?)',
               ('supply_inventory', 'warning', title, message, checked))
    return True


def insert_trip_notice(db, title, message, checked):
    """Armed trip monitor only; caller owns the transaction."""
    if db.execute('SELECT count(*) FROM automation_notifications').fetchone()[0] >= LIMIT:
        return False
    db.execute('INSERT INTO automation_notifications(source,severity,title,message,created_at_utc) VALUES(?,?,?,?,?)',
               ('trip_plan', 'warning', title, message, checked))
    return True


def insert_same_notice(db, title, message, checked):
    """Experimental sampled SAME notice only; caller owns transaction."""
    if db.execute('SELECT count(*) FROM automation_notifications').fetchone()[0] >= LIMIT:
        return False
    db.execute('INSERT INTO automation_notifications(source,severity,title,message,created_at_utc) VALUES(?,?,?,?,?)',
               ('weather_same', 'warning', title, message, checked))
    return True


def insert_schedule_notice(db, title, message, checked):
    """Explicitly armed local reminders; caller owns the transaction."""
    if db.execute('SELECT count(*) FROM automation_notifications').fetchone()[0] >= LIMIT:
        return False
    db.execute('INSERT INTO automation_notifications(source,severity,title,message,created_at_utc) VALUES(?,?,?,?,?)',
               ('field_schedule', 'info', title, message, checked))
    return True


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _listing(db):
    rows = [dict(row) for row in db.execute('SELECT * FROM automation_notifications ORDER BY id DESC LIMIT ?', (LIMIT,))]
    return {'schema_version': 1, 'delivery': 'local_inbox_only', 'limit': LIMIT,
            'unacknowledged': sum(row['acknowledged_at_utc'] is None for row in rows),
            'notifications': rows}


def listing(repo):
    with repo._connect() as db:
        return _listing(db)


def change(repo, body):
    if not isinstance(body, dict) or body.get('confirmed') is not True:
        raise RequestValidationError('Confirm notification changes')
    action = body.get('action')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if action == 'create_notice' and set(body) == {'action','confirmed','title','message','severity'}:
            title, message = _text(body['title'], 80), _text(body['message'], 240)
            source, rule_id = 'operator', None
        elif action == 'test_rule' and set(body) == {'action','confirmed','id','severity'}:
            rule_id = _id(body['id'])
            rule = db.execute('SELECT name,message FROM automation_rules WHERE id=?', (rule_id,)).fetchone()
            if rule is None:
                raise RequestValidationError('Rule not found')
            title, message, source = rule['name'], rule['message'], 'rule_test'
        elif action in ('acknowledge', 'delete') and set(body) == {'action','confirmed','id'}:
            ident = _id(body['id'])
            if action == 'acknowledge':
                result = db.execute('UPDATE automation_notifications SET acknowledged_at_utc=COALESCE(acknowledged_at_utc,?) WHERE id=?', (_now(), ident))
            else:
                result = db.execute('DELETE FROM automation_notifications WHERE id=? AND acknowledged_at_utc IS NOT NULL', (ident,))
            if result.rowcount != 1:
                raise RequestValidationError('Notification not found or not acknowledged')
            return _listing(db)
        else:
            raise RequestValidationError('Invalid notification action')
        severity = body['severity']
        if not isinstance(severity, str) or severity not in SEVERITIES:
            raise RequestValidationError('Invalid severity')
        if db.execute('SELECT count(*) FROM automation_notifications').fetchone()[0] >= LIMIT:
            raise RequestValidationError('Inbox full; acknowledge and delete old entries')
        db.execute('INSERT INTO automation_notifications(source,severity,title,message,rule_id,created_at_utc) VALUES(?,?,?,?,?,?)',
                   (source,severity,title,message,rule_id,_now()))
        return _listing(db)
