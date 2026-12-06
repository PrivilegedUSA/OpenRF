"""Explicit, resumable, no-overwrite local Survival Library copies."""
from __future__ import annotations
from .request_errors import RequestValidationError
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import threading
import uuid
from . import survival_documents as docs
from .survival_library import utc
from .survival_portable import FORMAT

CHUNK = 1024 * 1024
MAX_FILES = 10000

class Paused(Exception): pass


def identity(st): return f'{st.st_dev}:{st.st_ino}'
def signature(st): return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def destination(library, value):
    if not isinstance(value,str) or not value.strip() or len(value)>4096:
        raise RequestValidationError('Choose an existing absolute destination directory')
    p=Path(value).expanduser()
    if not p.is_absolute() or p.resolve(strict=True)!=p or not p.is_dir() or p==Path(p.anchor):
        raise RequestValidationError('Choose a dedicated existing absolute directory without symbolic links')
    source=library.root()
    if not source or source==p or source in p.parents or p in source.parents:
        raise RequestValidationError('Source and destination must be separate, non-nested folders')
    db=library.db_path.resolve()
    if p in db.parents or identity(source.stat())==identity(p.stat()):
        raise RequestValidationError('Choose a dedicated folder, not the OpenRF database directory or its ancestor')
    return p,identity(p.stat())

@contextmanager
def parent_fd(rootfd, relative, create=False):
    parts=docs.parts(relative);fd=os.dup(rootfd)
    try:
        for name in parts[:-1]:
            if create:
                try:os.mkdir(name,mode=0o700,dir_fd=fd)
                except FileExistsError:pass
            nxt=os.open(name,docs.DIR_FLAGS,dir_fd=fd);os.close(fd);fd=nxt
        yield fd,parts[-1]
    finally:os.close(fd)


def exists(fd,name):
    try:return os.stat(name,dir_fd=fd,follow_symlinks=False)
    except FileNotFoundError:return None


def sync_dir(fd):
    os.fsync(fd)

class Migration:
    def __init__(self, library):
        self.library=library;self.lock=threading.RLock();self.stop_event=threading.Event();self.worker=None
        self.closed=False;self.progress=0;self.current='';self.phase='';self.job=None
        with library.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS migration_job (id INTEGER PRIMARY KEY CHECK(id=1), data TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS migration_files (position INTEGER PRIMARY KEY, data TEXT NOT NULL)')
            row=db.execute('SELECT data FROM migration_job WHERE id=1').fetchone()
            items=db.execute('SELECT data FROM migration_files ORDER BY position').fetchall()
        if row:
            self.job=json.loads(row[0]);self.job['files']=[json.loads(item[0]) for item in items]
            if self.job['state']=='running':
                self.job.update(state='paused',error='Interrupted by application restart; resume explicitly.');self._save()
    def _save(self,initial=False,position=None):
        with self.library.connect() as db:
            db.execute('INSERT OR REPLACE INTO migration_job VALUES (1,?)',(json.dumps({k:v for k,v in self.job.items() if k!='files'},ensure_ascii=True),))
            if initial:
                db.execute('DELETE FROM migration_files')
                db.executemany('INSERT INTO migration_files VALUES (?,?)',((i,json.dumps(f,ensure_ascii=True)) for i,f in enumerate(self.job['files'])))
            elif position is not None:
                db.execute('UPDATE migration_files SET data=? WHERE position=?',(json.dumps(self.job['files'][position],ensure_ascii=True),position))
    def status(self):
        with self.lock:
            if not self.job:return {'state':'idle'}
            j=self.job;done=[f for f in j['files'] if f.get('sha256')]
            return {'id':j['id'],'state':j['state'],'source':j['source'],'destination':j['destination'],
                    'file_count':len(j['files']),'completed':len(done),'total_bytes':sum(f['size'] for f in j['files']),
                    'completed_bytes':sum(f['size'] for f in done),'current_bytes':self.progress,'current_file':self.current,
                    'phase':self.phase,'error':j.get('error',''),'manifests':j.get('manifests',[]),
                    'identical':sum(f.get('result')=='identical' for f in done),'updated':j.get('updated')}
    def _snapshot(self,files,all_files):
        if type(all_files) is not bool or not isinstance(files,list) or (all_files and files):raise RequestValidationError('Choose selected files or all indexed files')
        with self.library.lock,docs.root_fd(self.library) as (root,fd,ident):
            rows={r['relative_path']:r for r in self.library.resources() if r['availability']=='present'}
            if all_files: selected=[{'file':r['relative_path'],'revision':r['revision']} for r in rows.values()]
            else:selected=files
            if not 1<=len(selected)<=MAX_FILES:raise RequestValidationError('Choose 1–10,000 present indexed resources')
            result=[];seen=set()
            for item in selected:
                if not isinstance(item,dict) or set(item)!={'file','revision'}:raise RequestValidationError('Invalid selection')
                name=item['file'];docs.parts(name);r=rows.get(name)
                if not r or name in seen or item['revision']!=r['revision']:raise RequestValidationError('Selection changed; rescan the library')
                seen.add(name)
                result.append({'file':name,'revision':r['revision'],'size':r['size_bytes'],'mtime':str(r['mtime_ns']),
                               'title':r['title'],'category':r['category'],'format':r['format']})
            return str(root),ident,result
    def preview(self,path,files,all_files):
        dest,ident=destination(self.library,path);source,srcident,items=self._snapshot(files,all_files)
        needed=0;possible=0;conflicts=[]
        fd=os.open(dest,docs.DIR_FLAGS)
        try:
            if identity(os.fstat(fd))!=ident:raise RequestValidationError('Destination changed')
            for f in items:
                try:
                    with parent_fd(fd,f['file']) as (parent,name):st=exists(parent,name)
                except FileNotFoundError:st=None
                except OSError:
                    conflicts.append(f['file']);continue
                if st is None:needed+=f['size']
                elif stat.S_ISREG(st.st_mode) and st.st_size==f['size']:possible+=1
                else:conflicts.append(f['file'])
            free=shutil.disk_usage(dest).free
        finally:os.close(fd)
        return {'source':source,'destination':str(dest),'destination_identity':ident,'source_identity':srcident,
                'file_count':len(items),'total_bytes':sum(f['size'] for f in items),'required_bytes':needed,'free_bytes':free,
                'possible_matches':possible,'conflicts':conflicts[:20],'conflict_count':len(conflicts),'fits':needed<=free,
                'token':hashlib.sha256(json.dumps([source,srcident,str(dest),ident,items],sort_keys=True).encode()).hexdigest()}
    def start(self,path,files,all_files,token):
        with self.lock:
            if self.closed:raise RequestValidationError('Migration service is shutting down')
            if self.job and self.job['state'] in ('running','paused','failed'):raise RequestValidationError('Resume or abandon the existing transfer first')
            p=self.preview(path,files,all_files)
            source,srcident,items=self._snapshot(files,all_files)
            check=hashlib.sha256(json.dumps([source,srcident,p['destination'],p['destination_identity'],items],sort_keys=True).encode()).hexdigest()
            if token!=p['token'] or token!=check:raise RequestValidationError('Preview changed; preview again')
            if p['conflict_count'] or not p['fits']:raise RequestValidationError('Resolve destination conflicts or insufficient space first')
            self.job={'id':uuid.uuid4().hex,'state':'paused','source':source,'source_identity':srcident,'destination':p['destination'],
                      'destination_identity':p['destination_identity'],'files':items,'manifests':[],'updated':utc()}
            self._save(initial=True);return self.resume()
    def resume(self):
        with self.lock:
            if self.closed:raise RequestValidationError('Migration service is shutting down')
            if not self.job or self.job['state'] not in ('paused','failed') or (self.worker and self.worker.is_alive()):raise RequestValidationError('No paused transfer ready to resume')
            self.stop_event.clear();self.job.update(state='running',error='',updated=utc());self._save()
            try:
                self.worker=threading.Thread(target=self._run,daemon=True,name='survival-migration');self.worker.start()
            except RuntimeError:
                self.worker=None;self.job.update(state='paused',error='Could not start transfer worker; resume explicitly.',updated=utc());self._save()
                raise RequestValidationError('Could not start transfer worker; resume explicitly') from None
            return self.status()
    def pause(self):
        with self.lock:
            if self.job and self.job['state']=='running':self.stop_event.set()
            return self.status()
    def abandon(self):
        with self.lock:
            if self.job and self.job['state']=='running':raise RequestValidationError('Pause and wait for the transfer before abandoning')
            if self.job and self.job['state'] in ('paused','failed'):
                self.job.update(state='abandoned',error='Partial files retained; no files were deleted.',updated=utc());self._save()
            return self.status()
    def close(self):
        with self.lock:
            self.closed=True;self.stop_event.set();worker=self.worker
        if worker and worker is not threading.current_thread():worker.join(timeout=5)
        return worker is None or not worker.is_alive()
    def _check(self,destfd):
        if self.stop_event.is_set():raise Paused()
        j=self.job;source=Path(j['source']);dest=Path(j['destination'])
        if (self.library.root()!=source or source.resolve()!=source or identity(source.stat())!=j['source_identity']
                or dest.resolve()!=dest or identity(dest.stat())!=j['destination_identity'] or identity(os.fstat(destfd))!=j['destination_identity']):
            raise ValueError('Source or destination changed; reconnect original storage and resume')
    def _advance(self,n,phase):
        with self.lock:self.progress=n;self.phase=phase
    def _hash(self,stream,destfd,phase):
        h=hashlib.sha256();n=0
        while True:
            self._check(destfd);chunk=stream.read(CHUNK)
            if not chunk:break
            h.update(chunk);n+=len(chunk);self._advance(n,phase)
        return h.hexdigest()
    def _copy(self,f,destfd):
        self._check(destfd)
        with docs.indexed(self.library,f['file'],f['revision'],allow_zim=True) as (src,row,ident), parent_fd(destfd,f['file'],True) as (parent,name):
            if ident!=self.job['source_identity']:raise ValueError('Source identity changed')
            original=signature(os.fstat(src.fileno()));st=exists(parent,name)
            part='.openrf-migration-'+self.job['id']+'-'+hashlib.sha256(f['file'].encode()).hexdigest()[:20]+'.part'
            def check_source():
                self._check(destfd)
                if signature(os.fstat(src.fileno()))!=original:raise ValueError('Source changed during transfer; rescan and start a new transfer')
            def check_parent():
                with parent_fd(destfd,f['file']) as (live,_):
                    if identity(os.fstat(live))!=identity(os.fstat(parent)):raise ValueError('Destination subdirectory changed')
            if st is not None:
                if not stat.S_ISREG(st.st_mode) or st.st_size!=f['size']:raise ValueError('Destination conflict: '+f['file'])
                with os.fdopen(os.open(name,docs.FILE_FLAGS,dir_fd=parent),'rb') as target:
                    before=signature(os.fstat(target.fileno()))
                    digest=self._hash(src,destfd,'hashing source');actual=self._hash(target,destfd,'verifying existing file')
                    check_source();check_parent()
                    after=os.stat(name,dir_fd=parent,follow_symlinks=False)
                    if digest!=actual or signature(after)!=before or signature(os.fstat(target.fileno()))!=before:raise ValueError('Destination conflict: '+f['file'])
                return digest,str(after.st_mtime_ns),'identical'
            # Private deterministic partial names permit restarting without trusting partial contents.
            flags=os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK
            try:out=os.open(part,flags|os.O_CREAT|os.O_EXCL,0o600,dir_fd=parent)
            except FileExistsError:out=os.open(part,flags,dir_fd=parent)
            with os.fdopen(out,'r+b',buffering=0) as target:
                initial=os.fstat(target.fileno())
                if not stat.S_ISREG(initial.st_mode) or initial.st_nlink!=1 or initial.st_size>f['size']:raise ValueError('Unsafe partial file: '+f['file'])
                if shutil.disk_usage(self.job['destination']).free<f['size']-initial.st_size:raise ValueError('Insufficient destination space')
                h=hashlib.sha256();n=0
                # Validate every byte of the saved prefix against the current source.
                while n<initial.st_size:
                    check_source();chunk=src.read(min(CHUNK,initial.st_size-n))
                    if not chunk or target.read(len(chunk))!=chunk:raise ValueError('Partial content differs; abandon and start a new transfer')
                    h.update(chunk);n+=len(chunk);self._advance(n,'checking partial prefix')
                try:
                    while n<f['size']:
                        check_source();chunk=src.read(min(CHUNK,f['size']-n))
                        if not chunk:raise ValueError('Source ended unexpectedly')
                        if target.write(chunk)!=len(chunk):raise OSError('Short write')
                        h.update(chunk);n+=len(chunk);self._advance(n,'copying')
                finally:os.fsync(target.fileno())
                check_source();target.seek(0);digest=h.hexdigest()
                if self._hash(target,destfd,'verifying copy')!=digest:raise ValueError('Copied file checksum mismatch')
                check_source();check_parent()
                os.utime(target.fileno(),ns=(original[3],original[3]));os.fsync(target.fileno())
                actual=os.fstat(target.fileno());named=exists(parent,part)
                if not named or signature(named)!=signature(actual) or actual.st_nlink!=1 or actual.st_size!=f['size']:raise ValueError('Partial file changed before publication')
                # Atomic publication without overwriting an existing destination.
                os.link(part,name,src_dir_fd=parent,dst_dir_fd=parent,follow_symlinks=False)
                os.unlink(part,dir_fd=parent);sync_dir(parent)
                return digest,str(actual.st_mtime_ns),'copied'
    def _manifests(self,destfd):
        j=self.job;names=[]
        # Existing portable v1 reader accepts 40 entries per manifest. Include actual destination timestamp.
        for i in range(0,len(j['files']),40):
            self._check(destfd);batch=j['files'][i:i+40]
            name=f'openrf-portable-{j["id"]}-{i//40+1:04d}.json'
            data=json.dumps({'format':FORMAT,'files':[{'file':f['file'],'size':f['size'],'mtime':f['dest_mtime'],'title':f['title'],'category':f['category']} for f in batch]},ensure_ascii=False,indent=2).encode()
            tmp='.'+name+'.part'
            if exists(destfd,name):
                with os.fdopen(os.open(name,docs.FILE_FLAGS,dir_fd=destfd),'rb') as stream:
                    if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode) or stream.read(len(data)+1)!=data:raise ValueError('Portable manifest conflict')
            else:
                # A crash can leave a manifest partial; only reuse an identical complete one.
                try:fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=destfd)
                except FileExistsError:
                    with os.fdopen(os.open(tmp,docs.FILE_FLAGS,dir_fd=destfd),'rb') as stream:
                        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode) or stream.read(len(data)+1)!=data:raise ValueError('Portable manifest partial conflict; remove the indicated partial after checking it: '+tmp)
                else:
                    with os.fdopen(fd,'wb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
                os.link(tmp,name,src_dir_fd=destfd,dst_dir_fd=destfd,follow_symlinks=False);os.unlink(tmp,dir_fd=destfd);sync_dir(destfd)
            names.append(name)
        return names
    def _run(self):
        destfd=None
        try:
            destfd=os.open(self.job['destination'],docs.DIR_FLAGS);self._check(destfd)
            for position,f in enumerate(self.job['files']):
                if f.get('sha256'):
                    with self.lock:self.current=f['file'];self.progress=0
                    digest,mtime,_=self._copy(f,destfd)
                    if digest!=f['sha256'] or mtime!=f['dest_mtime']:raise ValueError('Previously verified file changed: '+f['file'])
                    with self.lock:self.current='';self.progress=0
                    continue
                with self.lock:self.current=f['file'];self.progress=0
                digest,mtime,result=self._copy(f,destfd)
                # Restore non-private labels automatically for a later storage switch on this device.
                with self.library.connect() as db:
                    if f['format']!='zim' and (f['title'] or f['category']):
                        db.execute('INSERT OR IGNORE INTO document_metadata VALUES (?,?,?,?,?,?)',(self.job['destination'],self.job['destination_identity'],f['file'],f['title'],f['category'],''))
                with self.lock:
                    f.update(sha256=digest,dest_mtime=mtime,result=result);self.closed=False;self.progress=0;self.current='';self.job['updated']=utc();self._save(position=position)
            names=self._manifests(destfd)
            with self.lock:self.job.update(state='complete',manifests=names,error='',updated=utc());self._save()
        except (Paused,OSError,ValueError) as exc:
            with self.lock:self.job.update(state='paused' if isinstance(exc,Paused) else 'failed',error='Paused; resume explicitly.' if isinstance(exc,Paused) else str(exc),updated=utc());self._save()
        except Exception as exc:
            with self.lock:self.job.update(state='failed',error='Transfer failed: '+str(exc),updated=utc());self._save()
        finally:
            if destfd is not None:os.close(destfd)
            with self.lock:self.current='';self.progress=0;self.phase=''
