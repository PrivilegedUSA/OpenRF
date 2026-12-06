"""Resumable, verified, missing-state-only coverage transfers from an operator catalog."""
from __future__ import annotations
from .request_errors import RequestValidationError
import fcntl
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import threading
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from . import coverage_compact as compact
from . import coverage_manage as manage


class Paused(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def base_url(value):
    if not value: return None
    try:
        u = urlsplit(value)
        if (u.scheme != 'https' or not u.hostname or u.username or u.password or u.query or u.fragment
                or any(c.isspace() for c in value) or '\\' in value or any(x in ('.','..') for x in u.path.split('/'))):
            return None
        return value.rstrip('/')
    except ValueError:
        return None


def transport_ready(offer):
    return bool(offer and offer.get('sha256') and type(offer.get('download_bytes')) is int and offer['download_bytes']>0 and (
        (offer.get('compression','none')=='none' and offer['download_bytes']==offer['bytes']) or
        (offer.get('compression')=='gzip' and isinstance(offer.get('download_sha256'),str) and re.fullmatch(r'[a-f0-9]{64}',offer['download_sha256']))))


def present(folder,state):
    target=compact.compact_target(folder,state)
    return manage.recovery_dir(folder,state).exists() or target.exists() or target.is_symlink() or target.with_suffix('.active').exists() or target.with_suffix('.active').is_symlink() or bool(compact.originals(folder,state))


def fetch_pack(folder, state, offer, base, stop, report, opener=None, update=False):
    """An immutable hash-addressed raw or gzip SQLite object; verify before no-clobber publication."""
    from .coverage_downloads import NAMES
    if state not in NAMES or not transport_ready(offer) or not base_url(base): raise ValueError('Invalid coverage transfer')
    digest=offer['sha256']; installed=offer['bytes']; total=offer['download_bytes']
    compressed=offer.get('compression')=='gzip'
    wire_digest=offer['download_sha256'] if compressed else digest
    if not re.fullmatch(r'[a-f0-9]{64}',digest) or type(installed) is not int or installed<=0 or type(total) is not int or total<=0: raise ValueError('Invalid coverage artifact')
    folder=Path(folder)
    if folder.is_symlink() and not folder.exists(): raise ValueError('Coverage storage is disconnected')
    target=compact.compact_target(folder,state)
    expected=None
    if update:
        manage.guard(folder)
        _,old,expected=manage.manageable(folder,state)
        if offer['vintage']<=old['vintage']: return 'skipped'
    elif present(folder,state): return 'skipped'
    stage=target.parent/'.downloads'/f'{state}-{wire_digest}'
    staged=compact.compact_target(stage,state)
    staged.parent.mkdir(parents=True,exist_ok=True)
    wire=staged.with_suffix('.sqlite3.gz') if compressed else staged
    # Lock per state/hash across server instances; publication is additionally no-clobber.
    with (stage/'transfer.lock').open('a+b') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise ValueError('Another transfer is using this pack') from None
        if not update and present(folder,state): return 'skipped'
        def check():
            if stop.is_set(): raise Paused()
        if compressed:
            # Recover from interrupted unpacking; retain only resumable wire bytes.
            staged.with_suffix('.unpacking').unlink(missing_ok=True)
            staged.with_suffix('.active').unlink(missing_ok=True)
            staged.unlink(missing_ok=True)
        offset=wire.stat().st_size if wire.exists() else 0
        if offset>total: wire.unlink(); offset=0
        if shutil.disk_usage(wire.parent).free < total-offset+(installed if compressed else 0): raise ValueError('Not enough coverage-drive space')
        report('downloading',offset,total)
        check()
        if offset<total:
            url=f'{base}/{wire_digest}/{wire.name}'
            headers={'Accept-Encoding':'identity','User-Agent':'OpenRF/0.2.249'}
            if offset: headers['Range']=f'bytes={offset}-'
            open_request=opener or build_opener(NoRedirect()).open
            with open_request(Request(url,headers=headers),timeout=15) as response:
                status=response.status
                if response.headers.get('Content-Encoding','identity').lower()!='identity': raise ValueError('Unexpected transport encoding')
                if status==206 and offset:
                    if response.headers.get('Content-Range')!=f'bytes {offset}-{total-1}/{total}': raise ValueError('Invalid resumed response range')
                elif status==200:
                    if offset: offset=0
                    if shutil.disk_usage(wire.parent).free + (wire.stat().st_size if wire.exists() else 0)<total+(installed if compressed else 0): raise ValueError('Not enough space to restart transfer')
                else: raise ValueError('Unexpected download response')
                length=response.headers.get('Content-Length')
                if length is not None and length!=str(total-offset): raise ValueError('Unexpected response length')
                with wire.open('ab' if offset else 'wb') as out:
                    while offset<total:
                        check()
                        block=response.read(min(256*1024,total-offset))
                        if not block: raise OSError('Incomplete transfer; resume to retry')
                        out.write(block); offset+=len(block); report('downloading',offset,total)
                    if response.read(1):
                        out.close(); wire.unlink(missing_ok=True); raise ValueError('Response exceeds catalog size')
                    out.flush(); os.fsync(out.fileno())
        check(); report('hashing',total,total)
        h=hashlib.sha256()
        with wire.open('rb') as f:
            for block in iter(lambda:f.read(1024*1024),b''):
                check(); h.update(block)
        if h.hexdigest()!=wire_digest:
            wire.unlink(missing_ok=True); raise ValueError('Coverage checksum mismatch; invalid file discarded')
        if compressed:
            # Keep verified compressed bytes for retry; never expand beyond advertised size.
            if shutil.disk_usage(staged.parent).free < installed:
                raise ValueError('Not enough space to unpack coverage')
            tmp=staged.with_suffix('.unpacking')
            try:
                h=hashlib.sha256(); count=0
                with gzip.open(wire,'rb') as src, tmp.open('wb') as out:
                    while True:
                        check(); block=src.read(min(1024*1024,installed-count+1))
                        if not block: break
                        count+=len(block)
                        if count>installed: raise ValueError('Unpacked coverage exceeds catalog size')
                        h.update(block); out.write(block); report('unpacking',count,installed)
                    out.flush(); os.fsync(out.fileno())
                if count!=installed or h.hexdigest()!=digest:
                    raise ValueError('Unpacked coverage checksum or size mismatch')
                os.replace(tmp,staged)
            finally:
                tmp.unlink(missing_ok=True)
        report('validating',total,total)
        meta=compact.manifest(staged); compact.validate_manifest(meta,state)
        if meta['vintage']!=offer['vintage'] or meta['filing']!=offer['filing'] or sorted({p['carrier'] for p in meta['layers']})!=offer['carriers']:
            raise ValueError('Coverage metadata does not match catalog')
        compact.set_active(stage,state,True,standalone=True)
        check()
        if update:
            report('installing',total,total)
            result=manage.replace_pack(folder,state,staged,expected)
            if compressed: wire.unlink(missing_ok=True)
            return result
        # Atomic no-overwrite hard links, as used by the compiler. A concurrent
        # compiler may win the race; never replace its output. Marker stamp uses
        # the same inode, file name, mtime and device after linking.
        report('installing',total,total)
        with manage.mutation_lock(folder,state):
            if present(folder,state): return 'skipped'
            try: os.link(staged,target)
            except FileExistsError: return 'skipped'
            if compact.originals(folder,state): raise ValueError('Original packs appeared; new file left inactive for review')
            os.link(staged.with_suffix('.active'),target.with_suffix('.active'))
            if not compact.active_pack(folder,state,[]): raise ValueError('New file installed but activation needs review')
            staged.with_suffix('.active').unlink(missing_ok=True); staged.unlink(missing_ok=True)
        if compressed: wire.unlink(missing_ok=True)
        return 'installed'


class Manager:
    """One explicitly started queue, journaled on the coverage drive.

    A restarted process never automatically contacts the network. Resume checks
    the currently trusted catalog against the pinned artifact metadata.
    """
    pending = ('queued','downloading','hashing','unpacking','validating','installing','paused','failed')

    def __init__(self,folder):
        self.folder=Path(folder); self.lock=threading.Lock(); self.stop=threading.Event(); self.thread=None; self.closed=False
        self.job={'status':'idle','items':[]}; self.offers={}; self.base=None; self.cancel_requested=False
        self.owner=None; self.journal=None
        try: self._load()
        except (OSError,ValueError,TypeError,KeyError,AttributeError):
            self.job={'status':'review','items':[],'message':'Coverage queue journal unavailable; inspect local storage before starting another job.'}

    def _path(self):
        return compact.compact_target(self.folder,'06').parent/'.transfer-job.json'

    def _load(self):
        from .coverage_downloads import NAMES
        if self.folder.is_symlink() and not self.folder.exists(): raise RequestValidationError('Coverage storage disconnected')
        path=self._path()
        try:
            with path.open('rb') as f: raw=f.read(512*1024+1)
        except FileNotFoundError:
            self.job={'status':'idle','items':[]}; self.offers={}; self.base=None; return
        if len(raw)>512*1024: raise RequestValidationError('Coverage queue journal too large')
        record=json.loads(raw); job=record['job']; offers=record['offers']; base=record['base']
        if record.get('version')!=1 or job['status'] not in ('running','pausing','cancelling','paused','failed','complete','cancelled') or job['mode'] not in ('update','download') or not base_url(base) or not isinstance(job['items'],list) or not 1<=len(job['items'])<=51 or not isinstance(offers,dict): raise RequestValidationError('Invalid coverage queue journal')
        seen=set()
        for item in job['items']:
            state=item['state']; status=item['status']
            if state not in NAMES or state in seen or status not in self.pending+('installed','updated','skipped','cancelled') or any(type(item[k]) is not int or item[k]<0 for k in ('received','total')): raise RequestValidationError('Invalid queue item')
            seen.add(state)
            if status in self.pending and not transport_ready(offers.get(state)): raise RequestValidationError('Missing pinned offer')
        if not set(offers)<=seen: raise RequestValidationError('Invalid queue offers')
        if job['status'] in ('running','pausing','cancelling'):
            cancelled=job['status']=='cancelling'
            for item in job['items']:
                if item['status'] in self.pending: item['status']='cancelled' if cancelled else 'queued'
            job['status']='cancelled' if cancelled else 'paused'
            job['message']='Interrupted queue recovered. Partial bytes will be checked on explicit resume.' if not cancelled else 'Interrupted cancellation recovered; partial files retained.'
        self.job=job; self.offers=offers; self.base=base

    def _acquire(self):
        if self.closed or (self.thread and self.thread.is_alive()): raise RequestValidationError('A coverage transfer is already running or stopping')
        if self.folder.is_symlink() and not self.folder.exists(): raise RequestValidationError('Coverage storage disconnected')
        path=self._path(); path.parent.mkdir(parents=True,exist_ok=True)
        lock=(path.parent/'.transfer-job.lock').open('a+b')
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            lock.close(); raise RequestValidationError('Another OpenRF process owns the coverage queue') from None
        self.owner=lock; self.journal=path.resolve()
        try: self._load()
        except (ValueError,TypeError,KeyError,AttributeError) as exc:
            self._release(); raise RequestValidationError("Invalid coverage queue journal; manual review required") from exc
        except BaseException:
            self._release(); raise

    def _release(self):
        if self.owner: self.owner.close(); self.owner=None
        self.journal=None

    def _save(self):
        if not self.journal or self._path().resolve()!=self.journal or (self.folder.is_symlink() and not self.folder.exists()): raise OSError('Coverage storage changed')
        import tempfile
        fd,name=tempfile.mkstemp(prefix='.transfer-job-',dir=self.journal.parent)
        try:
            with os.fdopen(fd,'w') as out:
                json.dump(dict(version=1,job=self.job,offers=self.offers,base=self.base),out); out.flush(); os.fsync(out.fileno())
            os.replace(name,self.journal)
            # Directory sync may not be supported by all external/WSL filesystems.
            try:
                fd=os.open(self.journal.parent,os.O_RDONLY|os.O_DIRECTORY)
                try: os.fsync(fd)
                finally: os.close(fd)
            except OSError: pass
        finally: Path(name).unlink(missing_ok=True)

    def snapshot(self):
        with self.lock: return json.loads(json.dumps(self.job))

    def _inventory(self,update):
        from .coverage_downloads import inventory
        data=inventory(self.folder); base=base_url(os.environ.get('OPENRF_COVERAGE_BASE_URL'))
        if not data['downloads_enabled'] or not base: raise RequestValidationError('No authorized published coverage source configured')
        if update: manage.guard(self.folder)
        return {r['state']:r for r in data['states']},base

    def _launch(self,queue,update):
        self.job['status']='running'; self.job.pop('message',None); self.stop=threading.Event(); self.cancel_requested=False
        self._save()
        self.thread=threading.Thread(target=self._run,args=(queue,self.base,update),daemon=True); self.thread.start()

    def start(self,states,update=False):
        from .coverage_downloads import NAMES
        if not isinstance(states,list) or not states or len(states)>51 or any(not isinstance(s,str) or s not in NAMES for s in states) or len(set(states))!=len(states): raise RequestValidationError('Select valid unique state codes')
        with self.lock:
            self._acquire()
            try:
                if self.job['status'] in ('paused','failed'): raise RequestValidationError('Resume or cancel the saved queue before starting a new one')
                rows,base=self._inventory(update); queue=[]; items=[]; offers={}
                for s in states:
                    r=rows[s]; offer=r['offer']; ready=(r['can_update'] if update else r['status']=='missing') and transport_ready(offer)
                    item=dict(state=s,status='queued' if ready else 'skipped',received=0,total=offer['download_bytes'] if ready else 0,
                              message='' if ready else ('Existing coverage retained' if r['status']!='missing' else 'No downloadable pack in catalog'))
                    items.append(item)
                    if ready: queue.append((item,offer)); offers[s]=offer
                if not queue: raise RequestValidationError('No eligible newer packs selected' if update else 'No missing downloadable packs selected')
                self.job=dict(status='running',items=items,mode='update' if update else 'download'); self.offers=offers; self.base=base
                self._launch(queue,update)
            except BaseException:
                self._release(); raise
        return self.snapshot()

    def _finish_cancel(self):
        for item in self.job['items']:
            if item['status'] in self.pending: item['status']='cancelled'
        self.job['status']='cancelled'; self.job['message']='Cancelled. Installed packs and reusable partial files retained.'

    def _run(self,queue,base,update=False):
        try:
            for item,offer in queue:
                def report(status,n,total):
                    with self.lock:
                        previous=item['status']; item.update(status=status,received=n,total=total)
                        if previous!=status: self._save()
                try:
                    if self.stop.is_set(): raise Paused()
                    result=fetch_pack(self.folder,item['state'],offer,base,self.stop,report,update=True) if update else fetch_pack(self.folder,item['state'],offer,base,self.stop,report)
                    with self.lock: item['status']=result; self._save()
                except Paused:
                    with self.lock:
                        if self.cancel_requested: self._finish_cancel()
                        else: item['status']='paused'; self.job['status']='paused'
                        self._save()
                    return
                except Exception as exc:
                    with self.lock:
                        if self.cancel_requested: self._finish_cancel()
                        else:
                            item.update(status='failed',message=str(exc)[:160] if isinstance(exc,ValueError) else f'{type(exc).__name__}: transfer or installation failed; existing packs retained')
                            self.job['status']='failed'
                        self._save()
                    return
            with self.lock:
                if self.cancel_requested: self._finish_cancel()
                else: self.job['status']='complete'
                self._save()
        except OSError:
            with self.lock:
                self.job['status']='failed'; self.job['message']='Queue journal could not be saved; reconnect storage and review before resuming.'
        finally:
            with self.lock: self._release()

    def pause(self):
        with self.lock:
            if self.job['status']=='running':
                self.job['status']='pausing'; self.stop.set(); self._save()
        return self.snapshot()

    def cancel(self):
        with self.lock:
            if self.thread and self.thread.is_alive() and self.job['status'] in ('running','pausing','cancelling'):
                self.cancel_requested=True; self.stop.set(); self.job['status']='cancelling'; self._save()
            else:
                self._acquire()
                try:
                    if self.job['status'] not in ('paused','failed'): raise RequestValidationError('No unfinished queue to cancel')
                    self._finish_cancel(); self._save()
                finally: self._release()
        return self.snapshot()

    def resume(self):
        with self.lock:
            self._acquire()
            try:
                if self.job['status'] not in ('paused','failed'): raise RequestValidationError('No paused or failed transfer to resume')
                update=self.job['mode']=='update'; rows,base=self._inventory(update)
                if base!=self.base: raise RequestValidationError('Coverage source changed; cancel and review a new queue')
                queue=[]; resolved=[]
                for item in self.job['items']:
                    if item['status'] not in self.pending: continue
                    s=item['state']; r=rows[s]; offer=self.offers[s]
                    if r['status']=='active' and r['vintage']>=offer['vintage']:
                        resolved.append(item); continue
                    if r['offer']!=offer: raise RequestValidationError('Coverage catalog changed; cancel and review a new queue')
                    if not (r['can_update'] if update else r['status']=='missing'): raise RequestValidationError('Coverage inventory changed; review installed packs before retrying')
                    queue.append((item,offer))
                for item in resolved: item.update(status='skipped',message='An equal or newer active revision is already present')
                for item,_ in queue: item.update(status='queued',message='')
                if queue: self._launch(queue,update)
                else: self.job['status']='complete'; self.job.pop('message',None); self._save(); self._release()
            except BaseException:
                self._release(); raise
        return self.snapshot()

    def remove(self,state):
        with self.lock:
            self._acquire()
            try:
                if self.job['status'] in ('paused','failed'): raise RequestValidationError('Resume or cancel the saved queue before removing packs')
                if not isinstance(state,str): raise RequestValidationError('Invalid state')
                return {'state':state,'removed_bytes':manage.remove_pack(self.folder,state)}
            finally: self._release()

    def close(self):
        with self.lock: self.closed=True; self.stop.set()
        if self.thread: self.thread.join(timeout=1)
        return self.thread is None or not self.thread.is_alive()
