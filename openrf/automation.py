"""Private rule definitions and side-effect-free synthetic event matching (Phase 8A)."""
from datetime import datetime, timezone
import math

from .request_errors import RequestValidationError

EVENTS = {
    'device.battery_low': 'Device battery low',
    'device.storage_low': 'Device storage low',
    'weather.alert': 'Weather alert',
    'hardware.unavailable': 'Hardware unavailable',
    'radio.observation': 'Radio observation',
}
LIMIT = 64
PERCENT_EVENTS = {
    "device.battery_low": "Battery charge (%)",
    "device.storage_low": "Available storage (%)",
}


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS automation_rules (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
        event_type TEXT NOT NULL, message TEXT NOT NULL,
        enabled INTEGER NOT NULL CHECK(enabled IN (0,1)), created_at_utc TEXT NOT NULL)''')
    # Existing 8A definitions retain event-only preview semantics.
    if 'threshold_percent' not in {row[1] for row in db.execute('PRAGMA table_info(automation_rules)')}:
        db.execute('ALTER TABLE automation_rules ADD COLUMN threshold_percent REAL CHECK(threshold_percent BETWEEN 0 AND 100)')


def _text(value, limit):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= len(value) <= limit or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise RequestValidationError('Invalid rule text')
    return value.strip()


def _event(value):
    if not isinstance(value, str) or value not in EVENTS:
        raise RequestValidationError('Unknown event type')
    return value


def _percent(value, event_type):
    if event_type not in PERCENT_EVENTS or type(value) not in (int, float) or not 0 <= value <= 100 or not math.isfinite(value):
        raise RequestValidationError('Expected a percentage from 0 to 100 for battery or storage')
    return float(value)


def _id(value):
    if type(value) is not int or not 1 <= value <= 2**63-1:
        raise RequestValidationError('Invalid rule ID')
    return value


def _rows(db):
    return [{**dict(row), 'enabled': bool(row['enabled'])} for row in db.execute('SELECT * FROM automation_rules ORDER BY id DESC LIMIT ?', (LIMIT,))]


def listing(repo):
    with repo._connect() as db:
        return {'schema_version': 1, 'execution': 'preview_only', 'limit': LIMIT,
                'event_types': [{'id': k, 'label': v, 'percent_label': PERCENT_EVENTS.get(k)} for k, v in EVENTS.items()], 'rules': _rows(db)}


def preview(repo, event_type, value_percent=None):
    """This typed synthetic event never enters an actual module's event stream."""
    event_type = _event(event_type)
    if value_percent is not None:
        value_percent = _percent(value_percent, event_type)
    event = {'schema_version': 1, 'event_type': event_type, 'source': 'operator_preview',
             'evidence': 'SIMULATED', 'created_at_utc': datetime.now(timezone.utc).isoformat(timespec='seconds')}
    event['value_percent'] = value_percent
    matches, conditions = [], []
    with repo._connect() as db:
        for rule in _rows(db):
            if not rule['enabled'] or rule['event_type'] != event_type:
                continue
            threshold = rule['threshold_percent']
            state = ('matched' if threshold is None else 'unknown' if value_percent is None
                     else 'matched' if value_percent <= threshold else 'not_matched')
            conditions.append({'id': rule['id'], 'name': rule['name'], 'state': state})
            if state == 'matched':
                matches.append(rule)
    return {'execution': 'preview_only', 'event': event, 'matches': matches,
            'conditions': conditions, 'actions_executed': 0}


def change(repo, body):
    if not isinstance(body, dict):
        raise RequestValidationError('Expected rule object')
    action = body.get('action')
    if action == 'preview' and set(body) == {'action', 'event_type'}:
        return preview(repo, body['event_type'])
    if action == 'preview' and set(body) == {'action', 'event_type', 'value_percent'}:
        return preview(repo, body['event_type'], _percent(body['value_percent'], _event(body['event_type'])))
    if body.get('confirmed') is not True:
        raise RequestValidationError('Confirm rule changes')
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if action == 'create' and set(body) in ({'action','confirmed','name','event_type','message'}, {'action','confirmed','name','event_type','message','threshold_percent'}):
            name, event_type, message = _text(body['name'], 80), _event(body['event_type']), _text(body['message'], 240)
            threshold = _percent(body['threshold_percent'], event_type) if 'threshold_percent' in body else None
            if db.execute('SELECT count(*) FROM automation_rules').fetchone()[0] >= LIMIT:
                raise RequestValidationError('Rule capacity reached')
            db.execute('INSERT INTO automation_rules(name,event_type,message,enabled,created_at_utc,threshold_percent) VALUES(?,?,?,0,?,?)',
                       (name, event_type, message, datetime.now(timezone.utc).isoformat(timespec='seconds'), threshold))
        elif action == 'set_threshold' and set(body) == {'action','confirmed','id','threshold_percent'}:
            rule_id = _id(body['id'])
            row = db.execute('SELECT event_type FROM automation_rules WHERE id=?', (rule_id,)).fetchone()
            if row is None or row['event_type'] not in PERCENT_EVENTS:
                raise RequestValidationError('Percentage condition unavailable for this rule')
            value = body['threshold_percent']
            threshold = None if value is None else _percent(value, row['event_type'])
            # A condition change requires explicit re-enabling for preview.
            db.execute('UPDATE automation_rules SET threshold_percent=?, enabled=0 WHERE id=?', (threshold, rule_id))
        elif action == 'set_enabled' and set(body) == {'action','confirmed','id','enabled'} and type(body['enabled']) is bool:
            result = db.execute('UPDATE automation_rules SET enabled=? WHERE id=?', (int(body['enabled']), _id(body['id'])))
            if result.rowcount != 1:
                raise RequestValidationError('Rule not found')
        elif action == 'delete' and set(body) == {'action','confirmed','id'}:
            if db.execute('DELETE FROM automation_rules WHERE id=?', (_id(body['id']),)).rowcount != 1:
                raise RequestValidationError('Rule not found')
        else:
            raise RequestValidationError('Invalid rule action')
        return {'execution': 'preview_only', 'rules': _rows(db)}
