"""Portable index manifest, no automatic copying or overwrite of content."""
from __future__ import annotations
from .request_errors import RequestValidationError
import re
from .survival_sharing import selections, MAX_FILES
from . import survival_documents as documents
from .survival_library import document_revision

FORMAT='openrf-survival-portable-v1'

def export(library,files):
    with library.lock:
        chosen=selections(library,files)
        by_name={r['relative_path']:r for r in library.resources()}
        return {'format':FORMAT,'files':[{'file':f['file'],'size':f['size'],'mtime':f['mtime'],'title':by_name[f['file']]['title'],'category':by_name[f['file']]['category']} for f in chosen]}

def restore(library,manifest):
    if not isinstance(manifest,dict) or set(manifest)!={'format','files'} or manifest['format']!=FORMAT or not isinstance(manifest['files'],list) or not 1<=len(manifest['files'])<=MAX_FILES:
        raise RequestValidationError('Invalid portable manifest')
    seen=set()
    for f in manifest['files']:
        if not isinstance(f,dict) or set(f)!={'file','size','mtime','title','category'}:raise RequestValidationError('Invalid portable entry')
        documents.parts(f['file'])
        if f['file'] in seen or type(f['size']) is not int or not 0<=f['size']<2**63 or not isinstance(f['mtime'],str) or not re.fullmatch(r'-?[0-9]{1,20}',f['mtime']) or not isinstance(f['title'],str) or len(f['title'])>160 or f['category'] not in ('',*documents.CATEGORIES):raise RequestValidationError('Invalid portable metadata')
        seen.add(f['file'])
    with library.lock,documents.root_fd(library) as (root,fd,identity):
        indexed={r['relative_path']:r for r in library.resources()};results=[];inserts=[]
        for f in manifest['files']:
            row=indexed.get(f['file']);state='not_indexed_or_changed'
            if row and row['availability']=='present' and row['size_bytes']==f['size'] and str(row['mtime_ns'])==f['mtime']:
                try:
                    with documents.indexed(library,f['file'],row['revision'],allow_zim=True):pass
                except (ValueError,OSError):pass
                else:
                    state='matched'
                    if row['format']!='zim' and (f['title'] or f['category']):
                        inserts.append((str(root),identity,f['file'],f['title'],f['category'],''));state='metadata_added_or_existing_kept'
            results.append({'file':f['file'],'state':state})
        with library.connect() as db:
            db.executemany('INSERT OR IGNORE INTO document_metadata VALUES (?,?,?,?,?,?)',inserts)
        return {'files':results,'notice':'Filename, size and timestamp matching only; no content integrity proof. Existing metadata and files are never overwritten.'}
