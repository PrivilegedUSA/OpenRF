"""Opt-in private history of accepted, timestamped collar fixes."""
import time
from ..request_errors import RequestValidationError

MAX_ROWS = 20000
REVIEW_LIMIT = 1000
DAY_MS = 86400000


def now_ms():
    return time.time_ns() // 1_000_000


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS animal_history_policy (
        id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL,
        days INTEGER NOT NULL, generation INTEGER NOT NULL, since_ms INTEGER NOT NULL)''')
    db.execute('INSERT OR IGNORE INTO animal_history_policy VALUES(1,0,7,0,0)')
    db.execute('''CREATE TABLE IF NOT EXISTS animal_history_fixes (
        assignment_id INTEGER NOT NULL REFERENCES animal_collar_assignments(id) ON DELETE CASCADE,
        fix_utc_ms INTEGER NOT NULL, received_utc_ms INTEGER NOT NULL,
        latitude REAL NOT NULL, longitude REAL NOT NULL,
        generation INTEGER NOT NULL, conflict INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY(assignment_id,fix_utc_ms))''')
    db.execute('CREATE INDEX IF NOT EXISTS animal_history_time ON animal_history_fixes(fix_utc_ms,assignment_id)')
    prune(db, now_ms())


def policy(db):
    row = db.execute('SELECT * FROM animal_history_policy WHERE id=1').fetchone()
    return dict(enabled=bool(row['enabled']), days=row['days'], generation=row['generation'], since_ms=row['since_ms'])


def prune(db, now):
    p = policy(db)
    db.execute('DELETE FROM animal_history_fixes WHERE fix_utc_ms<?', (now-p['days']*DAY_MS,))
    db.execute('''DELETE FROM animal_history_fixes WHERE (assignment_id,fix_utc_ms) IN
        (SELECT assignment_id,fix_utc_ms FROM animal_history_fixes
         ORDER BY fix_utc_ms DESC,assignment_id DESC LIMIT -1 OFFSET ?)''', (MAX_ROWS,))


def record(db, ident, fix, receipt, lat, lon):
    p = policy(db)
    if p['enabled'] and fix > p['since_ms'] and receipt >= fix and fix >= receipt-p['days']*DAY_MS:
        db.execute('INSERT OR IGNORE INTO animal_history_fixes VALUES(?,?,?,?,?,?,0)',
                   (ident, fix, receipt, lat, lon, p['generation']))
    prune(db, receipt)


def check_conflict(db, ident, fix, lat, lon):
    db.execute('''UPDATE animal_history_fixes SET conflict=1 WHERE assignment_id=? AND fix_utc_ms=?
        AND (latitude<>? OR longitude<>?)''', (ident, fix, lat, lon))


def operate(repo, body):
    if not isinstance(body, dict):
        raise RequestValidationError('Expected history operation.')
    action = body.get('action')
    if action == 'settings':
        if (set(body) != {'action','confirm','enabled','days','generation'} or body['confirm'] is not True
                or type(body['enabled']) is not bool or type(body['days']) is not int or not 1 <= body['days'] <= 30
                or type(body['generation']) is not int):
            raise RequestValidationError('Confirm recording settings and choose 1–30 days.')
    elif action == 'clear':
        if set(body) != {'action','confirm','animal_id'} or body['confirm'] is not True:
            raise RequestValidationError('Confirm deletion of selected animal history.')
    elif action in ('review','export'):
        if set(body) != {'action','animal_id'}:
            raise RequestValidationError('Choose an animal for history review.')
    else:
        raise RequestValidationError('Unknown history operation.')
    if action != 'settings' and (type(body['animal_id']) is not int or not 1 <= body['animal_id'] < 2**53-1):
        raise RequestValidationError('Invalid animal identity.')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        now = now_ms()
        p = policy(db)
        if action == 'settings':
            if p['generation'] != body['generation']:
                raise RequestValidationError('Recording settings changed; refresh and retry.')
            # Every settings change starts a separate trail segment; no backfill.
            db.execute('UPDATE animal_history_policy SET enabled=?,days=?,generation=generation+1,since_ms=? WHERE id=1',
                       (int(body['enabled']), body['days'], now))
            prune(db, now)
            return dict(kind='OPENRF_ANIMAL_HISTORY_POLICY', **policy(db))
        animal = db.execute('SELECT id,name FROM animal_profiles WHERE id=?', (body['animal_id'],)).fetchone()
        if animal is None:
            raise RequestValidationError('Animal no longer exists.')
        if action == 'clear':
            db.execute('DELETE FROM animal_history_fixes WHERE assignment_id IN (SELECT id FROM animal_collar_assignments WHERE animal_id=?)', (animal['id'],))
            # Avoid connecting pre-clear and post-clear data; recording continues if enabled.
        prune(db, now)
        limit = MAX_ROWS if action == 'export' else REVIEW_LIMIT
        rows = db.execute('''SELECT h.*,a.receiver_scope,a.collar_id FROM animal_history_fixes h
            JOIN animal_collar_assignments a ON a.id=h.assignment_id WHERE a.animal_id=?
            ORDER BY h.fix_utc_ms DESC,h.assignment_id DESC LIMIT ?''', (animal['id'],limit+1)).fetchall()
        fixes = []
        for row in reversed(rows[:limit]):
            state = 'CONFLICT' if row['conflict'] else 'CLOCK_UNCERTAIN' if max(row['fix_utc_ms'],row['received_utc_ms']) > now else 'HISTORICAL'
            fixes.append(dict(assignment_id=row['assignment_id'], generation=row['generation'],
                fix_utc_ms=row['fix_utc_ms'], received_utc_ms=row['received_utc_ms'],
                latitude=row['latitude'] if state == 'HISTORICAL' else None,
                longitude=row['longitude'] if state == 'HISTORICAL' else None,
                receiver_scope=row['receiver_scope'], collar_id=row['collar_id'], state=state,
                source='RECEIVED_POSITION', identity_verified=False, accuracy_m=None))
        return dict(kind='OPENRF_ANIMAL_HISTORY', schema_version=1, animal_id=animal['id'], name=animal['name'],
                    policy=policy(db), truncated=len(rows)>limit, fixes=fixes)
