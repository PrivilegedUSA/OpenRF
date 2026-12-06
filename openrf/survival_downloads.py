"""Explicit, single-worker Kiwix downloads; persistent jobs and SHA-256 verification."""
from __future__ import annotations
from .request_errors import RequestValidationError
import hashlib
import ipaddress
import socket
import json
import os
from pathlib import Path
import re
import shutil
import stat
import threading
import time
import uuid
from urllib.parse import urlsplit
from urllib.error import HTTPError, URLError
import xml.etree.ElementTree as ET
from urllib.request import Request, build_opener, HTTPRedirectHandler
from .survival_catalog import acquisition, is_english
from .survival_library import utc
from . import survival_packs

ACTIVE = ('downloading', 'verifying', 'pausing', 'cancelling')
MIRROR = 'https://mirror.download.kiwix.org'
METADATA_HOSTS = ('https://lb.download.kiwix.org','https://download.kiwix.org')
OFFICIAL_HOSTS = (MIRROR,*METADATA_HOSTS)
NETWORK_ERRORS = (URLError, OSError, ValueError)
METALINK = '{urn:ietf:params:xml:ns:metalink}'

def metalink_info(raw, filename):
    if len(raw)>8*1024*1024 or b'\x00' in raw or re.search(br'<!\s*(DOCTYPE|ENTITY)',raw,re.I):
        raise ValueError('Invalid publisher Metalink metadata')
    root=ET.fromstring(raw)
    files=root.findall(METALINK+'file')
    if root.tag!=METALINK+'metalink' or len(files)!=1 or files[0].get('name')!=filename:
        raise ValueError('Publisher Metalink filename mismatch')
    file=files[0]
    length=file.findtext(METALINK+'size') or ''
    if not re.fullmatch(r'[0-9]{1,19}',length) or not 0<int(length)<2**63:
        raise ValueError('Invalid publisher Metalink size')
    hashes=[(h.text or '').strip().lower() for h in file.findall(METALINK+'hash') if h.get('type')=='sha-256']
    if len(hashes)!=1 or not re.fullmatch('[0-9a-f]{64}',hashes[0]):
        raise ValueError('Publisher Metalink lacks a valid full-file SHA-256')
    return int(length),hashes[0]

def metalink_mirrors(raw, filename):
    # Only publisher-supplied HTTPS URLs for the exact pinned archive.
    # No arbitrary user URLs, credentials, query strings, IPs or local names.
    metalink_info(raw, filename)
    urls=[]
    for node in ET.fromstring(raw).find(METALINK+'file').findall(METALINK+'url'):
        url=(node.text or '').strip()
        try:
            u=urlsplit(url); host=u.hostname or ''
            if (u.scheme!='https' or u.netloc!=host or '.' not in host
                    or not re.fullmatch(r'[a-z0-9.-]+',host)
                    or not re.search(r'[a-z]',host.split('.')[-1])
                    or host.endswith(('.local','.localhost','.internal','.test','.invalid'))
                    or u.query or u.fragment or len(url)>2048
                    or u.path.rsplit('/',1)[-1]!=filename
                    or not re.fullmatch(r'/[A-Za-z0-9_./~-]+',u.path)
                    or any(x in ('','.','..') for x in u.path.split('/')[1:])): continue
            if url not in urls: urls.append(url)
        except ValueError: continue
    return urls[:16]


def metalink_hash(raw, filename, size):
    actual,digest=metalink_info(raw,filename)
    if actual!=size: raise ValueError('Publisher Metalink size mismatch; refresh catalog')
    return digest

class ArchiveResponseMismatch(ValueError):
    pass


class OfficialRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urlsplit(newurl)
        if u.scheme != 'https' or u.netloc not in ('download.kiwix.org','mirror.download.kiwix.org','lb.download.kiwix.org') or not u.path.startswith('/zim/') or u.query or u.fragment:
            raise ValueError('Non-official redirect refused; try again later or import the archive manually')
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def official_open(url, headers=None):
    host=urlsplit(url).hostname
    if host not in {urlsplit(h).hostname for h in OFFICIAL_HOSTS}:
        # External mirrors are selected only from trusted publisher metadata.
        # Refuse non-public DNS answers; TLS validation remains enabled.
        addresses=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
        if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
            raise ValueError('Mirror resolved to a non-public address')
    return build_opener(OfficialRedirect()).open(Request(url, headers={'User-Agent':'OpenRF Survival Library','Accept-Encoding':'identity',**(headers or {})}), timeout=15)

def archive_url(item):
    source = item['acquisition_url']
    if acquisition(source) != item['filename'] or not acquisition(source):
        raise RequestValidationError('Invalid catalog archive URL')
    path = urlsplit(source).path.removesuffix('.meta4')
    if any(p in ('','.','..') for p in path.split('/')[1:]) or '%' in path or '\\' in path:
        raise RequestValidationError('Unsupported archive path')
    return MIRROR + path

class Downloads:
    def __init__(self, library, opener=official_open):
        self.library, self.opener = library, opener
        self.lock = threading.RLock()
        self.thread = None
        self.active = None
        self.stop = threading.Event()
        self.cancel = False
        self.closed = False
        with library.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS survival_downloads (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
            for row in db.execute('SELECT payload FROM survival_downloads').fetchall():
                job = json.loads(row[0])
                if job['state'] in ACTIVE:
                    job.update(state='paused', error='Interrupted by restart; resume explicitly', updated=utc())
                    db.execute('UPDATE survival_downloads SET payload=? WHERE id=?',(json.dumps(job),job['id']))

    def _save(self, job, **changes):
        job.update(changes, updated=utc())
        with self.library.connect() as db:
            db.execute('INSERT OR REPLACE INTO survival_downloads VALUES (?,?)',(job['id'],json.dumps(job)))

    def jobs(self):
        with self.library.connect() as db:
            rows = [json.loads(r[0]) for r in db.execute('SELECT payload FROM survival_downloads')]
        return sorted(rows,key=lambda j:j['updated'],reverse=True)

    def _dir(self, job):
        status = self.library.status()
        if status['storage'] != 'available' or status['root'] != job['root']:
            raise RequestValidationError('Original library storage unavailable; select the original folder')
        fd = os.open(job['root'], os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        s = os.fstat(fd)
        if f'{s.st_dev}:{s.st_ino}' != job['identity']:
            os.close(fd); raise RequestValidationError('Original storage identity changed')
        return fd

    def _check(self, job):
        fd = self._dir(job); os.close(fd)
        return not self.stop.is_set()

    def _job(self, ident):
        if not isinstance(ident,str): raise RequestValidationError('Download ID required')
        return next((j for j in self.jobs() if j['id']==ident),None)

    def start(self, ident):
        if not isinstance(ident,str) or len(ident)>200: raise RequestValidationError('Catalog ID required')
        with self.lock, self.library.lock:
            if self.closed or self.active: raise RequestValidationError('Another download is active; pause or finish it first')
            with self.library.connect() as db:
                row = db.execute('SELECT payload FROM catalog_cache WHERE id=1').fetchone()
            item = next((i for i in json.loads(row[0]) if i['id']==ident),None) if row else None
            if not item or not is_english(item) or not isinstance(item['size_bytes'],int) or item['size_bytes']<=0:
                raise RequestValidationError('Catalog entry with known size required')
            url = archive_url(item)
            status = self.library.status()
            if status['storage']!='available': raise RequestValidationError('Configure available storage first')
            root = Path(status['root'])
            if os.path.lexists(root/item['filename']): raise RequestValidationError('A file already exists at this destination; scan it instead')
            for old in self.jobs():
                if old['root']==str(root) and old['filename']==item['filename'] and old['state'] not in ('cancelled','complete'):
                    raise RequestValidationError('Existing download; use Resume or Cancel')
            if status['free_bytes'] < item['size_bytes'] + 16*1024*1024: raise RequestValidationError('Insufficient free storage (16 MiB reserve)')
            job = dict(id=uuid.uuid4().hex,catalog_id=ident,title=item['title'],filename=item['filename'],url=url,root=str(root),identity=self.library.identity(root),size_bytes=item['size_bytes'],received=0,sha256=None,state='paused',error=None)
            self._save(job)
            return self._launch(job)

    def pack_plan(self, packs, profile):
        with self.lock, self.library.lock:
            return self._pack_plan(packs, profile)

    def _pack_plan(self, packs, profile):
        with self.library.connect() as db:
            row = db.execute('SELECT refreshed,payload FROM catalog_cache WHERE id=1').fetchone()
        items, missing = survival_packs.select(json.loads(row['payload']) if row else [], packs, profile)
        status = self.library.status()
        root = status['root']
        available = status['storage']=='available'
        identity = self.library.identity(Path(root)) if available else None
        jobs = [j for j in self.jobs() if j['root']==root and j['state'] not in ('cancelled','complete')]
        indexed = self.library.resources() if available else []
        records=[]
        for item in items:
            state='storage_unavailable'
            if available:
                if any(r['format']=='zim' and r['availability']=='present' and Path(r['relative_path']).name==item['filename'] and r['size_bytes']==item['size_bytes'] for r in indexed):
                    state='local_match'
                elif os.path.lexists(Path(root)/item['filename']): state='destination_exists'
                elif any(j['filename']==item['filename'] for j in jobs): state='existing_job'
                else:
                    try: archive_url(item);state='ready'
                    except ValueError: state='unsupported_url'
            records.append({**item,'state':state})
        ready=[i for i in records if i['state']=='ready']
        pending=sum(j['size_bytes'] for j in jobs)  # conservative: includes bytes already in partials
        additional=sum(i['size_bytes'] for i in ready)
        enough=available and status['free_bytes']>=pending+additional+16*1024*1024
        token=hashlib.sha256(json.dumps([packs,profile,row['refreshed'] if row else None,root,identity,[(i['id'],i['filename'],i['size_bytes'],i['acquisition_url'],i['state']) for i in records],pending],sort_keys=True).encode()).hexdigest()
        return dict(packs=[{'id':k,'title':v[0]} for k,v in survival_packs.PACKS.items()],sources=survival_packs.SOURCES,resources=records,missing=missing,refreshed=row['refreshed'] if row else None,root=root,storage=status['storage'],free_bytes=status['free_bytes'],total_bytes=sum(i['size_bytes'] for i in records),additional_bytes=additional,pending_bytes=pending,can_stage=bool(ready and enough and not self.active and not self.closed),token=token)

    def stage_pack(self, packs, profile, token):
        """Persist the confirmed plan atomically. No transfer starts until Resume."""
        with self.lock, self.library.lock:
            plan=self._pack_plan(packs,profile)
            if token!=plan['token']: raise RequestValidationError('Pack plan changed; preview again')
            if not plan['can_stage']: raise RequestValidationError('No new archives, insufficient storage, or another transfer is active')
            root=Path(plan['root']);identity=self.library.identity(root)
            jobs=[]
            for item in plan['resources']:
                if item['state']!='ready': continue
                job=dict(id=uuid.uuid4().hex,catalog_id=item['id'],title=item['title'],filename=item['filename'],url=archive_url(item),root=str(root),identity=identity,size_bytes=item['size_bytes'],received=0,sha256=None,state='paused',error=None,updated=utc())
                jobs.append(job)
            with self.library.connect() as db:
                db.executemany('INSERT INTO survival_downloads VALUES (?,?)',[(j['id'],json.dumps(j)) for j in jobs])
            return {'staged':len(jobs),'jobs':jobs}

    def action(self, action, ident):
        with self.lock:
            job = self._job(ident)
            if not job: raise RequestValidationError('Unknown download')
            if action=='resume':
                if self.closed or self.active or job['state'] not in ('paused','error'): raise RequestValidationError('Download cannot resume now')
                fd=self._dir(job);os.close(fd)
                return self._launch(job)
            if action in ('pause','cancel') and self.active==ident:
                self.cancel = self.cancel or action=='cancel'
                self.stop.set()
                # Worker alone persists state while running, avoiding stale progress overwrites.
                return {'id':ident,'state':'cancelling' if self.cancel else 'pausing'}
            if action=='cancel' and job['state'] in ('paused','error'):
                fd=self._dir(job)
                try: self._discard(fd,job)
                finally: os.close(fd)
                self._save(job,state='cancelled',received=0,error=None)
                return job
            raise RequestValidationError('Action unavailable for this download')

    def _launch(self, job):
        self.active=job['id'];self.stop.clear();self.cancel=False
        self._save(job,state='downloading',error=None)
        self.thread=threading.Thread(target=self._run,args=(job.copy(),),daemon=True,name='survival-download')
        self.thread.start()
        return job

    @staticmethod
    def _partial(job): return '.openrf-download-'+job['id']+'.part'

    def _discard(self, fd, job):
        try: os.unlink(self._partial(job),dir_fd=fd)
        except FileNotFoundError: pass

    def _checksum(self, job):
        path=urlsplit(job['url']).path
        # Older jobs already contain a mirror URL. Derive official metadata URLs
        # from that same validated path without changing the archive edition.
        if archive_url({'acquisition_url':job['url'],'filename':job['filename']})!=job['url']:
            raise ValueError('Invalid stored archive URL')
        errors=[]
        for host in OFFICIAL_HOSTS:
            if self.stop.is_set(): raise ValueError('Transfer stopped')
            try:
                with self.opener(host+path+'.sha256') as response:
                    raw=response.read(4097)
                m=re.fullmatch(rb'([0-9a-fA-F]{64})(?:[ \t]+[^\r\n]+)?\s*',raw)
                if len(raw)>4096 or not m: raise ValueError('Invalid publisher SHA-256')
                return m[1].decode().lower()
            except NETWORK_ERRORS as exc:
                errors.append(f'{host}: {exc}')
        try: metadata=self._metadata(job)
        except ValueError as exc:
            raise ValueError('Publisher checksum unavailable. '+ '; '.join(errors)+ '; '+str(exc)) from exc
        if metadata is not None:
            size,digest,_=metadata
            self._reconcile_size(job,size,digest)
            return digest
        raise ValueError('Publisher checksum not found. '+ '; '.join(errors)+'. No unverified download started.')

    def _metadata(self,job):
        path=urlsplit(job['url']).path
        errors=[]
        for host in METADATA_HOSTS:
            if self.stop.is_set(): raise ValueError('Transfer stopped')
            try:
                with self.opener(host+path+'.meta4') as response:
                    raw=response.read(8*1024*1024+1)
                size,digest=metalink_info(raw,job['filename'])
                return size,digest,metalink_mirrors(raw,job['filename'])
            except HTTPError as exc:
                if exc.code not in (404,410): errors.append(f'{host}: {exc}')
            except (URLError,OSError,ValueError,ET.ParseError) as exc:
                errors.append(f'{host}: {exc}')
        if errors: raise ValueError('Metalink unavailable: '+'; '.join(errors))
        return None

    def _reconcile_size(self,job,size,digest):
        if job['sha256'] and job['sha256']!=digest:
            raise ValueError('Publisher checksum changed; cancel and start again')
        prior=job['size_bytes']
        if size==prior:return
        self._save(job,size_bytes=size,sha256=digest,catalog_size_bytes=job.get('catalog_size_bytes',prior))
        if size>prior+1024*1024:
            raise ValueError(f'Publisher corrected archive size from {prior} to {size} bytes. Review the new size and press Resume to approve it.')

    def _archive_response(self, job, headers, offset, mirrors=None):
        path=urlsplit(job['url']).path
        errors=[]; total=job['size_bytes']
        urls=[h+path for h in OFFICIAL_HOSTS] if mirrors is None else mirrors
        for url in urls:
            if self.stop.is_set(): raise ValueError('Transfer stopped')
            host=urlsplit(url).netloc
            try:
                response=self.opener(url,headers)
            except NETWORK_ERRORS as exc:
                errors.append(f'{host}: {exc}');continue
            try:
                if response.headers.get('Content-Encoding','identity').lower()!='identity': raise ValueError('Unexpected content encoding')
                if response.headers.get('Content-Type','').split(';')[0].strip().lower() in ('text/html','application/xhtml+xml','application/metalink4+xml','application/xml','text/xml','application/json','text/plain'): raise ValueError('Server returned a document instead of archive bytes')
                if offset and response.status!=206: raise ValueError('Server refused range resume; partial retained')
                if not offset and response.status!=200: raise ValueError(f'Unexpected download response HTTP {response.status}')
                if offset and response.headers.get('Content-Range')!=f'bytes {offset}-{total-1}/{total}': raise ValueError('Unexpected Content-Range; partial retained')
                length=response.headers.get('Content-Length')
                if length is not None and int(length)!=total-offset: raise ValueError(f'Unexpected archive length: expected {total-offset} bytes, server reported {length}')
                return response
            except (ValueError,TypeError) as exc:
                response.close();errors.append(f'{host}: {exc}')
        if errors: raise ArchiveResponseMismatch('No suitable archive response. '+ '; '.join(errors))
        raise ArchiveResponseMismatch('No suitable archive URLs. Partial retained.')

    def _run(self, job):
        fd=None
        try:
            fd=self._dir(job)
            expected=self._checksum(job)
            if job['sha256'] and expected!=job['sha256']: raise ValueError('Publisher checksum changed; cancel and start again')
            self._save(job,sha256=expected)
            if not self._check(job): return
            part=self._partial(job)
            flags=os.O_RDWR|os.O_NOFOLLOW|os.O_NONBLOCK
            try: pfd=os.open(part,flags|os.O_CREAT|os.O_EXCL,0o600,dir_fd=fd)
            except FileExistsError: pfd=os.open(part,flags,dir_fd=fd)
            with os.fdopen(pfd,'r+b') as out:
                st=os.fstat(out.fileno())
                if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1: raise ValueError('Unsafe partial file')
                offset=st.st_size; total=job['size_bytes']
                if offset>total: raise ValueError('Partial exceeds expected size; cancel and start again')
                if os.fstatvfs(fd).f_bavail*os.fstatvfs(fd).f_frsize < total-offset+16*1024*1024: raise ValueError('Insufficient free storage')
                self._save(job,received=offset)
                if offset<total:
                    headers={'Range':f'bytes={offset}-'} if offset else {}
                    try:
                        response=self._archive_response(job,headers,offset)
                    except ArchiveResponseMismatch as exc:
                        try: metadata=self._metadata(job)
                        except ValueError as meta_error:
                            raise ValueError(f'{exc}; {meta_error}') from meta_error
                        if metadata is None: raise exc
                        corrected,digest,mirrors=metadata
                        self._reconcile_size(job,corrected,digest)
                        total=job['size_bytes']
                        if offset>=total: raise ValueError('Partial is at or beyond corrected size; resume to verify or cancel if oversized')
                        if os.fstatvfs(fd).f_bavail*os.fstatvfs(fd).f_frsize < total-offset+16*1024*1024: raise ValueError('Insufficient free storage for corrected size')
                        try:
                            response=self._archive_response(job,headers,offset,mirrors or None)
                        except ArchiveResponseMismatch as mirror_error:
                            raise ValueError(f'{exc}; publisher mirror attempts: {mirror_error}') from mirror_error
                    with response:
                        out.seek(offset);last=time.monotonic()
                        while offset<total:
                            if not self._check(job): break
                            chunk=response.read(min(1024*1024,total-offset))
                            if not chunk: raise ValueError('Incomplete transfer; resume to continue')
                            out.write(chunk);offset+=len(chunk)
                            if time.monotonic()-last>=1:
                                out.flush();self._save(job,received=offset);last=time.monotonic()
                        out.flush();os.fsync(out.fileno());self._save(job,received=offset)
                if not self._check(job): return
                out.flush();os.fsync(out.fileno())
                self._save(job,state='verifying',received=total)
                out.seek(0);digest=hashlib.sha256()
                while True:
                    if not self._check(job): return
                    chunk=out.read(1024*1024)
                    if not chunk: break
                    digest.update(chunk)
                if digest.hexdigest()!=expected: raise ValueError('SHA-256 mismatch; cancel and restart. Archive not installed')
                with self.lock:
                    if not self._check(job): return
                    # Atomic no-overwrite publication. Fail closed if filesystem lacks hard links.
                    os.link(part,job['filename'],src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
                    os.unlink(part,dir_fd=fd)
                    self._save(job,state='complete',error=None,received=total)
            try: self.library.scan()
            except (ValueError,OSError): pass  # completed archive remains on disk; manual scan available
        except Exception as exc:
            received=job['received']
            if fd is not None:
                try:
                    partial=os.stat(self._partial(job),dir_fd=fd,follow_symlinks=False)
                    if stat.S_ISREG(partial.st_mode): received=partial.st_size
                except OSError: pass
            self._save(job,state='error',received=received,error=f'{type(exc).__name__}: {str(exc)[:1600]}')
        finally:
            with self.lock:
                if self.stop.is_set() and job['state']!='complete':
                    if self.cancel and fd is not None:
                        try:
                            self._discard(fd,job);self._save(job,state='cancelled',received=0,error=None)
                        except OSError as exc: self._save(job,state='error',error=str(exc))
                    else: self._save(job,state='paused',error=None)
                if fd is not None: os.close(fd)
                self.active=None

    def close(self):
        with self.lock:
            self.closed=True;self.stop.set();thread=self.thread
        if thread: thread.join(timeout=2)
        return thread is None or not thread.is_alive()
