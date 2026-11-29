"""Resumable, verified, missing-state-only coverage transfers from an operator catalog."""
from __future__ import annotations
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
            headers={'Accept-Encoding':'identity','User-Agent':'OpenRF/0.2.246'}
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
    def __init__(self,folder):
        self.folder=Path(folder); self.lock=threading.Lock(); self.stop=threading.Event(); self.thread=None; self.closed=False
        self.job={'status':'idle','items':[]}

    def snapshot(self):
        with self.lock: return json.loads(json.dumps(self.job))

    def start(self,states,update=False):
        from .coverage_downloads import inventory, NAMES
        if not isinstance(states,list) or not states or len(states)>51 or any(not isinstance(s,str) or s not in NAMES for s in states) or len(set(states))!=len(states): raise ValueError('Select valid unique state codes')
        with self.lock:
            if self.closed or (self.thread and self.thread.is_alive()): raise ValueError('A coverage transfer is already running or stopping')
            data=inventory(self.folder)
            base=base_url(os.environ.get('OPENRF_COVERAGE_BASE_URL'))
            if not data['downloads_enabled'] or not base: raise ValueError('No authorized published coverage source configured')
            if update: manage.guard(self.folder)
            rows={r['state']:r for r in data['states']}; queue=[]; items=[]
            for s in states:
                r=rows[s]; offer=r['offer']; ready=(r['can_update'] if update else r['status']=='missing') and transport_ready(offer)
                item=dict(state=s,status='queued' if ready else 'skipped',received=0,total=offer['download_bytes'] if ready else 0,
                          message='' if ready else ('Existing coverage retained' if r['status']!='missing' else 'No downloadable pack in catalog'))
                items.append(item)
                if ready: queue.append((item,offer))
            if not queue: raise ValueError('No eligible newer packs selected' if update else 'No missing downloadable packs selected')
            self.job=dict(status='running',items=items,mode='update' if update else 'download'); self.stop=threading.Event()
            self.thread=threading.Thread(target=self._run,args=(queue,base,update),daemon=True); self.thread.start()
        return self.snapshot()

    def _run(self,queue,base,update=False):
        for item,offer in queue:
            def report(status,n,total):
                with self.lock: item.update(status=status,received=n,total=total)
            try:
                if self.stop.is_set(): raise Paused()
                result=fetch_pack(self.folder,item['state'],offer,base,self.stop,report,update=True) if update else fetch_pack(self.folder,item['state'],offer,base,self.stop,report)
                with self.lock: item['status']=result
            except Paused:
                with self.lock: item['status']='paused'; self.job['status']='paused'
                return
            except Exception as exc:
                # Avoid returning URLs, local paths or HTTP credentials in diagnostics.
                with self.lock:
                    item.update(status='failed',message=str(exc)[:160] if isinstance(exc,ValueError) else f'{type(exc).__name__}: transfer or installation failed; existing packs retained')
                    self.job['status']='failed'
                return
        with self.lock: self.job['status']='complete'

    def pause(self):
        with self.lock:
            if self.job['status']=='running': self.stop.set(); self.job['status']='pausing'
        return self.snapshot()

    def resume(self):
        with self.lock:
            if self.job['status'] not in ('paused','failed'): raise ValueError('No paused or failed transfer to resume')
            states=[i['state'] for i in self.job['items'] if i['status'] in ('paused','failed','queued')]
            update=self.job.get('mode')=='update'
        return self.start(states,update=update)

    def remove(self,state):
        with self.lock:
            if self.closed or (self.thread and self.thread.is_alive()): raise ValueError('Finish or pause the current coverage transfer first')
            if not isinstance(state,str): raise ValueError('Invalid state')
            return {'state':state,'removed_bytes':manage.remove_pack(self.folder,state)}

    def close(self):
        with self.lock: self.closed=True; self.stop.set()
        if self.thread: self.thread.join(timeout=1)
