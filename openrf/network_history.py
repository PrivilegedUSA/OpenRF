"""Private, explicitly requested network snapshots. Never initiates a measurement."""
from datetime import datetime, timedelta, timezone
import json
import sqlite3

from .request_errors import RequestValidationError

LIMIT = 200
PAGE = 20
MAX_BYTES = 128 * 1024
KINDS = ('inventory', 'ping', 'gateway', 'dns', 'scan', 'utilization')


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS network_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL,
        saved_at_utc TEXT NOT NULL, payload TEXT NOT NULL)''')


def consent(body):
    """Separate persistence consent from the existing strict measurement contract."""
    value = body.get('save_history', False)
    if type(value) is not bool:
        raise RequestValidationError('History consent must be a boolean')
    return value, {key: val for key, val in body.items() if key != 'save_history'}


def save(repo, kind, report):
    # Only called with server-produced reports, not arbitrary client payloads.
    if kind not in KINDS:
        raise ValueError('Unsupported history kind')
    result = {**report, 'history_saved': False}
    payload = json.dumps({**result, 'history_saved': True}, ensure_ascii=True, allow_nan=False, separators=(',', ':'))
    if len(payload.encode('utf-8')) > MAX_BYTES:
        return {**result, 'history_status': 'snapshot_too_large'}
    try:
        with repo._lock, repo._connect() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT count(*) FROM network_history').fetchone()[0] >= LIMIT:
                return {**result, 'history_status': 'capacity_reached'}
            db.execute('INSERT INTO network_history(kind,saved_at_utc,payload) VALUES(?,?,?)',
                       (kind, datetime.now(timezone.utc).isoformat(timespec='seconds'), payload))
    except (sqlite3.Error, OSError):
        return {**result, 'history_status': 'storage_unavailable'}
    return {**result, 'history_saved': True, 'history_status': 'saved'}


def listing(repo, kind='', q='', sort='newest', page=1):
    if kind not in ('', *KINDS) or sort not in ('newest', 'oldest') or not 1 <= page <= (LIMIT + PAGE - 1) // PAGE or len(q) > 120:
        raise RequestValidationError('Invalid history filter')
    where, args = [], []
    if kind:
        where.append('kind=?'); args.append(kind)
    if q:
        where.append('instr(lower(payload),lower(?))>0'); args.append(q)
    clause = ' WHERE ' + ' AND '.join(where) if where else ''
    order = 'DESC' if sort == 'newest' else 'ASC'
    with repo._connect() as db:
        db.execute('BEGIN')
        total = db.execute('SELECT count(*) FROM network_history').fetchone()[0]
        matched = db.execute('SELECT count(*) FROM network_history' + clause, args).fetchone()[0]
        rows = db.execute('SELECT * FROM network_history' + clause + f' ORDER BY id {order} LIMIT ? OFFSET ?',
                          (*args, PAGE, (page - 1) * PAGE)).fetchall()
    return {'total': total, 'matched': matched, 'limit': LIMIT, 'page': page, 'page_size': PAGE,
            'records': [{'id': row['id'], 'kind': row['kind'], 'saved_at_utc': row['saved_at_utc'],
                         'report': json.loads(row['payload'])} for row in rows]}


def remove(repo, body):
    if body.get('confirmed') is not True:
        raise RequestValidationError('Confirm history deletion')
    if set(body) == {'confirmed', 'id'} and type(body['id']) is int and 0 < body['id'] <= 2**63-1:
        clause, args = ' WHERE id=?', (body['id'],)
    elif set(body) == {'confirmed', 'older_than_days'} and type(body['older_than_days']) is int and body['older_than_days'] in (7, 30, 90):
        cutoff = datetime.now(timezone.utc) - timedelta(days=body['older_than_days'])
        clause, args = ' WHERE saved_at_utc<?', (cutoff.isoformat(timespec='seconds'),)
    elif set(body) == {'confirmed', 'all'} and body['all'] is True:
        clause, args = '', ()
    else:
        raise RequestValidationError('Select a history record or retention period')
    with repo._lock, repo._connect() as db:
        count = db.execute('DELETE FROM network_history' + clause, args).rowcount
    return {'deleted': count}
