"""Local operator-reported logbook; no radio, lookup or transmission actions."""
import datetime as dt
import json
import re
from decimal import Decimal
from .request_errors import RequestValidationError as Invalid
from .storage import now_iso

LIMIT = 1000
IMPORT_LIMIT = 100
FIELDS = {
    'qso': dict(call=32, date=8, time=6, freq=16, mode=16, rst_sent=12, rst_rcvd=12, comment=500),
    'net': dict(net=100, call=32, date=8, time=6, freq=16, mode=16, status=24, comment=500),
    'message': dict(incident=120, to=120, sender=120, subject=160, date=8, time=6, message=3000, approved=120, reply=3000, replied_by=120, reply_time=80),
}
ADIF = dict(CALL='call', QSO_DATE='date', TIME_ON='time', FREQ='freq', MODE='mode', RST_SENT='rst_sent', RST_RCVD='rst_rcvd', COMMENT='comment')


def init(db):
    db.execute('''CREATE TABLE IF NOT EXISTS ham_logbook (
        id INTEGER PRIMARY KEY AUTOINCREMENT, revision INTEGER NOT NULL,
        kind TEXT NOT NULL CHECK(kind IN ('qso','net','message')),
        content TEXT NOT NULL, updated_at_utc TEXT NOT NULL)''')


def validate(kind, content):
    if not isinstance(kind, str) or kind not in FIELDS or not isinstance(content, dict) or set(content) != set(FIELDS[kind]):
        raise Invalid('Invalid log record fields')
    out = {}
    for key, limit in FIELDS[kind].items():
        value = content[key]
        if not isinstance(value, str) or len(value) > limit or any(ord(c) < 32 and not (key in ('message','reply') and c in '\n\t') or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in value):
            raise Invalid('Invalid or oversized ' + key)
        out[key] = value.strip()
    required = {'qso': ('call','date','time','freq','mode'), 'net': ('net','call','date','time','freq','mode','status'), 'message': ('incident','to','sender','subject','date','time','message')}[kind]
    if any(not out[k] for k in required):
        raise Invalid('Complete all required fields')
    if not re.fullmatch(r'[0-9]{8}',out['date']) or not re.fullmatch(r'[0-9]{4}(?:[0-9]{2})?',out['time']):
        raise Invalid('Enter UTC date YYYYMMDD and time HHMM or HHMMSS')
    try:
        dt.date(int(out['date'][:4]), int(out['date'][4:6]), int(out['date'][6:8]))
        time = out['time'].ljust(6,'0')
        dt.time(int(time[:2]), int(time[2:4]), int(time[4:6]))
    except ValueError as exc:
        raise Invalid('Invalid UTC date/time') from exc
    if kind != 'message':
        out['call'] = out['call'].upper(); out['mode'] = out['mode'].upper()
        if not re.fullmatch(r'[A-Z0-9/]{1,32}',out['call']) or not re.fullmatch(r'[A-Z0-9_-]{1,16}',out['mode']):
            raise Invalid('Invalid callsign or mode syntax')
        if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',out['freq']) or not Decimal('0') < Decimal(out['freq']) <= Decimal('1000000'):
            raise Invalid('Enter a positive frequency in MHz')
        if kind == 'qso' and any(not v.isascii() or '<' in v or '>' in v for v in out.values()):
            raise Invalid('QSO export subset requires ASCII without angle brackets')
        if kind == 'net' and out['status'] not in ('checked_in','checked_out','traffic','excused'):
            raise Invalid('Invalid net status')
    return out


def parse_adif(text):
    """Strict, bounded ASCII ADI subset. No silent field loss: reject unsupported records."""
    if not isinstance(text,str) or not text.isascii() or len(text)>50000:
        raise Invalid('ADI must be ASCII and at most 50,000 characters')
    pos=0; fields={}; rows=[]; header=False; seen_header=False
    text=text.strip()
    if not text.startswith('<'):
        pos=text.find('<')
        if pos<0: raise Invalid('Missing ADI tags')
        header=True
    while pos<len(text):
        if text[pos].isspace(): pos+=1; continue
        m=re.match(r'<([A-Za-z0-9_]+)(?::([0-9]{1,6})(?::[A-Za-z])?)?>',text[pos:])
        if not m: raise Invalid('Malformed ADI tag')
        pos+=m.end(); name=m[1].upper()
        if name=='EOH' and m[2] is None and not rows and not seen_header:
            if set(fields)&set(ADIF): raise Invalid('QSO fields before end of header')
            fields={}; header=False; seen_header=True; continue
        if name=='EOR' and m[2] is None and not header:
            if not fields: raise Invalid('Empty ADI record')
            if set(fields)-set(ADIF): raise Invalid('Unsupported ADI fields; export a supported subset first')
            rows.append(validate('qso',{v:fields.get(k,'') for k,v in ADIF.items()})); fields={}
            if len(rows)>IMPORT_LIMIT: raise Invalid('Too many ADI records')
            continue
        if m[2] is None or name in fields: raise Invalid('Missing length or duplicate ADI field')
        length=int(m[2]); end=pos+length
        if end>len(text): raise Invalid('Truncated ADI value')
        fields[name]=text[pos:end]; pos=end
    if fields or header or not rows: raise Invalid('Incomplete or empty ADI import')
    return rows


def export_adif(items):
    records=[]
    for item in items:
        if item['kind']!='qso': continue
        content=item['content']
        records.append(' '.join(f'<{k}:{len(content[v])}>{content[v]}' for k,v in ADIF.items() if content[v])+' <EOR>')
    return 'OpenRF local log\n<ADIF_VER:5>3.1.6 <PROGRAMID:6>OpenRF <EOH>\n'+'\n'.join(records)+'\n'


def _listing(db):
    items=[dict(row) for row in db.execute('SELECT * FROM ham_logbook ORDER BY id DESC LIMIT ?', (LIMIT,))]
    for item in items: item['content']=json.loads(item['content'])
    return dict(kind='HAM_LOCAL_LOGBOOK',items=items,limit=LIMIT,encrypted=False,adif=export_adif(items))


def listing(repo):
    with repo._connect() as db: return _listing(db)


def change(repo, body):
    if not isinstance(body,dict) or body.get('confirmed') is not True: raise Invalid('Confirm private unencrypted local storage')
    action=body.get('action'); common={'action','confirmed'}
    with repo._lock, repo._connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if action=='import' and set(body)==common|{'adif'}:
            rows=[('qso',c) for c in parse_adif(body['adif'])]
        elif action=='create' and set(body)==common|{'kind','content'}:
            rows=[(body['kind'],validate(body['kind'],body['content']))]
        elif action in ('update','delete') and set(body)==common|{'id','revision'}|({'kind','content'} if action=='update' else set()):
            ident,revision=body['id'],body['revision']
            if any(type(x) is not int or not 1<=x<=2**63-1 for x in (ident,revision)): raise Invalid('Invalid record reference')
            row=db.execute('SELECT * FROM ham_logbook WHERE id=?',(ident,)).fetchone()
            if not row or row['revision']!=revision: raise Invalid('Record changed or missing; reload')
            if action=='delete': db.execute('DELETE FROM ham_logbook WHERE id=?',(ident,))
            else:
                if body['kind']!=row['kind']: raise Invalid('Cannot change record type')
                db.execute('UPDATE ham_logbook SET content=?, revision=revision+1, updated_at_utc=? WHERE id=?',(json.dumps(validate(body['kind'],body['content'])),now_iso(),ident))
            return _listing(db)
        else: raise Invalid('Unsupported logbook operation')
        if db.execute('SELECT count(*) FROM ham_logbook').fetchone()[0]+len(rows)>LIMIT: raise Invalid('Logbook capacity exceeded')
        db.executemany('INSERT INTO ham_logbook(revision,kind,content,updated_at_utc) VALUES(1,?,?,?)',[(kind,json.dumps(content),now_iso()) for kind,content in rows])
        return _listing(db)
