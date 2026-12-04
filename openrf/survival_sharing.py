"""Explicit, temporary, read-only LAN sharing. No access to OpenRF API or state."""
from __future__ import annotations
import base64
import hmac
import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import ssl
import threading
import time
from urllib.parse import quote, urlsplit
from .survival_guest_zim import GuestZim
from .survival_kiwix import native_kiwix_enabled
from .survival_qr import connection_qr
from . import survival_tls
from . import survival_documents as documents
from .survival_library import document_revision

MAX_FILES = 40
NETWORKS = tuple(ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','127.0.0.0/8'))

def private_address(value):
    if not isinstance(value,str):raise ValueError('Enter a specific local IPv4 address')
    try: address = ipaddress.IPv4Address(value)
    except (ValueError, TypeError): raise ValueError('Enter a specific local IPv4 address') from None
    if not any(address in n for n in NETWORKS): raise ValueError('Use a private LAN IPv4 or loopback address, not a wildcard or public address')
    return str(address)

def local_addresses():
    """Read assigned IPv4 addresses only; no external probe or network changes."""
    import subprocess,json
    result=['127.0.0.1']
    try:
        data=json.loads(subprocess.check_output(['ip','-j','-4','address','show','up'],timeout=2,stderr=subprocess.DEVNULL))
        for interface in data:
            for row in interface.get('addr_info',[]):
                try:address=private_address(row.get('local'))
                except ValueError:continue
                if address not in result:result.append(address)
    except (OSError,subprocess.SubprocessError,ValueError,TypeError,AttributeError):pass
    return result

def file_identity(stream):
    s=os.fstat(stream.fileno()); return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def selections(library, files):
    if not isinstance(files,list) or not 1 <= len(files) <= MAX_FILES: raise ValueError('Select 1–40 indexed files')
    result=[];seen=set()
    with library.lock:
        for item in files:
            if not isinstance(item,dict) or set(item)!={'file','revision'} or not isinstance(item['revision'],str): raise ValueError('Invalid file selection')
            relative=item['file'];documents.parts(relative)
            if relative in seen: raise ValueError('Duplicate file selection')
            seen.add(relative)
            with documents.indexed(library,relative,item['revision'],allow_zim=True) as (stream,row,identity):
                result.append({'file':relative,'revision':item['revision'],'fingerprint':file_identity(stream),'root':row['root'],'identity':identity,'size':row['size_bytes'],'mtime':str(row['mtime_ns']),'format':row['format']})
    return result

class GuestServer(ThreadingHTTPServer):
    daemon_threads=True
    block_on_close=False
    allow_reuse_address=False
    def __init__(self,address,session,context=None):
        self.context=context
        self.session=session;self.slots=threading.BoundedSemaphore(8);self.connections=set();self.connections_lock=threading.Condition();self.accepting=True
        super().__init__(address,GuestHandler)
    def process_request(self,request,address):
        with self.connections_lock:
            if not self.accepting or not self.slots.acquire(False):
                self.shutdown_request(request);return
            self.connections.add(request)
            try:super().process_request(request,address)
            except BaseException:
                self.release(request);raise
    def release(self,request):
        with self.connections_lock:
            self.connections.discard(request)
            self.slots.release()
            self.connections_lock.notify_all()
    def process_request_thread(self,request,address):
        try:
            if self.context is not None:
                # Handshake inside a bounded worker, not the accepting thread.
                with self.connections_lock:
                    if not self.session.alive():return
                    request.settimeout(5)
                    wrapped=self.context.wrap_socket(request,server_side=True,do_handshake_on_connect=False)
                    self.connections.discard(request);self.connections.add(wrapped);request=wrapped
                request.do_handshake()
            super().process_request_thread(request,address)
        except (OSError,ssl.SSLError):
            pass
        finally:
            self.shutdown_request(request);self.release(request)
    def disconnect(self):
        with self.connections_lock:
            self.accepting=False
            for conn in self.connections:
                try:conn.shutdown(socket.SHUT_RDWR)
                except OSError:pass
    def drain(self, timeout):
        with self.connections_lock:
            return self.connections_lock.wait_for(lambda:not self.connections, timeout=timeout)

class GuestHandler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(10);super().setup()
    def log_message(self,*args):pass # No guest access logs or credentials.
    def headers_for(self,status,size,mime,extra=()):
        self.response_started=True
        self.send_response(status)
        for k,v in [('Content-Type',mime),('Content-Length',str(size)),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer'),('Cross-Origin-Resource-Policy','same-origin'),('X-Frame-Options','DENY'),('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"),('Connection','close'),*extra]:self.send_header(k,v)
        self.end_headers();self.close_connection=True
    def reply(self,status,body,extra=(),mime='text/plain; charset=utf-8'):
        self.headers_for(status,len(body),mime,extra);self.wfile.write(body)
    def do_GET(self):
        s=self.server.session
        try:
            hosts = self.headers.get_all('Host', [])
            origins = self.headers.get_all('Origin', [])
            sites = self.headers.get_all('Sec-Fetch-Site', [])
            if (hosts != [s.host] or (origins and origins != [s.origin])
                    or (sites and sites not in (['same-origin'], ['none']))):
                return self.reply(403,b'Forbidden')
            try:private_address(self.client_address[0])
            except ValueError:return self.reply(403,b'Forbidden')
            if not s.valid():return self.reply(410,b'Sharing ended')
            auth = self.headers.get_all('Authorization', [])
            if (len(auth) != 1 or len(auth[0]) > 512
                    or not hmac.compare_digest(auth[0].encode('utf-8'), s.authorization)):
                return self.reply(401,b'Enter the session username and password from OpenRF.',[('WWW-Authenticate','Basic realm="OpenRF offline library"')])
            if self.path=='/':
                links=''.join(f'<li><a href="/file/{i}">{html.escape(Path(f["file"]).name)}</a> ({f["size"]:,} bytes)'+(f' — <a href="/read/{i}">Read text</a>' if f['format'] in ('text','html') else '')+(f' — <a href="/zim/{i}">Browse archive</a>' if f['format']=='zim' and native_kiwix_enabled() else '')+'</li>' for i,f in enumerate(s.files))
                page='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>OpenRF Shared Library</title><style>body{font:17px system-ui;margin:24px;max-width:760px}li{margin:16px 0;overflow-wrap:anywhere}</style><h1>OpenRF Shared Library</h1><p>Read selected text documents or save files to your device. '+('Browse selected ZIM archives using the host’s optional Kiwix service, or save originals. ' if native_kiwix_enabled() else 'Native ZIM browsing is disabled by the host security policy; original files remain available. ')+('This connection uses TLS with a temporary self-signed certificate.' if s.scheme=='https' else 'This temporary local connection is not encrypted.')+'</p><ul>'+links+'</ul></html>'
                return self.reply(200,page.encode(),mime='text/html; charset=utf-8')
            import re
            browse=re.fullmatch(r'/zim/([0-9]{1,2})',urlsplit(self.path).path)
            if browse and int(browse[1])<len(s.files) and s.files[int(browse[1])]['format']=='zim':
                if not native_kiwix_enabled():
                    return self.reply(409,b'Native ZIM browsing is disabled by the host security policy.')
                try: status,body=s.zim.render(int(browse[1]),self.path)
                except (ValueError,OSError,sqlite3.Error):
                    return self.reply(409,b'Archive browsing unavailable. Check Kiwix installation, search index, file revision or session status with the host.')
                if not s.valid():return self.reply(410,b'Sharing ended')
                return self.reply(status,body,mime='text/html; charset=utf-8')
            match=re.fullmatch(r'/(file|read)/([0-9]{1,2})',self.path)
            if not match or int(match[2])>=len(s.files):return self.reply(404,b'Not found')
            f=s.files[int(match[2])]
            with documents.indexed(s.library,f['file'],f['revision'],allow_zim=True) as (stream,row,identity):
                if file_identity(stream)!=f['fingerprint'] or not s.valid():return self.reply(409,b'File changed; ask host to restart sharing')
                if match[1]=='read':
                    if f['format'] not in ('text','html'):return self.reply(404,b'Not found')
                    raw=stream.read(documents.MAX_TEXT+1); truncated=len(raw)>documents.MAX_TEXT;raw=raw[:documents.MAX_TEXT]
                    text=documents.html_text(raw) if f['format']=='html' else raw.decode('utf-8-sig','replace')
                    return self.reply(200,(text+('\n[Preview truncated]' if truncated else '')).encode())
                size=f['size']
                try:
                    ranges = self.headers.get_all('Range', [])
                    if len(ranges) > 1:
                        raise ValueError('Ambiguous range')
                    start,end=documents.byte_range(ranges[0] if ranges else None,size)
                except ValueError:return self.reply(416,b'Invalid range',[('Content-Range',f'bytes */{size}')])
                partial=bool(self.headers.get('Range'))
                extra=[('Content-Disposition',"attachment; filename*=UTF-8''"+quote(Path(f['file']).name,safe='')),('Accept-Ranges','bytes')]
                if partial:extra.append(('Content-Range',f'bytes {start}-{end}/{size}'))
                self.headers_for(206 if partial else 200,end-start+1,'application/octet-stream',extra)
                stream.seek(start);remaining=end-start+1
                while remaining and s.alive() and file_identity(stream)==f['fingerprint']:
                    block=stream.read(min(65536,remaining))
                    if not block:break
                    self.wfile.write(block);remaining-=len(block)
        except (ValueError,OSError,sqlite3.Error):
            # A partial response must not be followed by a second HTTP response.
            self.close_connection=True
            if not getattr(self,'response_started',False):
                try:self.reply(409,b'File or storage unavailable')
                except OSError:pass
    def do_POST(self):self.reply(405,b'Read-only service')

class Session:
    def __init__(self,library,address,files,minutes,transport="http"):
        self.scheme=transport;self.fingerprint=None;context=None
        if transport=="https":context,self.fingerprint=survival_tls.session_context(address)
        self.library=library;self.files=files;self.root=files[0]['root'];self.identity=files[0]['identity'];self.deadline=time.monotonic()+minutes*60
        self.password=secrets.token_urlsafe(24);self.authorization=b'Basic '+base64.b64encode(('openrf:'+self.password).encode());self.ended=threading.Event()
        self.server=GuestServer((address,0),self,context);self.host=f'{address}:{self.server.server_port}';self.origin=self.scheme+'://'+self.host
        try:self.qr=connection_qr(self.origin+'/')
        except BaseException:
            self.server.server_close();raise
        try:
            self.worker=threading.Thread(target=self.server.serve_forever,kwargs={'poll_interval':.2},daemon=True)
            self.monitor=threading.Thread(target=self.watch,daemon=True);self.stop_lock=threading.Lock()
            self.zim=GuestZim(self)
        except BaseException:
            self.server.server_close();raise
        self.complete=False
    def launch(self):
        self.worker.start();self.monitor.start()
    def alive(self):return not self.ended.is_set() and time.monotonic()<self.deadline
    def valid(self):
        if not self.alive():return False
        try:return self.library.status()['storage']=='available' and str(self.library.root())==self.root and self.library.identity(Path(self.root))==self.identity
        except (OSError,sqlite3.Error):return False
    def watch(self):
        while not self.ended.wait(1):
            if not self.valid():self.stop();return
    def stop(self, timeout=2.0):
        with self.stop_lock:
            if not self.complete:
                self.ended.set();self.server.disconnect()
                if self.worker.is_alive():self.server.shutdown()
                self.server.server_close()
                if not self.server.drain(timeout):return False
                if self.zim.close() is False:return False
                self.complete=True
        # The monitor may itself be stopping the session. Never join it under
        # stop_lock, which it may need to finish, or join an unstarted thread.
        if self.monitor is not threading.current_thread() and self.monitor.ident is not None:
            self.monitor.join(timeout=timeout)
            if self.monitor.is_alive():return False
        return True
    def status(self):
        if self.ended.is_set() and not self.complete:return {'state':'stopping'}
        if not self.valid():return {'state':'stopped'}
        return {'state':'running','url':self.origin+'/', 'transport':self.scheme, 'certificate_sha256':self.fingerprint,'username':'openrf','password':self.password,'qr_png':self.qr,'remaining_seconds':max(0,int(self.deadline-time.monotonic())), 'file_count':len(self.files)}

class Sharing:
    def __init__(self,library):self.library=library;self.lock=threading.RLock();self.session=None;self.closed=False
    def status(self):
        with self.lock:return {**(self.session.status() if self.session else {'state':'stopped'}),'addresses':local_addresses(),'https_available':survival_tls.available()}
    def start(self,address,files,minutes,transport="http"):
        if transport not in ("http","https"):raise ValueError("Choose HTTP or HTTPS")
        address=private_address(address)
        if type(minutes) is not int or minutes not in (15,30,60,120):raise ValueError('Choose a 15, 30, 60 or 120 minute session')
        with self.lock:
            if self.closed:raise ValueError('Sharing service is shutting down')
            if self.session and self.session.alive():raise ValueError('Stop the current sharing session before starting another')
            if self.stop()['state'] != 'stopped':raise ValueError('Previous sharing session is still stopping; retry shortly')
            with self.library.lock:
                selected=selections(self.library,files)
                self.session=Session(self.library,address,selected,minutes,transport)
            # Publish ownership before launching threads. If startup only
            # partly succeeds, an incomplete cleanup remains retryable.
            try:
                self.session.launch()
            except BaseException:
                self.stop()
                raise
            return self.session.status()
    def stop(self):
        with self.lock:
            if self.session:
                if not self.session.stop():return {'state':'stopping'}
                self.session=None
            return {'state':'stopped'}
    def close(self):
        with self.lock:
            self.closed=True
            return self.stop()['state']=='stopped'
