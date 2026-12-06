"""Private APRS drafts and manual-only own-station reporting preferences.
No packet encoding, send queue, coordinates, location requests or TNC access.
"""
from .request_errors import RequestValidationError
from .ham_aprs import CALL
from .storage import now_iso

DEFAULT = {'callsign':'', 'recipient':'', 'message':'', 'position_comment':''}


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS ham_aprs_plan (
        id INTEGER PRIMARY KEY CHECK(id=1), callsign TEXT NOT NULL,
        recipient TEXT NOT NULL, message TEXT NOT NULL,
        position_comment TEXT NOT NULL, saved_utc TEXT NOT NULL)''')


def describe(plan, stamp=None):
    return {'plan':plan, 'saved_utc':stamp, 'mode':'LOCAL_DRAFT_ONLY',
            'position_mode':'MANUAL_ONLY_DISABLED', 'transmit_enabled':False}


def status(repo):
    with repo._lock, repo._connect() as db:
        row=db.execute('SELECT * FROM ham_aprs_plan WHERE id=1').fetchone()
    return describe({k:row[k] for k in DEFAULT} if row else dict(DEFAULT), row['saved_utc'] if row else None)


def normalize(body):
    if not isinstance(body,dict) or set(body)!=set(DEFAULT):
        raise RequestValidationError('Supply only the four APRS draft fields')
    result={}
    for key,value in body.items():
        if not isinstance(value,str) or any(not 32<=ord(c)<=126 for c in value):
            raise RequestValidationError('Draft fields must be printable ASCII')
        if key in ('callsign','recipient'):
            value=value.strip().upper()
            if value and not CALL.fullmatch(value):
                raise RequestValidationError('Enter a callsign with optional SSID 0–15')
        elif len(value)>67 or any(c in value for c in '{|~'):
            raise RequestValidationError('Draft text must be at most 67 ASCII characters, without reserved {, | or ~')
        result[key]=value
    return result


def save(repo,body):
    p=normalize(body); stamp=now_iso()
    with repo._lock,repo._connect() as db:
        db.execute('''INSERT INTO ham_aprs_plan VALUES(1,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET callsign=excluded.callsign,recipient=excluded.recipient,
            message=excluded.message,position_comment=excluded.position_comment,saved_utc=excluded.saved_utc''',
            (*(p[k] for k in DEFAULT),stamp))
    return describe(p,stamp)


def clear(repo,body):
    if body != {}: raise RequestValidationError('Clear accepts an empty object only')
    with repo._lock,repo._connect() as db:
        db.execute('DELETE FROM ham_aprs_plan WHERE id=1')
    return describe(dict(DEFAULT))
