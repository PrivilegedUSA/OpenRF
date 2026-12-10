"""Bounded local document readers and explicit no-overwrite personal imports."""
from __future__ import annotations
from .request_errors import RequestValidationError
from contextlib import contextmanager
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
import os
import posixpath
import shutil
import stat
import uuid
import zipfile
import xml.etree.ElementTree as ET
from urllib.parse import unquote, urlsplit
from .survival_library import FORMATS, DOWNLOAD_ONLY, utc, document_revision

MAX_IMPORT = 256 * 1024**2
MAX_TEXT = 2 * 1024**2
MEDIA = {'.pdf':'application/pdf', '.mp4':'video/mp4', '.webm':'video/webm', '.m4v':'video/mp4',
         '.mp3':'audio/mpeg', '.wav':'audio/wav', '.ogg':'audio/ogg', '.oga':'audio/ogg',
         '.m4a':'audio/mp4', '.flac':'audio/flac', '.opus':'audio/ogg'}
CATEGORIES = ('General','Emergency','Medical','Repair','Radio & communications','Food & agriculture','Power & solar','Education','Other')
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


def parts(relative):
    if not isinstance(relative,str) or not relative or len(relative)>4096 or '\\' in relative or any(ord(c)<32 for c in relative):
        raise RequestValidationError('Invalid library filename')
    p=PurePosixPath(relative)
    if p.is_absolute() or any(x in ('','.','..') for x in relative.split('/')):
        raise RequestValidationError('Invalid library filename')
    return p.parts

@contextmanager
def root_fd(library):
    root=library.root()
    if root is None or library.status()['storage']!='available':
        raise RequestValidationError('Library storage unavailable')
    with library.connect() as db:
        identity=db.execute("SELECT value FROM settings WHERE key='identity'").fetchone()
    fd=os.open(root,DIR_FLAGS)
    try:
        st=os.fstat(fd)
        if not identity or identity[0]!=f'{st.st_dev}:{st.st_ino}' or root.resolve()!=root:
            raise RequestValidationError('Library storage changed')
        yield root,fd,identity[0]
    finally: os.close(fd)

@contextmanager
def indexed(library,relative,revision=None,*,allow_zim=False):
    pathparts=parts(relative)
    with library.lock, root_fd(library) as (root,rootfd,identity):
        with library.connect() as db:
            row=db.execute('SELECT * FROM resources WHERE root=? AND relative_path=?',(str(root),relative)).fetchone()
        if not row or row['availability']!='present' or (row['format']=='zim' and not allow_zim):
            raise RequestValidationError('Select a present indexed personal document')
        if revision is not None and revision!=document_revision(str(root),identity,relative,row['size_bytes'],row['mtime_ns']):
            raise RequestValidationError('Document selection changed; refresh inventory')
        fd=os.dup(rootfd)
        try:
            for name in pathparts[:-1]:
                nxt=os.open(name,DIR_FLAGS,dir_fd=fd);os.close(fd);fd=nxt
            filefd=os.open(pathparts[-1],FILE_FLAGS,dir_fd=fd)
            try:
                st=os.fstat(filefd)
                if not stat.S_ISREG(st.st_mode) or (st.st_size,st.st_mtime_ns)!=(row['size_bytes'],row['mtime_ns']):
                    raise RequestValidationError('File changed or unavailable; rescan')
                stream=os.fdopen(filefd,'rb');filefd=None
            finally:
                if filefd is not None: os.close(filefd)
        finally: os.close(fd)
    # Keep the already validated descriptor, not a path reopened during streaming.
    with stream: yield stream,dict(row),identity

class TextHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.out=[];self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style','template','noscript','head'): self.skip+=1
        elif not self.skip and tag in ('p','div','br','li','h1','h2','h3','h4','tr','section','article','blockquote'): self.out.append('\n')
    def handle_endtag(self,tag):
        if tag in ('script','style','template','noscript','head'): self.skip=max(0,self.skip-1)
        elif not self.skip and tag in ('p','div','li','tr','section','article'): self.out.append('\n')
    def handle_data(self,data):
        if not self.skip:self.out.append(data)

def html_text(raw):
    parser=TextHTML();parser.feed(raw.decode('utf-8-sig',errors='replace'));parser.close()
    return ''.join(parser.out).strip()

def bounded_member(z,name,limit=MAX_TEXT):
    info=z.getinfo(name)
    if info.file_size>limit or info.flag_bits&1: raise RequestValidationError('EPUB member too large or encrypted')
    with z.open(info) as f: return f.read(limit+1)

def xml(raw):
    # Decode first to reject declarations regardless of ASCII-compatible byte layout.
    s=raw.decode('utf-8-sig')
    if '<!DOCTYPE' in s.upper() or '<!ENTITY' in s.upper():raise RequestValidationError('Unsupported EPUB XML declaration')
    return ET.fromstring(s)

def member(base,href):
    u=urlsplit(href)
    if u.scheme or u.netloc or u.query: raise RequestValidationError('External EPUB references are not supported')
    p=posixpath.normpath(posixpath.join(base,unquote(u.path)))
    parts(p)
    return p

def epub(stream,chapter):
    try:
        if os.fstat(stream.fileno()).st_size>64*1024**2:raise RequestValidationError('EPUB preview limit is 64 MiB')
        with zipfile.ZipFile(stream) as z:
            if len(z.infolist())>10000 or len(set(z.namelist()))!=len(z.infolist()): raise RequestValidationError('Unsupported EPUB archive structure')
            container=xml(bounded_member(z,'META-INF/container.xml',65536))
            opf=container.find('.//{*}rootfile').attrib['full-path'];parts(opf)
            package=xml(bounded_member(z,opf))
            manifest={e.get('id'):e for e in package.findall('./{*}manifest/{*}item')}
            spine=[]
            for e in package.findall('./{*}spine/{*}itemref'):
                item=manifest.get(e.get('idref'))
                if item is not None and item.get('media-type') in ('application/xhtml+xml','text/html'):
                    spine.append(member(posixpath.dirname(opf),item.attrib['href']))
            if not spine or len(spine)>1000 or not 0<=chapter<len(spine):raise RequestValidationError('EPUB chapter unavailable')
            return {'text':html_text(bounded_member(z,spine[chapter])),'chapter':chapter,'chapters':len(spine),'mode':'epub'}
    except (zipfile.BadZipFile,KeyError,AttributeError,ET.ParseError,UnicodeError,RuntimeError,NotImplementedError) as e:
        raise RequestValidationError('Unsupported or damaged EPUB') from e

def preview(library,relative,chapter=0,revision=None):
    with indexed(library,relative,revision) as (stream,row,_):
        fmt=row['format']
        if fmt in DOWNLOAD_ONLY:raise RequestValidationError('Transfer file is download-only; use a compatible reader')
        if fmt=='epub':return epub(stream,chapter)
        if fmt in ('text','html'):
            raw=stream.read(MAX_TEXT+1);truncated=len(raw)>MAX_TEXT;raw=raw[:MAX_TEXT]
            return {'mode':fmt,'text':html_text(raw) if fmt=='html' else raw.decode('utf-8-sig',errors='replace'),'truncated':truncated}
        suffix=Path(relative).suffix.lower()
        if suffix not in MEDIA:raise RequestValidationError('No reader for this format')
        if fmt=='pdf' and not stream.read(5).startswith(b'%PDF-'):raise RequestValidationError('File does not have a PDF header')
        return {'mode':fmt,'mime':MEDIA[suffix]}

def byte_range(header,size):
    import re
    if not header:return 0,size-1
    m=re.fullmatch(r'bytes=([0-9]{0,20})-([0-9]{0,20})',header)
    if not m or not size or not any(m.groups()):raise RequestValidationError('Invalid byte range')
    a,b=m.groups()
    if not a:
        if int(b)==0:raise RequestValidationError('Invalid byte range')
        return max(0,size-int(b)),size-1
    start=int(a);end=min(int(b),size-1) if b else size-1
    if start>=size or end<start:raise RequestValidationError('Invalid byte range')
    return start,end

def import_file(library,name,length,source):
    if len(parts(name))!=1 or len(name.encode('utf-8'))>240 or name.startswith('.') or name.endswith((' ','.')):
        raise RequestValidationError('Choose a simple filename')
    fmt=FORMATS.get(Path(name).suffix.lower())
    if not fmt or fmt=='zim':raise RequestValidationError('Unsupported personal file format')
    if not 0<length<=MAX_IMPORT:raise RequestValidationError('Import limit is 256 MiB per file; copy larger files into the library folder and scan')
    if not library.lock.acquire(blocking=False):raise RequestValidationError('Library busy; retry after current operation')
    try:
        with root_fd(library) as (root,fd,identity):
            if shutil.disk_usage(root).free<length+16*1024**2:raise RequestValidationError('Insufficient free space')
            try:
                os.stat(name,dir_fd=fd,follow_symlinks=False)
            except FileNotFoundError:pass
            else:raise RequestValidationError('Filename already exists; choose a different name')
            temp='.openrf-import-'+uuid.uuid4().hex+'.part'
            out=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
            try:
                with os.fdopen(out,'wb') as target:
                    remaining=length
                    while remaining:
                        data=source.read(min(65536,remaining))
                        if not data:raise RequestValidationError('Import interrupted')
                        target.write(data);remaining-=len(data)
                    target.flush();os.fsync(target.fileno());st=os.fstat(target.fileno())
                if library.status()['storage']!='available' or library.identity(root)!=identity:raise RequestValidationError('Storage changed during import')
                try:os.link(temp,name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
                except FileExistsError as e:raise RequestValidationError('Filename already exists; choose a different name') from e
                with library.connect() as db:
                    db.execute('INSERT OR REPLACE INTO resources VALUES (?,?,?,?,?,?,?)',(str(root),name,fmt,st.st_size,st.st_mtime_ns,'present',utc()))
            finally:os.unlink(temp,dir_fd=fd)
        return {'relative_path':name,'format':fmt,'size_bytes':length}
    finally:library.lock.release()

def set_metadata(library,relative,title,category,notes,revision=None):
    if not isinstance(title,str) or len(title)>160 or not isinstance(notes,str) or len(notes)>1000 or category not in ('',*CATEGORIES):raise RequestValidationError('Invalid document metadata')
    with library.lock, indexed(library,relative,revision) as (_,row,identity), library.connect() as db:
        db.execute('INSERT OR REPLACE INTO document_metadata VALUES (?,?,?,?,?,?)',(row['root'],identity,relative,title.strip(),category,notes.strip()))
    return {'saved':True}
