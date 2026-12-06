"""Opt-in local snapshots of completed AI reference answers; no inference or network."""
from .request_errors import RequestValidationError
import hashlib
import json
import re
from .survival_library import utc

LIMIT = 500
MAX_BYTES = 256 * 1024


def _db(library):
    if library is None:
        raise RequestValidationError('Local library database unavailable')
    return library.connect()


def _init(db):
    db.execute('CREATE TABLE IF NOT EXISTS ai_saved_answers (id TEXT PRIMARY KEY, saved_at TEXT NOT NULL, question TEXT NOT NULL, model TEXT NOT NULL, result TEXT NOT NULL)')


def _enabled(db):
    row = db.execute("SELECT value FROM settings WHERE key='ai_auto_save'").fetchone()
    return bool(row and row['value'] == '1')


def listing(library):
    with _db(library) as db:
        _init(db)
        rows = db.execute('SELECT id,saved_at,question,model FROM ai_saved_answers ORDER BY saved_at DESC,id DESC').fetchall()
        return {'auto_save': _enabled(db), 'items': [dict(row) for row in rows], 'limit': LIMIT}


def _save(db, question, model, result):
    if not isinstance(question,str) or not question.strip() or len(question)>1000 or not isinstance(model,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}',model):
        raise RequestValidationError('Invalid saved question or model')
    if not isinstance(result,dict) or result.get('state')!='answered' or not isinstance(result.get('answer'),str) or not result['answer'].strip() or len(result['answer'])>16000:
        raise RequestValidationError('Only completed AI answers can be saved')
    sources=result.get('sources')
    if not isinstance(sources,list) or not 1<=len(sources)<=6:
        raise RequestValidationError('Invalid saved sources')
    for source in sources:
        if not isinstance(source,dict) or not all(isinstance(source.get(k),str) for k in ('id','title','text','kind')) or source['kind'] not in ('document','handbook','zim'):
            raise RequestValidationError('Invalid saved source')
    notices=result.get('notices',[])
    if not isinstance(notices,list) or any(not isinstance(n,str) for n in notices):
        raise RequestValidationError('Invalid saved notices')
    clean={k:result[k] for k in ('state','answer','sources','citation_warning','notices','notice') if k in result}
    try:
        encoded=json.dumps(clean,ensure_ascii=True,sort_keys=True,allow_nan=False)
    except (ValueError, TypeError):
        raise RequestValidationError('Invalid saved answer content') from None
    if len(encoded.encode())>MAX_BYTES:
        raise RequestValidationError('Saved answer exceeds storage limit')
    ident=hashlib.sha256(json.dumps([question,model,encoded],ensure_ascii=True).encode()).hexdigest()
    if db.execute('SELECT 1 FROM ai_saved_answers WHERE id=?',(ident,)).fetchone():
        return ident
    if db.execute('SELECT count(*) FROM ai_saved_answers').fetchone()[0]>=LIMIT:
        raise RequestValidationError('Saved answer limit reached; delete an older answer first')
    db.execute('INSERT INTO ai_saved_answers VALUES (?,?,?,?,?)',(ident,utc(),question,model,encoded))
    return ident


def auto_save(library,question,model,result):
    if result.get('state')!='answered': return None
    if library is None: return None
    with library.lock, _db(library) as db:
        _init(db)
        if _enabled(db): return _save(db,question,model,result)
    return None


def action(library, name, body):
    if not isinstance(body,dict) or body.get('confirm') is not True:
        raise RequestValidationError('Explicit local history action required')
    keys={'save':{'question','model','result'},'settings':{'auto_save'},'open':{'id'},'delete':{'id'}}
    if name not in keys or set(body)!=keys[name]|{'confirm'}:
        raise RequestValidationError('Invalid history request')
    if library is None: raise RequestValidationError('Local library database unavailable')
    with library.lock, _db(library) as db:
        _init(db)
        if name=='settings':
            if type(body['auto_save']) is not bool: raise RequestValidationError('Choose on or off')
            db.execute("INSERT OR REPLACE INTO settings VALUES ('ai_auto_save',?)",('1' if body['auto_save'] else '0',))
            return {'auto_save':_enabled(db)}
        if name=='save': return {'id':_save(db,body['question'],body['model'],body['result'])}
        ident=body['id']
        if not isinstance(ident,str) or not re.fullmatch('[0-9a-f]{64}',ident): raise RequestValidationError('Invalid saved answer ID')
        if name=='delete':
            db.execute('DELETE FROM ai_saved_answers WHERE id=?',(ident,))
            return {'deleted':ident}
        row=db.execute('SELECT * FROM ai_saved_answers WHERE id=?',(ident,)).fetchone()
        if row is None: raise RequestValidationError('Saved answer no longer exists')
        item=dict(row);item['result']=json.loads(item['result']);return item
