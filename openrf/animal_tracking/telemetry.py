"""Latest reported device battery only, scoped to an active collar assignment."""
from datetime import datetime
import time

from .positions import node_id

RECENT_SECONDS = 900


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS animal_latest_telemetry (
        assignment_id INTEGER PRIMARY KEY REFERENCES animal_collar_assignments(id) ON DELETE CASCADE,
        measured_utc_ms INTEGER NOT NULL, received_utc_ms INTEGER NOT NULL,
        battery_level INTEGER, voltage REAL, conflict INTEGER NOT NULL DEFAULT 0)''')


def ingest(repo, scope, packet, *, received_ms=None):
    if not isinstance(scope, str) or not isinstance(packet, dict):
        return 'IGNORED'
    decoded = packet.get('decoded')
    sender = node_id(packet.get('from'))
    if (not isinstance(decoded, dict) or decoded.get('portnum') not in ('TELEMETRY_APP', 67)
            or packet.get('viaMqtt', False) is not False or sender is None
            or packet.get('fromId') not in (None, sender) or scope == 'meshtastic-' + sender[1:]):
        return 'IGNORED'
    report = decoded.get('telemetry')
    if not isinstance(report, dict) or not isinstance(report.get('deviceMetrics'), dict):
        return 'IGNORED'
    metrics = report['deviceMetrics']
    stamp = report.get('time')
    receipt = time.time_ns() // 1_000_000 if received_ms is None else received_ms
    battery, voltage = metrics.get('batteryLevel'), metrics.get('voltage')
    if (type(stamp) is not int or not 0 < stamp <= receipt // 1000
            or (battery is not None and (type(battery) is not int or not 0 <= battery <= 101))
            or (voltage is not None and (type(voltage) not in (int, float) or not 0 < voltage <= 100))
            or (battery is None and voltage is None)):
        return 'INVALID'
    measured = stamp * 1000
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        assignment = db.execute('''SELECT id, assigned_at_utc FROM animal_collar_assignments
            WHERE receiver_scope=? AND collar_id=? AND retired_at_utc IS NULL''', (scope, sender)).fetchone()
        if assignment is None:
            return 'UNASSIGNED'
        if stamp <= int(datetime.fromisoformat(assignment['assigned_at_utc']).timestamp()):
            return 'BEFORE_ASSIGNMENT'
        ident = assignment['id']
        old = db.execute('SELECT * FROM animal_latest_telemetry WHERE assignment_id=?', (ident,)).fetchone()
        if old is not None:
            if measured < old['measured_utc_ms']:
                return 'OLDER'
            if measured == old['measured_utc_ms']:
                if (battery, voltage) != (old['battery_level'], old['voltage']):
                    db.execute('UPDATE animal_latest_telemetry SET conflict=1 WHERE assignment_id=?', (ident,))
                    return 'CONFLICT'
                return 'DUPLICATE'
        db.execute('''INSERT INTO animal_latest_telemetry
            (assignment_id,measured_utc_ms,received_utc_ms,battery_level,voltage,conflict)
            VALUES(?,?,?,?,?,0) ON CONFLICT(assignment_id) DO UPDATE SET
            measured_utc_ms=excluded.measured_utc_ms,received_utc_ms=excluded.received_utc_ms,
            battery_level=excluded.battery_level,voltage=excluded.voltage,conflict=0''',
                   (ident, measured, receipt, battery, voltage))
        return 'ACCEPTED'


def snapshot(db, assignment_id, *, now_ms=None):
    row = db.execute('SELECT * FROM animal_latest_telemetry WHERE assignment_id=?', (assignment_id,)).fetchone()
    if row is None:
        return None
    now = time.time_ns() // 1_000_000 if now_ms is None else now_ms
    age = (now - row['measured_utc_ms']) // 1000
    state = ('CONFLICT' if row['conflict'] else 'CLOCK_UNCERTAIN' if age < 0 or now < row['received_utc_ms']
             else 'RECENT' if age <= RECENT_SECONDS else 'STALE')
    usable = state in ('RECENT', 'STALE')
    battery = row['battery_level'] if usable else None
    return dict(source='RECEIVED_DEVICE_METRICS', freshness=state, measured_utc_ms=row['measured_utc_ms'],
                received_utc_ms=row['received_utc_ms'], age_seconds=age if age >= 0 else None,
                battery_percent=battery if battery is not None and battery <= 100 else None,
                external_power_reported=battery == 101 if battery is not None else None,
                voltage_v=row['voltage'] if usable else None, identity_verified=False)
