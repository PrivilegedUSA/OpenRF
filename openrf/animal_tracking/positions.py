"""Bounded last-known collar reports; no mesh cache import."""
from datetime import datetime
import time
from . import history

RECENT_SECONDS = 180


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS animal_latest_positions (
        assignment_id INTEGER PRIMARY KEY REFERENCES animal_collar_assignments(id) ON DELETE CASCADE,
        fix_utc_ms INTEGER NOT NULL, received_utc_ms INTEGER NOT NULL,
        latitude REAL NOT NULL, longitude REAL NOT NULL,
        packet_id INTEGER, channel INTEGER, conflict INTEGER NOT NULL DEFAULT 0)''')


def node_id(value):
    return f'!{value:08x}' if type(value) is int and 0 < value < 0xffffffff else None


def receiver_scope(interface):
    # SDK MyNodeInfo, not the serial path (which can be reassigned by Linux).
    ident = node_id(getattr(getattr(interface, 'myInfo', None), 'my_node_num', None))
    return 'meshtastic-' + ident[1:] if ident else None


def _coord(position, key, maximum):
    integer, decimal = position.get(key + 'I'), position.get(key)
    if integer is not None:
        if type(integer) is not int or abs(integer) > maximum * 10**7:
            return None
        converted = integer / 10**7
        if decimal is not None and (type(decimal) not in (int, float) or not -maximum <= decimal <= maximum or abs(decimal-converted) > 0.0000001):
            return None
        return converted
    if type(decimal) not in (int, float) or not -maximum <= decimal <= maximum:
        return None
    return float(decimal)


def ingest(repo, scope, packet, *, received_ms=None):
    """Only called by the generation-checked local SDK receive path."""
    if not isinstance(scope, str) or not isinstance(packet, dict):
        return 'IGNORED'
    decoded = packet.get('decoded')
    if not isinstance(decoded, dict) or decoded.get('portnum') not in ('POSITION_APP', 3):
        return 'IGNORED'
    if packet.get('viaMqtt', False) is not False:
        return 'IGNORED'
    sender = node_id(packet.get('from'))
    if sender is None or packet.get('fromId') not in (None, sender) or scope == 'meshtastic-' + sender[1:]:
        return 'IGNORED'
    position = decoded.get('position')
    if not isinstance(position, dict):
        return 'INVALID'
    lat, lon = _coord(position, 'latitude', 90), _coord(position, 'longitude', 180)
    fix = position.get('timestamp')  # GPS solution time, not Position.time (clock sync).
    if position.get('locationSource') in ('LOC_MANUAL', 1) or position.get('fixType') == 1:
        return 'INVALID'
    adjust = position.get('timestampMillisAdjust', 0)
    if type(adjust) is not int or not 0 <= adjust <= 999:
        return 'INVALID'
    receipt = time.time_ns() // 1_000_000 if received_ms is None else received_ms
    if lat is None or lon is None or (lat == 0 and lon == 0) or type(fix) is not int or not 0 < fix <= receipt // 1000:
        return 'INVALID'
    fix = fix * 1000 + adjust
    if fix > receipt:
        return 'INVALID'
    packet_id, channel = packet.get('id'), packet.get('channel')
    packet_id = packet_id if type(packet_id) is int and 0 < packet_id <= 0xffffffff else None
    channel = channel if type(channel) is int and 0 <= channel <= 7 else None
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        assignment = db.execute('''SELECT id, assigned_at_utc FROM animal_collar_assignments
            WHERE receiver_scope=? AND collar_id=? AND retired_at_utc IS NULL''', (scope, sender)).fetchone()
        if assignment is None:
            return 'UNASSIGNED'
        # Reject fixes at/before the second of assignment; delayed reports from an earlier owner
        # cannot be attributed to this assignment merely because they arrive now.
        if fix // 1000 <= int(datetime.fromisoformat(assignment['assigned_at_utc']).timestamp()):
            return 'BEFORE_ASSIGNMENT'
        ident = assignment['id']
        return store_fix(db, ident, fix, receipt, lat, lon, packet_id, channel)

def store_fix(db, ident, fix, receipt, lat, lon, packet_id=None, channel=None):
    """Store an already validated fix for an active assignment in the caller transaction."""
    old = db.execute('SELECT * FROM animal_latest_positions WHERE assignment_id=?', (ident,)).fetchone()
    if old is not None:
        history.check_conflict(db, ident, fix, lat, lon)
        if fix < old['fix_utc_ms']:
            return 'OLDER'
        if fix == old['fix_utc_ms']:
            if (lat, lon) != (old['latitude'], old['longitude']):
                db.execute('UPDATE animal_latest_positions SET conflict=1 WHERE assignment_id=?', (ident,))
                return 'CONFLICT'
            return 'DUPLICATE'
    db.execute('''INSERT INTO animal_latest_positions
        (assignment_id,fix_utc_ms,received_utc_ms,latitude,longitude,packet_id,channel,conflict)
        VALUES(?,?,?,?,?,?,?,0) ON CONFLICT(assignment_id) DO UPDATE SET
        fix_utc_ms=excluded.fix_utc_ms,received_utc_ms=excluded.received_utc_ms,
        latitude=excluded.latitude,longitude=excluded.longitude,packet_id=excluded.packet_id,
        channel=excluded.channel,conflict=0''', (ident, fix, receipt, lat, lon, packet_id, channel))
    history.record(db, ident, fix, receipt, lat, lon)
    return 'ACCEPTED'

def snapshot(db, assignment_id, *, now_ms=None):
    row = db.execute('SELECT * FROM animal_latest_positions WHERE assignment_id=?', (assignment_id,)).fetchone()
    if row is None:
        return None
    now = time.time_ns() // 1_000_000 if now_ms is None else now_ms
    age = (now - row['fix_utc_ms']) // 1000
    # Conflict and clock rollback hide coordinates until valid state is restored.
    state = ('CONFLICT' if row['conflict'] else 'CLOCK_UNCERTAIN' if age < 0 or now < row['received_utc_ms']
             else 'RECENT' if age <= RECENT_SECONDS else 'STALE')
    return dict(source='RECEIVED_POSITION', freshness=state, fix_utc_ms=row['fix_utc_ms'],
                received_utc_ms=row['received_utc_ms'], fix_age_seconds=age if age >= 0 else None,
                latitude=row['latitude'] if state in ('RECENT', 'STALE') else None,
                longitude=row['longitude'] if state in ('RECENT', 'STALE') else None,
                accuracy_m=None, contact_utc_ms=None, packet_id=row['packet_id'], channel=row['channel'],
                identity_verified=False, direct_contact_verified=False)
