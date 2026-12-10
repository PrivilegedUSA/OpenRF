"""Explicitly armed local storage checks; optional bounded local warnings; no hardware actions."""
import logging
import math
import threading
import time
from datetime import datetime, timezone

from .automation import _percent
from . import automation_notifications
from .device_survival import storage_status
from .request_errors import RequestValidationError

INTERVAL_MIN = 60
INTERVAL_MAX = 3600
COOLDOWN_SECONDS = 900
HISTORY_LIMIT = 128


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS automation_storage_schedule (
        id INTEGER PRIMARY KEY CHECK(id=1), interval_seconds INTEGER NOT NULL
            CHECK(interval_seconds BETWEEN 60 AND 3600),
        threshold_percent REAL NOT NULL CHECK(threshold_percent BETWEEN 0 AND 100),
        last_checked_utc TEXT, last_percent REAL, last_state TEXT)''')
    db.execute('''CREATE TABLE IF NOT EXISTS automation_storage_safety (
        id INTEGER PRIMARY KEY CHECK(id=1), notified_low INTEGER NOT NULL CHECK(notified_low IN (0,1)),
        last_notice_utc TEXT, last_outcome TEXT)''')
    db.execute('INSERT OR IGNORE INTO automation_storage_safety(id,notified_low) VALUES(1,0)')
    db.execute('''CREATE TABLE IF NOT EXISTS automation_storage_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, checked_utc TEXT NOT NULL,
        interval_seconds INTEGER NOT NULL, threshold_percent REAL NOT NULL,
        available_percent REAL, state TEXT NOT NULL CHECK(state IN ('matched','not_matched','unknown')),
        warnings_authorized INTEGER NOT NULL CHECK(warnings_authorized IN (0,1)),
        outcome TEXT NOT NULL CHECK(outcome IN ('checks_only','unknown','recovered',
          'duplicate_suppressed','cooldown_suppressed','delivered','inbox_full')))''')


class StorageScheduler:
    """One saved schedule; authorization is intentionally process-local.

    No catch-up after pause/restart. In-flight OS reads cannot publish after a
    configuration change or disarm. The worker can publish only the fixed
    storage warning after separate opt-in; saved preview rules stay inert.
    """
    def __init__(self, repo, *, read=storage_status, clock=time.monotonic):
        self.repo = repo
        self._read = read
        self._clock = clock
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._worker = None
        self._armed = False
        self._generation = 0
        self._due = None
        self._running = False
        self._error = None
        self._notify = False
        # Monotonic cooldown; on restart conservatively wait a full interval
        # if any previous delivery exists (no dependence on wall-clock changes).
        with self.repo._connect() as db:
            prior = db.execute('SELECT last_notice_utc FROM automation_storage_safety WHERE id=1').fetchone()
        self._cooldown_until = self._clock() + COOLDOWN_SECONDS if prior[0] else None

    def _row(self):
        with self.repo._connect() as db:
            row = db.execute('SELECT * FROM automation_storage_schedule WHERE id=1').fetchone()
            return dict(row) if row else None

    def listing(self):
        with self._lock:
            row = self._row()
            with self.repo._connect() as db:
                safety = dict(db.execute('SELECT * FROM automation_storage_safety WHERE id=1').fetchone())
                history = [dict(item) for item in db.execute(
                    'SELECT * FROM automation_storage_history ORDER BY id DESC LIMIT ?', (HISTORY_LIMIT,))]
            return {'schema_version': 1, 'execution': 'storage_checks_only',
                    'armed': self._armed, 'checking': self._running,
                    'next_check_seconds': max(0, math.ceil(self._due-self._clock())) if self._armed else None,
                    'schedule': row, 'error': self._error,
                    'history_limit': HISTORY_LIMIT, 'history': history,
                    'automatic_notifications': self._notify,
                    'notification_safety': {'cooldown_seconds': COOLDOWN_SECONDS,
                        'cooldown_remaining_seconds': max(0, math.ceil(self._cooldown_until-self._clock())) if self._cooldown_until is not None else 0,
                        'last_notice_utc': safety['last_notice_utc'], 'last_outcome': safety['last_outcome'],
                        'episode_notified': bool(safety['notified_low'])}}

    def _disarm(self):
        self._armed = False
        self._notify = False
        self._generation += 1
        self._due = None

    def change(self, body):
        if not isinstance(body, dict) or body.get('confirmed') is not True:
            raise RequestValidationError('Confirm schedule changes')
        action = body.get('action')
        with self._lock:
            if self._stop.is_set():
                raise RequestValidationError('Scheduler is shutting down')
            if action == 'configure' and set(body) == {'action','confirmed','interval_seconds','threshold_percent'}:
                interval = body['interval_seconds']
                if type(interval) is not int or not INTERVAL_MIN <= interval <= INTERVAL_MAX:
                    raise RequestValidationError('Interval must be 60–3600 seconds')
                threshold = _percent(body['threshold_percent'], 'device.storage_low')
                self._disarm()
                with self.repo._lock, self.repo._connect() as db:
                    db.execute('''INSERT INTO automation_storage_schedule(id,interval_seconds,threshold_percent)
                        VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET interval_seconds=excluded.interval_seconds,
                        threshold_percent=excluded.threshold_percent,last_checked_utc=NULL,last_percent=NULL,last_state=NULL''',
                               (interval, threshold))
                self._error = None
            elif action in ('arm','arm_notifications','pause','delete') and set(body) == {'action','confirmed'}:
                if action in ('arm','arm_notifications'):
                    if self._row() is None or self._running:
                        raise RequestValidationError('Save a schedule and wait for any current read to finish')
                    if self._armed and self._notify != (action == 'arm_notifications'):
                        raise RequestValidationError('Pause before changing notification permission')
                    if not self._armed:
                        self._armed = True
                        self._notify = action == 'arm_notifications'
                        self._generation += 1
                        self._due = self._clock()
                        self._error = None
                        if self._worker is None or not self._worker.is_alive():
                            self._worker = threading.Thread(target=self._loop, name='openrf-storage-scheduler', daemon=True)
                            self._worker.start()
                else:
                    self._disarm()
                    if action == 'delete':
                        with self.repo._lock, self.repo._connect() as db:
                            db.execute('DELETE FROM automation_storage_schedule WHERE id=1')
                    self._error = None
            else:
                raise RequestValidationError('Invalid schedule action')
            return self.listing()

    def _tick(self):
        with self._lock:
            if self._stop.is_set() or not self._armed or self._running or self._clock() < self._due:
                return
            row = self._row()
            if row is None:
                self._disarm()
                return
            generation = self._generation
            self._running = True
        try:
            # Read outside the control lock, so pause is available during slow I/O.
            try:
                storage = self._read(self.repo.path)['storage']
                free, total = storage.get('free_bytes'), storage.get('total_bytes')
                value = (100 * free / total if storage.get('state') == 'OS_REPORTED'
                         and type(free) is int and type(total) is int and 0 <= free <= total and total > 0 else None)
            except (OSError, ValueError, KeyError, TypeError, OverflowError):
                value = None
            checked = datetime.now(timezone.utc).isoformat(timespec='seconds')
            state = ('unknown' if value is None else 'matched' if value <= row['threshold_percent'] else 'not_matched')
            with self._lock:
                if self._stop.is_set() or not self._armed or generation != self._generation:
                    return
                with self.repo._lock, self.repo._connect() as db:
                    db.execute('BEGIN IMMEDIATE')
                    db.execute('UPDATE automation_storage_schedule SET last_checked_utc=?,last_percent=?,last_state=? WHERE id=1',
                               (checked,value,state))
                    outcome = self._delivery(db, state, value, row['threshold_percent'], checked)
                    db.execute('''INSERT INTO automation_storage_history
                        (checked_utc,interval_seconds,threshold_percent,available_percent,state,warnings_authorized,outcome)
                        VALUES(?,?,?,?,?,?,?)''', (checked,row['interval_seconds'],row['threshold_percent'],
                                                    value,state,int(self._notify),outcome))
                    db.execute('''DELETE FROM automation_storage_history WHERE id IN
                        (SELECT id FROM automation_storage_history ORDER BY id DESC LIMIT -1 OFFSET ?)''',
                               (HISTORY_LIMIT,))
                if outcome == 'delivered':
                    self._cooldown_until = self._clock() + COOLDOWN_SECONDS
                # Fixed delay after completion, never replay missed checks.
                self._due = self._clock() + row['interval_seconds']
        finally:
            with self._lock:
                self._running = False

    def _delivery(self, db, state, value, threshold, checked):
        safety = db.execute('SELECT * FROM automation_storage_safety WHERE id=1').fetchone()
        notified = safety['notified_low']
        delivered = False
        if not self._notify:
            outcome = 'checks_only'
        elif state == 'unknown':
            outcome = 'unknown'
        elif state == 'not_matched':
            notified, outcome = 0, 'recovered'
        elif notified:
            outcome = 'duplicate_suppressed'
        elif self._cooldown_until is not None and self._clock() < self._cooldown_until:
            outcome = 'cooldown_suppressed'
        elif automation_notifications.insert_storage_warning(db, value, threshold, checked):
            notified, outcome, delivered = 1, 'delivered', True
        else:
            outcome = 'inbox_full'
        db.execute('UPDATE automation_storage_safety SET notified_low=?,last_outcome=?,last_notice_utc=COALESCE(?,last_notice_utc) WHERE id=1',
                   (notified,outcome,checked if delivered else None))
        return outcome

    def _loop(self):
        while not self._stop.is_set():
            try:
                self._tick()
            except Exception as exc:
                logging.warning('OpenRF storage scheduler paused (%s)', type(exc).__name__)
                with self._lock:
                    self._disarm()
                    self._error = 'Check failed; reload and explicitly resume.'
            self._stop.wait(1)

    def close(self):
        # Set stop without waiting on a potentially stalled filesystem/database.
        self._stop.set()
        worker = self._worker
        if worker is not None:
            worker.join(timeout=2)
            if worker.is_alive():
                return False
        with self._lock:
            self._disarm()
        return True
