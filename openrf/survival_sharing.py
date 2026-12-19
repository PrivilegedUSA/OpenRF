"""Explicit temporary LAN sharing; optional bounded session board. No private API access."""
from __future__ import annotations
from .request_errors import RequestValidationError
import base64
import hmac
import io
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import subprocess
import threading
import time
from contextlib import ExitStack, closing, contextmanager
from urllib.parse import quote, urlsplit, parse_qs
from .survival_guest_zim import GuestZim
from .survival_guest_portal import render_portal
from .survival_guest_board import GuestBoard, MAX_BODY, clean_text
from .survival_kiwix import guest_kiwix_enabled
from .survival_qr import connection_qr
from . import survival_tls
from . import survival_documents as documents

MAX_FILES = 40
MAX_CONNECTIONS = 8
MAX_PER_CLIENT = 4
HEADER_TIMEOUT = 5.0
MAX_HEADER_BYTES = 64 * 1024
STORAGE_TIMEOUT = 0.2
MONITOR_INTERVAL = 1.0
LOGGER = logging.getLogger(__name__)

NETWORKS = tuple(ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','127.0.0.0/8'))

def private_address(value):
    if not isinstance(value,str):raise RequestValidationError('Enter a specific local IPv4 address')
    try: address = ipaddress.IPv4Address(value)
    except (ValueError, TypeError): raise RequestValidationError('Enter a specific local IPv4 address') from None
    if not any(address in n for n in NETWORKS): raise RequestValidationError('Use a private LAN IPv4 or loopback address, not a wildcard or public address')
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
    if not isinstance(files,list) or not 1 <= len(files) <= MAX_FILES: raise RequestValidationError('Select 1–40 indexed files')
    result=[];seen=set()
    with library.lock:
        for item in files:
            if not isinstance(item,dict) or set(item)!={'file','revision'} or not isinstance(item['revision'],str): raise RequestValidationError('Invalid file selection')
            relative=item['file'];documents.parts(relative)
            if relative in seen: raise RequestValidationError('Duplicate file selection')
            seen.add(relative)
            with documents.indexed(library,relative,item['revision'],allow_zim=True) as (stream,row,identity):
                result.append({'file':relative,'revision':item['revision'],'fingerprint':file_identity(stream),'root':row['root'],'identity':identity,'size':row['size_bytes'],'mtime':str(row['mtime_ns']),'format':row['format']})
    return result

class GuestStorageBusy(RuntimeError):
    """Library inventory is busy; do not queue guest workers behind it."""


class DeadlineReader(io.RawIOBase):
    """A total header budget, not a timeout restarted by each received byte."""
    def __init__(self, sock):
        super().__init__()
        self.sock = sock
        self.deadline = time.monotonic() + HEADER_TIMEOUT
        self.remaining = MAX_HEADER_BYTES

    def readable(self):
        return True

    def readinto(self, buffer):
        left = self.deadline - time.monotonic()
        if left <= 0 or self.remaining <= 0:
            raise TimeoutError('Guest header budget exhausted')
        self.sock.settimeout(left)
        count = self.sock.recv_into(memoryview(buffer)[:self.remaining])
        self.remaining -= count
        return count


class GuestServer(ThreadingHTTPServer):
    daemon_threads = True
    block_on_close = False
    allow_reuse_address = False

    def __init__(self, address, session, context=None, *, handler=None):
        self.context = context
        self.session = session
        self.connections = {}
        self.connections_lock = threading.Condition()
        self.accepting = True
        self.last_error_log = None
        super().__init__(address, handler or GuestHandler)

    def process_request(self, request, address):
        with self.connections_lock:
            ip = address[0]
            if (not self.accepting or len(self.connections) >= MAX_CONNECTIONS
                    or sum(peer == ip for peer in self.connections.values()) >= MAX_PER_CLIENT):
                self.shutdown_request(request)
                return
            self.connections[request] = ip
            try:
                super().process_request(request, address)
            except BaseException:
                self.release(request)
                raise

    def release(self, request):
        with self.connections_lock:
            self.connections.pop(request, None)
            self.connections_lock.notify_all()

    def handle_error(self, request, client_address):
        # No request path, client address, exception text, or traceback. Bound log volume.
        with self.connections_lock:
            now = time.monotonic()
            if self.last_error_log is None or now - self.last_error_log >= 60:
                self.last_error_log = now
                LOGGER.warning('Unexpected guest sharing worker error')

    def process_request_thread(self, request, address):
        try:
            if self.context is not None:
                # TLS handshake has its own total 5-second socket timeout.
                with self.connections_lock:
                    if not self.session.alive():
                        return
                    request.settimeout(5)
                    wrapped = self.context.wrap_socket(request, server_side=True, do_handshake_on_connect=False)
                    self.connections[wrapped] = self.connections.pop(request)
                    request = wrapped
                request.do_handshake()
            self.finish_request(request, address)
        except OSError:
            pass
        except Exception:
            self.handle_error(request, address)
        finally:
            try:
                self.shutdown_request(request)
            finally:
                self.release(request)

    def disconnect(self):
        with self.connections_lock:
            self.accepting = False
            for conn in self.connections:
                try:
                    conn.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def drain(self, timeout):
        with self.connections_lock:
            return self.connections_lock.wait_for(lambda: not self.connections, timeout=timeout)


class GuestHandler(BaseHTTPRequestHandler):
    guest_csp = "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    def setup(self):
        self.request.settimeout(10)
        super().setup()
        self.rfile.close()
        self.rfile = io.BufferedReader(DeadlineReader(self.request))

    def parse_request(self):
        result = super().parse_request()
        # The deadline reader also bounds the optional small board POST body.
        # No guest endpoint allows a second request.
        self.close_connection = True
        self.request.settimeout(10)
        return result

    def log_message(self,*args):pass # No guest access logs or credentials.
    def headers_for(self,status,size,mime,extra=(),*,referrer="no-referrer"):
        self.response_started=True
        self.send_response(status)
        for k,v in [('Content-Type',mime),('Content-Length',str(size)),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Referrer-Policy',referrer),('Cross-Origin-Resource-Policy','same-origin'),('X-Frame-Options','DENY'),('Content-Security-Policy',self.guest_csp),('Connection','close'),*extra]:self.send_header(k,v)
        self.end_headers();self.close_connection=True
    def reply(self,status,body,extra=(),mime='text/plain; charset=utf-8',*,referrer='no-referrer'):
        self.headers_for(status,len(body),mime,extra,referrer=referrer);self.wfile.write(body)
    def authorize(self):
        s = self.server.session
        hosts = self.headers.get_all('Host', [])
        origins = self.headers.get_all('Origin', [])
        sites = self.headers.get_all('Sec-Fetch-Site', [])
        if (hosts != [s.host] or (origins and origins != [s.origin])
                or (sites and sites not in (['same-origin'], ['none']))):
            self.reply(403, b'Forbidden')
            return False
        try:
            private_address(self.client_address[0])
        except ValueError:
            self.reply(403, b'Forbidden')
            return False
        auth = self.headers.get_all('Authorization', [])
        if (len(auth) != 1 or len(auth[0]) > 512
                or not hmac.compare_digest(auth[0].encode('utf-8'), s.authorization)):
            self.reply(401, b'Enter the session username and password from OpenRF.',
                       [('WWW-Authenticate', 'Basic realm="OpenRF offline library"')])
            return False
        return self.check_available()

    def check_available(self):
        state = self.server.session.validity()
        if state == 'running':
            return True
        if state == 'paused':
            self.reply(503, b'Library temporarily unavailable; retry shortly.', [('Retry-After', '2')])
        else:
            self.reply(410, b'Sharing ended')
        return False

    def do_GET(self):
        s = self.server.session
        try:
            if not self.authorize():
                return
            if self.path=='/':
                page = render_portal(s.files, https=s.scheme == 'https',
                                     zim_enabled=guest_kiwix_enabled(),
                                     remaining_seconds=max(0, int(s.deadline-s.clock())), board=s.board)
                if not self.check_available():
                    return
                return self.reply(200, page, mime='text/html; charset=utf-8',
                                  referrer='same-origin' if s.board is not None else 'no-referrer')
            import re
            browse=re.fullmatch(r'/zim/([0-9]{1,2})',urlsplit(self.path).path)
            if browse and int(browse[1])<len(s.files) and s.files[int(browse[1])]['format']=='zim':
                if not guest_kiwix_enabled():
                    return self.reply(409,b'Native ZIM browsing is disabled by the host security policy.')
                if not s.render_slot.acquire(False):
                    return self.reply(503, b'Another guest preview is running; retry shortly.', [('Retry-After', '2')])
                try:
                    try:
                        status,body=s.zim.render(int(browse[1]),self.path)
                    except (ValueError,OSError,sqlite3.Error):
                        if not self.check_available():
                            return
                        return self.reply(409,b'Archive browsing unavailable. Check Kiwix installation, search index, file revision or session status with the host.')
                    if not self.check_available():
                        return
                    return self.reply(status,body,mime='text/html; charset=utf-8')
                finally:
                    s.render_slot.release()
            match=re.fullmatch(r'/(file|read)/([0-9]{1,2})',self.path)
            if not match or int(match[2])>=len(s.files):return self.reply(404,b'Not found')
            f=s.files[int(match[2])]
            if match[1] == 'read':
                if f['format'] not in ('text', 'html'):
                    return self.reply(404, b'Not found')
                if not s.render_slot.acquire(False):
                    return self.reply(503, b'Another guest preview is running; retry shortly.', [('Retry-After', '2')])
                try:
                    return self.read_preview(s, f)
                finally:
                    s.render_slot.release()
            with s.open_selected(f) as (stream,row,identity):
                if file_identity(stream)!=f['fingerprint']:return self.reply(409,b'File changed; ask host to restart sharing')
                if not self.check_available():return
                size=f['size']
                try:
                    ranges = self.headers.get_all('Range', [])
                    if len(ranges) > 1:
                        raise RequestValidationError('Ambiguous range')
                    start,end=documents.byte_range(ranges[0] if ranges else None,size)
                except ValueError:return self.reply(416,b'Invalid range',[('Content-Range',f'bytes */{size}')])
                partial=bool(self.headers.get('Range'))
                extra=[('Content-Disposition',"attachment; filename*=UTF-8''"+quote(Path(f['file']).name,safe='')),('Accept-Ranges','bytes')]
                if partial:extra.append(('Content-Range',f'bytes {start}-{end}/{size}'))
                self.headers_for(206 if partial else 200,end-start+1,'application/octet-stream',extra)
                stream.seek(start);remaining=end-start+1
                while remaining and s.alive() and s.available.is_set() and file_identity(stream)==f['fingerprint']:
                    block=stream.read(min(65536,remaining))
                    if (not block or not s.alive() or not s.available.is_set()
                            or file_identity(stream) != f['fingerprint']):
                        break
                    self.wfile.write(block);remaining-=len(block)
        except GuestStorageBusy:
            self.reply(503, b'Library inventory busy; retry shortly.', [('Retry-After', '2')])
        except (ValueError,OSError,sqlite3.Error):
            # A partial response must not be followed by a second HTTP response.
            self.close_connection=True
            if not getattr(self,'response_started',False):
                try:
                    if self.check_available():
                        self.reply(409,b'File or storage unavailable')
                except OSError:
                    pass
    def read_preview(self, s, f):
        with s.open_selected(f) as (stream, row, identity):
            if file_identity(stream) != f['fingerprint']:
                return self.reply(409, b'File changed; ask host to restart sharing')
            if not self.check_available():
                return
            raw = stream.read(documents.MAX_TEXT + 1)
            truncated = len(raw) > documents.MAX_TEXT
            raw = raw[:documents.MAX_TEXT]
            text = documents.html_text(raw) if f['format'] == 'html' else raw.decode('utf-8-sig', 'replace')
            if file_identity(stream) != f['fingerprint']:
                return self.reply(409, b'File changed; ask host to restart sharing')
            if not self.check_available():
                return
            return self.reply(200, (text + ('\n[Preview truncated]' if truncated else '')).encode())

    def do_POST(self):
        if not self.authorize():
            return
        s = self.server.session
        if self.path != '/messages' or s.board is None:
            return self.reply(405, b'Read-only service')
        if self.headers.get_all('Origin', []) != [s.origin]:
            return self.reply(403, b'Forbidden')
        lengths = self.headers.get_all('Content-Length', [])
        if (self.headers.get_all('Transfer-Encoding', []) or len(lengths) != 1
                or not lengths[0].isascii() or not lengths[0].isdigit() or len(lengths[0]) > 5
                or not 0 < int(lengths[0]) <= MAX_BODY
                or self.headers.get_all('Content-Type', []) != ['application/x-www-form-urlencoded']):
            return self.reply(400, b'Invalid message request')
        try:
            raw = self.rfile.read(int(lengths[0]))
            if len(raw) != int(lengths[0]):
                return self.reply(400, b'Incomplete message')
            data = parse_qs(raw.decode('ascii'), keep_blank_values=True, strict_parsing=True,
                            max_num_fields=2, errors='strict')
            if set(data) != {'token', 'message'} or any(len(v) != 1 for v in data.values()):
                return self.reply(400, b'Invalid message fields')
            if not hmac.compare_digest(data['token'][0].encode('utf-8'), s.board.token.encode('ascii')):
                return self.reply(403, b'Forbidden')
            if not self.check_available():
                return
            result = s.board.add(data['message'][0], s)
        except (ValueError, UnicodeError, OSError):
            return self.reply(400, b'Invalid message')
        if result == 303:
            return self.reply(303, b'Message posted', [('Location', '/#bulletins')])
        if result == 429:
            return self.reply(429, b'Board full or posting too quickly; return to the portal', [('Retry-After', '1')])
        if result == 403:
            return self.reply(403, b'Guest posting is disabled by the host')
        return self.reply(410, b'Sharing ended')

def session_clock():
    """Select a suspend-aware clock for this session, without mixing epochs."""
    boot = getattr(time, 'CLOCK_BOOTTIME', None)
    if boot is not None:
        try:
            time.clock_gettime(boot)
        except (OSError, ValueError):
            pass
        else:
            return lambda: time.clock_gettime(boot)
    # Portable fallback: elapsed monotonic time plus forward wall-clock time.
    # Never move backwards; a clock correction may expire a session early.
    mono, wall = time.monotonic(), time.time()
    high = 0.0
    lock = threading.Lock()

    def elapsed():
        nonlocal high
        with lock:
            high = max(high, time.monotonic() - mono, time.time() - wall)
            return mono + high

    return elapsed


class Session:
    def __init__(self,library,address,files,minutes,transport,board=None):
        self.board=board
        self.scheme=transport;self.fingerprint=None;context=None
        if transport=="https":context,self.fingerprint=survival_tls.session_context(address)
        self.library=library;self.files=files;self.root=files[0]['root'];self.identity=files[0]['identity'];self.clock=session_clock();self.deadline=self.clock()+minutes*60
        self.password=secrets.token_urlsafe(24);self.authorization=b'Basic '+base64.b64encode(('openrf:'+self.password).encode());self.ended=threading.Event()
        self.revoked = threading.Event()
        self.available = threading.Event()
        self.available.set()
        self.validity_lock = threading.Lock()
        self.render_slot = threading.BoundedSemaphore(1)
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
    def alive(self):
        return not self.ended.is_set() and not self.revoked.is_set() and self.clock() < self.deadline

    def validity(self):
        """Fresh root identity check after auth; transient errors fail closed, not forever.

        No library-wide lock, disk usage probe, or implicit DB creation here.
        Individual file requests still validate the indexed revision and descriptor.
        """
        if not self.alive():
            return 'stopped'
        if not self.validity_lock.acquire(timeout=STORAGE_TIMEOUT):
            self.available.clear()
            return 'paused' if self.alive() else 'stopped'
        try:
            if not self.alive():
                return 'stopped'
            try:
                uri = self.library.db_path.absolute().as_uri() + '?mode=ro'
                with closing(sqlite3.connect(uri, uri=True, timeout=STORAGE_TIMEOUT)) as db:
                    settings = dict(db.execute("SELECT key,value FROM settings WHERE key IN ('root','identity')"))
                root = Path(self.root)
                if (settings.get('root') != self.root or settings.get('identity') != self.identity
                        or root.resolve(strict=True) != root or self.library.identity(root) != self.identity):
                    self.revoked.set()
                    self.available.clear()
                    return 'stopped'
            except RuntimeError:
                # Symlink resolution loop is a definite identity mismatch.
                self.revoked.set()
                self.available.clear()
                return 'stopped'
            except (OSError, sqlite3.Error):
                self.available.clear()
                return 'paused' if self.alive() else 'stopped'
            if not self.alive():
                return 'stopped'
            self.available.set()
            return 'running'
        finally:
            self.validity_lock.release()

    def valid(self):
        return self.validity() == 'running'

    @contextmanager
    def open_selected(self, item):
        # Preserve the existing secure descriptor and index validation. Refuse
        # to queue workers behind a scan/import, and release the lock before
        # streaming the already opened descriptor.
        with ExitStack() as stack:
            if not self.library.lock.acquire(False):
                raise GuestStorageBusy('Library inventory busy')
            try:
                result = stack.enter_context(documents.indexed(
                    self.library, item['file'], item['revision'], allow_zim=True))
            finally:
                self.library.lock.release()
            yield result

    def watch(self):
        while not self.complete:
            if not self.alive() or self.validity() == 'stopped':
                if self.stop():
                    return
            # Do not spin when ended is set but a worker is still draining.
            if self.ended.is_set():
                time.sleep(MONITOR_INTERVAL)
            else:
                self.ended.wait(MONITOR_INTERVAL)

    def stop(self, timeout=2.0):
        with self.stop_lock:
            if not self.complete:
                self.ended.set();self.server.disconnect()
                if self.worker.is_alive():self.server.shutdown()
                self.server.server_close()
                if not self.server.drain(timeout):return False
                try:
                    if self.zim.close() is False:
                        return False
                except (OSError, subprocess.TimeoutExpired):
                    # Retain reader ownership and retry from the monitor.
                    return False
                if self.board is not None:self.board.clear()
                self.complete=True
        # The monitor may itself be stopping the session. Never join it under
        # stop_lock, which it may need to finish, or join an unstarted thread.
        if self.monitor is not threading.current_thread() and self.monitor.ident is not None:
            self.monitor.join(timeout=timeout)
            if self.monitor.is_alive():return False
        return True
    def status(self):
        if self.ended.is_set() and not self.complete:return {'state':'stopping'}
        state = self.validity()
        if state == 'paused':
            return {'state': 'paused', 'remaining_seconds': max(0, int(self.deadline-self.clock())), 'file_count': len(self.files)}
        if state != 'running':return {'state':'stopped'}
        return {'state':'running','url':self.origin+'/', 'transport':self.scheme, 'certificate_sha256':self.fingerprint,'username':'openrf','password':self.password,'qr_png':self.qr,'remaining_seconds':max(0,int(self.deadline-self.clock())), 'file_count':len(self.files), **({'board':self.board.snapshot()} if self.board is not None else {})}

class Sharing:
    def __init__(self,library):self.library=library;self.lock=threading.RLock();self.session=None;self.closed=False

    def _owner_result(self, result, view=None):
        # Called under the manager lock. A stop applies to the listener that
        # was shown in the confirmation, even if another owner tab restarted it.
        if not self.session or result.get('state') not in ('running', 'paused', 'stopping'):
            return result
        mode = 'pairing' if hasattr(self.session, 'store') else 'library'
        if view and view != mode:
            # The other workspace needs a busy signal, never its credentials.
            result = {k: result[k] for k in ('state', 'remaining_seconds') if k in result}
        return {**result, 'mode': mode, 'listener_id': self.listener_id}

    def status(self, view=None):
        with self.lock:
            result = self.session.status() if self.session else {'state': 'stopped'}
            if view == 'pairing' and result['state'] == 'stopped':
                from .guest_pairing import stopped_endpoint
                result['pairing_endpoint'] = stopped_endpoint(self.library.db_path)
            return {**self._owner_result(result, view), 'addresses': local_addresses(),
                    'https_available': survival_tls.available()}


    def start(self,address,files,minutes,transport="https",*,confirm_cleartext=False,enable_board=False,bulletin="",allow_posts=True,pairing_only=False,pairing_port=None):
        if pairing_port is not None and (not pairing_only or type(pairing_port) is not int or
                                         not (pairing_port == 0 or 1024 <= pairing_port <= 65535)):
            raise RequestValidationError('Use Automatic or a pairing HTTPS port from 1024 to 65535')
        if type(pairing_only) is not bool:
            raise RequestValidationError("Pairing consent must be a boolean")
        if pairing_only and (transport != "https" or files != [] or enable_board or bulletin or confirm_cleartext or not allow_posts):
            raise RequestValidationError("Pairing requires HTTPS, no shared files or bulletin board")
        if type(enable_board) is not bool:
            raise RequestValidationError('Board consent must be a boolean')
        if type(allow_posts) is not bool or (not enable_board and not allow_posts):
            raise RequestValidationError('Posting permission requires an enabled board and a boolean')
        bulletin = clean_text(bulletin, empty=True)
        if (enable_board and transport != 'https') or (bulletin and not enable_board):
            raise RequestValidationError('Enable the board explicitly and use HTTPS')
        if transport not in ("http","https"):raise RequestValidationError("Choose HTTP or HTTPS")
        if type(confirm_cleartext) is not bool:raise RequestValidationError('Cleartext confirmation must be a boolean')
        if transport == 'http' and confirm_cleartext is not True:
            raise RequestValidationError('Unencrypted HTTP requires explicit cleartext confirmation')
        address=private_address(address)
        durations = (15, 30, 60, 120, 240, 480, 720, 1440) if pairing_only else (15, 30, 60, 120)
        if not (pairing_only and minutes == 'until_stopped') and (type(minutes) is not int or minutes not in durations):
            raise RequestValidationError('Choose 15 or 30 minutes, or 1, 2, 4, 8, 12 or 24 hours' if pairing_only
                                         else 'Choose a 15, 30, 60 or 120 minute session')
        with self.lock:
            if self.closed:raise RequestValidationError('Sharing service is shutting down')
            if self.session and self.session.alive():raise RequestValidationError('Stop the current sharing session before starting another')
            if self.stop()['state'] != 'stopped':raise RequestValidationError('Previous sharing session is still stopping; retry shortly')
            if pairing_only:
                from .guest_pairing import PairingSession
                self.session=PairingSession(self.library,address,minutes,pairing_port)
            else:
                with self.library.lock:
                    selected=selections(self.library,files)
                    self.session=Session(self.library,address,selected,minutes,transport,GuestBoard(bulletin, allow_posts) if enable_board else None)
            self.listener_id = secrets.token_hex(16)
            # Publish ownership before launching threads. If startup only
            # partly succeeds, an incomplete cleanup remains retryable.
            try:
                self.session.launch()
            except BaseException:
                self.stop()
                raise
            return self._owner_result(self.session.status())
    def recover_identity(self, address):
        """Stopped-only destructive trust reset. Never open a listener here."""
        from .guest_pairing import Participants
        address = private_address(address)
        with self.lock:
            # The session monitor can finish before the owner opens recovery.
            if self.session is not None and self.session.complete:
                self.stop()
            if self.closed or self.session is not None:
                raise RequestValidationError('Stop sharing and wait for cleanup before certificate recovery')
            if not survival_tls.available():
                raise RequestValidationError('OpenSSL is required for certificate recovery')
            store = Participants(self.library.db_path)
            identity = store.directory / ('tls-' + address + '.pem')
            # Unlink only the fixed, address-derived path. Never follow a symlink.
            # Revoke before changing trust; failures remain fail-closed.
            store.revoke_all()
            identity.unlink(missing_ok=True)
            try:
                _, fingerprint = survival_tls.session_context(address, identity)
            except RequestValidationError as exc:
                raise RequestValidationError('Participant keys revoked, but certificate replacement failed. Keep sharing stopped and retry recovery.') from exc
            return {'state': 'stopped', 'recovery_complete': True, 'certificate_sha256': fingerprint}

    def moderate(self, session_id, action, value=None):
        with self.lock:
            session = self.session
            if session is not None and hasattr(session, "store"):
                return self._owner_result(session.moderate(session_id, action, value))
            if (session is None or session.board is None or session.validity() != 'running'):
                raise RequestValidationError('No available board session; refresh status')
            session.board.moderate(session, session_id, action, value)
            return self._owner_result(session.status())

    def stop(self, listener_id=None):
        with self.lock:
            if listener_id is not None and (not self.session or listener_id != self.listener_id):
                raise RequestValidationError('The active session changed. Refresh before stopping it.')
            if self.session:
                if not self.session.stop():
                    return self._owner_result({'state': 'stopping'})
                self.session=None
            return {'state':'stopped'}
    def close(self):
        with self.lock:
            self.closed=True
            return self.stop()['state']=='stopped'
