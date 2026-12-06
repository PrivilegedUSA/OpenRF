"""Offline radio operating plans, not hardware state or authorization to transmit."""
from __future__ import annotations
from .request_errors import RequestValidationError
import json
from .storage import now_iso

DEFAULT = dict(frequency_hz=146520000, step_hz=5000, bandwidth='12.5', squelch=3,
               duplex='simplex', offset_hz=0, tx_tone='off', rx_tone='off',
               tx_ctcss_tenths=885, rx_ctcss_tenths=885, tx_dcs='023', rx_dcs='023',
               tx_polarity='N', rx_polarity='N')
STEPS = (2500, 5000, 6250, 10000, 12500, 15000, 20000, 25000, 50000)
MAX_MEMORIES = 500


def init(db):
    db.execute('CREATE TABLE IF NOT EXISTS ham_vfo (id INTEGER PRIMARY KEY CHECK(id=1), config TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS ham_memories (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, config TEXT NOT NULL, scan INTEGER NOT NULL, saved_utc TEXT NOT NULL)')


def integer(value, low, high, label):
    if type(value) is not int or not low <= value <= high:
        raise RequestValidationError(f'Invalid {label}')
    return value


def normalize(data):
    if not isinstance(data, dict) or set(data) != set(DEFAULT):
        raise RequestValidationError('Supply the complete VFO configuration only')
    c = dict(data)
    integer(c['frequency_hz'], 24000000, 1766000000, 'receive frequency')
    integer(c['step_hz'], 2500, 50000, 'step')
    if c['step_hz'] not in STEPS or c['bandwidth'] not in ('12.5', '25'):
        raise RequestValidationError('Unsupported step or bandwidth')
    integer(c['squelch'], 0, 8, 'squelch')
    integer(c['offset_hz'], 0, 20000000, 'offset')
    if c['duplex'] not in ('simplex', '+', '-', 'rx_only'):
        raise RequestValidationError('Invalid duplex mode')
    if c['duplex'] in ('+', '-') and not c['offset_hz']:
        raise RequestValidationError('Repeater offset must be positive')
    if c['duplex'] in ('simplex', 'rx_only'):
        c['offset_hz'] = 0
    for prefix in ('tx', 'rx'):
        if c[prefix+'_tone'] not in ('off', 'ctcss', 'dcs'):
            raise RequestValidationError('Invalid tone type')
        integer(c[prefix+'_ctcss_tenths'], 670, 2541, 'CTCSS frequency')
        code = c[prefix+'_dcs']
        if not isinstance(code, str) or len(code) != 3 or any(x not in '01234567' for x in code):
            raise RequestValidationError('DCS must contain three octal digits')
        if c[prefix+'_polarity'] not in ('N', 'R'):
            raise RequestValidationError('Invalid DCS polarity')
    if c['duplex'] != 'rx_only' and not 24000000 <= planned_tx(c) <= 1766000000:
        raise RequestValidationError('Calculated transmit frequency outside planning range')
    return c


def planned_tx(c):
    return None if c['duplex'] == 'rx_only' else c['frequency_hz'] + {'+':1, '-':-1, 'simplex':0}[c['duplex']] * c['offset_hz']


def describe(c):
    tx = planned_tx(c)
    in_us_amateur_range = tx is not None and (144000000 <= tx < 148000000 or 420000000 <= tx < 450000000)
    return {'config':c, 'planned_tx_hz':tx, 'within_reference_us_vhf_uhf_range':in_us_amateur_range,
            'hardware_tuned':False, 'transmit_enabled':False}


def status(repo):
    with repo._lock, repo._connect() as db:
        row = db.execute('SELECT config FROM ham_vfo WHERE id=1').fetchone()
        rows = db.execute('SELECT * FROM ham_memories ORDER BY id').fetchall()
    return {'vfo':describe(json.loads(row['config']) if row else dict(DEFAULT)),
            'memories':[{'id':r['id'], 'name':r['name'], 'scan':bool(r['scan']), 'saved_utc':r['saved_utc'],
                         **describe(json.loads(r['config']))} for r in rows],
            'mode':'OFFLINE_PLAN', 'transmit_enabled':False}


def save_vfo(repo, data):
    c = normalize(data)
    with repo._lock, repo._connect() as db:
        db.execute('INSERT INTO ham_vfo(id,config) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET config=excluded.config', (json.dumps(c),))
    return describe(c)


def save_memory(repo, data):
    if not isinstance(data, dict) or set(data) != {'id','name','config','scan'}:
        raise RequestValidationError('Invalid memory fields')
    ident, name, scan = data['id'], data['name'], data['scan']
    if not isinstance(name,str) or not 1 <= len(name.strip()) <= 80 or type(scan) is not bool:
        raise RequestValidationError('Supply a memory name (1–80 characters) and scan preference')
    if ident is not None:
        integer(ident,1,2147483647,'memory ID')
    c = normalize(data['config'])
    with repo._lock, repo._connect() as db:
        args = (name.strip(), json.dumps(c), int(scan), now_iso())
        if ident is None:
            if db.execute('SELECT count(*) FROM ham_memories').fetchone()[0] >= MAX_MEMORIES:
                raise RequestValidationError('Memory bank is full (500 channels)')
            ident = db.execute('INSERT INTO ham_memories(name,config,scan,saved_utc) VALUES(?,?,?,?)',args).lastrowid
        elif not db.execute('UPDATE ham_memories SET name=?,config=?,scan=?,saved_utc=? WHERE id=?',(*args,ident)).rowcount:
            raise RequestValidationError('Memory no longer exists')
    return {'id':ident, 'name':name.strip(), 'scan':scan, **describe(c)}


def delete(repo, ident):
    integer(ident,1,2147483647,'memory ID')
    with repo._lock, repo._connect() as db:
        return bool(db.execute('DELETE FROM ham_memories WHERE id=?',(ident,)).rowcount)
