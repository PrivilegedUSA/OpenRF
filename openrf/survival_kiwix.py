"""Manage one explicitly selected local ZIM using the optional system Kiwix server."""
from __future__ import annotations
from .request_errors import RequestValidationError
import http.client
import logging
import hashlib
import json
import os
from .survival_reading import ReadingList, SearchHTML, article_path, search_location
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import uuid
import errno
import select
import tempfile
from . import kiwix_isolation
from .survival_documents import indexed


DISABLED_REASON = "Native Kiwix disabled by hardened launch policy (OPENRF_DISABLE_NATIVE_KIWIX)."


def native_kiwix_enabled():
    """Default preserves legacy reader; any nonempty setting except 0 disables it."""
    return os.environ.get("OPENRF_DISABLE_NATIVE_KIWIX", "") in ("", "0")


def isolation_mode():
    if kiwix_isolation.landlock_abi() >= 4:
        return 'landlock'
    if os.environ.get('OPENRF_ALLOW_UNISOLATED_KIWIX') == '1':
        return 'trusted-local'
    return None


def guest_kiwix_enabled():
    return (native_kiwix_enabled() and os.environ.get('OPENRF_ENABLE_GUEST_KIWIX') == '1'
            and isolation_mode() == 'landlock')


class SupervisedReader:
    """Track the actual listener PID and own the supervisor's liveness pipe."""
    def __init__(self, executable, archive, fd, port, mode, home):
        env = native_child_environment()
        env.update(HOME=home, TMPDIR=home, XDG_CONFIG_HOME=home, XDG_CACHE_HOME=home,
                   XDG_DATA_HOME=home)
        self.supervisor = subprocess.Popen(
            [sys.executable, '-I', '-S', kiwix_isolation.__file__, 'supervise', mode,
             str(fd), str(port), executable, archive], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, pass_fds=(fd,),
            env=env, cwd=home, umask=0o077, start_new_session=True)
        try:
            if not select.select([self.supervisor.stdout], [], [], 5)[0]:
                raise RequestValidationError('Kiwix supervisor startup timed out')
            line = self.supervisor.stdout.readline(32)
            if not line.strip().isdigit():
                raise RequestValidationError('Kiwix supervisor exited during startup')
            self.pid = int(line)
        except (OSError, ValueError):
            self.terminate()
            self.supervisor.wait(timeout=5)
            raise
        finally:
            self.supervisor.stdout.close()

    @property
    def returncode(self):
        return self.supervisor.returncode

    def poll(self):
        return self.supervisor.poll()

    def terminate(self):
        self.supervisor.stdin.close()

    def kill(self):
        # Keep the guardian alive to reap the reader; it escalates on its own.
        self.terminate()

    def wait(self, timeout=None):
        try:
            return self.supervisor.wait(timeout=timeout)
        finally:
            if self.supervisor.poll() is not None:
                self.supervisor.stdin.close()


def native_child_environment():
    """Retain basic execution/locale settings, not the parent's credentials.

    In particular no proxy, loader, Python, OpenRF or arbitrary API-token
    variables are passed to the native reader. HOME is replaced at launch.
    """
    allowed = {'PATH', 'LANG', 'LANGUAGE', 'TZ', 'LC_ALL',
               'LC_CTYPE', 'LC_NUMERIC', 'LC_TIME', 'LC_COLLATE', 'LC_MONETARY',
               'LC_MESSAGES', 'LC_PAPER', 'LC_NAME', 'LC_ADDRESS',
               'LC_TELEPHONE', 'LC_MEASUREMENT', 'LC_IDENTIFICATION'}
    env = {key: value for key, value in os.environ.items() if key in allowed}
    env.setdefault('PATH', os.defpath)
    return env


def ipv6_available():
    """Only kernel rejection of IPv6 is evidence that tcp6 may be absent."""
    try:
        with socket.socket(socket.AF_INET6, socket.SOCK_STREAM):
            return True
    except OSError as exc:
        return exc.errno not in (errno.EAFNOSUPPORT, errno.EPROTONOSUPPORT)


def owns_loopback_listener(process, port):
    """Linux/WSL: prove the selected child owns the IPv4 listening socket.

    A successful HTTP response alone cannot identify the child after the
    ephemeral port reservation has been released. Fail closed if procfs is
    unavailable or the listener is not exclusively owned by this process.
    This is a point-in-time check, not an OS sandbox or authentication layer.
    """
    if process is None or process.poll() is not None or not 1 <= port <= 65535:
        return False
    proc = Path('/proc') / str(process.pid)
    try:
        owned = set()
        for fd in (proc / 'fd').iterdir():
            try:
                target = os.readlink(fd)
            except FileNotFoundError:
                continue  # a transient non-listening descriptor may close
            if target.startswith('socket:[') and target.endswith(']'):
                owned.add(target[8:-1])
        address = f'0100007F:{port:04X}'
        listeners = set()
        # Reject any other IPv4 address and any IPv6 listener on this port,
        # even if the child also owns a legitimate IPv4 loopback socket.
        for table_name in ('tcp', 'tcp6'):
            try:
                table_file = (proc / 'net' / table_name).open(encoding='ascii')
            except FileNotFoundError:
                if table_name != 'tcp6' or ipv6_available():
                    return False
                continue
            with table_file as table:
                next(table, None)
                for line in table:
                    fields = line.split()
                    if len(fields) < 10:
                        return False
                    if fields[3] != '0A':  # TCP_LISTEN
                        continue
                    local = fields[1].upper()
                    if local.rsplit(':', 1)[-1] != f'{port:04X}':
                        continue
                    if table_name != 'tcp' or local != address:
                        return False
                    listeners.add(fields[9])
        return bool(listeners) and listeners <= owned and process.poll() is None
    except (OSError, UnicodeError):
        return False


class KiwixReader:
    def __init__(self, library, *, guest=False):
        self.guest = guest
        self.home = None
        self.mode = None
        self.library = library
        self.reading = ReadingList(library)
        self.lock = threading.RLock()
        self.process = None
        self.port = None
        self.session = None
        self.selected = None
        self.state = 'stopped'
        self.error = None
        self.closed = threading.Event()
        self.worker = None

    def _identity(self, stream):
        st = os.fstat(stream.fileno())
        if stream.read(4) != b'\x5a\x49\x4d\x04':
            raise RequestValidationError('File does not have a ZIM header')
        stream.seek(0)
        return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)

    def _validate(self, relative):
        with indexed(self.library, relative, allow_zim=True) as (stream, row, _):
            if row['format'] != 'zim':
                raise RequestValidationError('Select a present indexed ZIM; rescan if necessary')
            return Path(row['root']) / relative, self._identity(stream)

    def _policy(self):
        if not native_kiwix_enabled():
            return DISABLED_REASON
        if self.guest and not guest_kiwix_enabled():
            return 'Guest native ZIM browsing disabled by isolation policy'
        if isolation_mode() == 'landlock':
            private = Path(self.library.db_path).resolve()
            if any(private.is_relative_to(Path(p).resolve()) for p in ('/usr', '/bin', '/lib', '/lib64', '/lib32')):
                return 'Native Kiwix isolation requires private application data outside system runtime directories'
        if isolation_mode() is None:
            return 'Native Kiwix isolation unavailable (Linux Landlock ABI 4 required); trusted local-only opt-in is documented'
        return None

    def _stop(self):
        proc = self.process
        self.port = None
        self.session = None
        self.selected = None
        self.state = 'stopping'
        if proc is not None:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2)
            else:
                proc.wait()
        self.process = None
        if self.home is not None:
            self.home.cleanup()
            self.home = None
        self.mode = None
        self.state = 'stopped'

    def _check(self):
        if self.process is None or self.state != 'running':
            return
        try:
            policy = self._policy()
            if policy or isolation_mode() != self.mode:
                raise RequestValidationError(policy or 'Native reader isolation policy changed')
            if self.process.poll() is not None:
                raise RequestValidationError('Kiwix exited; reopen the archive')
            if not owns_loopback_listener(self.process, self.port):
                raise RequestValidationError('Kiwix loopback listener ownership lost; reader stopped')
            path, identity = self._validate(self.selected[0])
            if (path, identity) != self.selected[1:]:
                raise RequestValidationError('Archive or storage changed; reader stopped')
        except (OSError, RequestValidationError, sqlite3.Error) as exc:
            self._stop()
            self.state, self.error = 'failed', (str(exc) if isinstance(exc, RequestValidationError) else 'Kiwix reader or storage unavailable; reopen the archive')
        except Exception as exc:
            self._stop()
            self.state, self.error = 'failed', 'Unexpected Kiwix reader verification failure'
            logging.warning('OpenRF Kiwix verification failed (%s)', type(exc).__name__)

    def _watch(self):
        while not self.closed.wait(3):
            with self.lock:
                self._check()

    def status(self):
        with self.lock:
            self._check()
            policy = self._policy()
            enabled = policy is None
            return {'state': self.state, 'error': self.error if enabled else policy,
                    'enabled': enabled,
                    'access': 'unauthenticated_loopback' if enabled else 'disabled',
                    'installed': bool(shutil.which('kiwix-serve')),
                    'isolation': self.mode or isolation_mode(), 'guest_enabled': guest_kiwix_enabled(),
                    'archive': self.selected[0] if self.selected else None,
                    'session': self.session,
                    'url': f'http://127.0.0.1:{self.port}/' if self.state == 'running' else None}

    def start(self, relative):
        with self.lock:
            if self.closed.is_set():
                raise RequestValidationError('Reader is shutting down')
            policy = self._policy()
            if policy:
                self._stop()
                self.state, self.error = 'failed', policy
                raise RequestValidationError(self.error)
            executable = shutil.which('kiwix-serve')
            if not executable:
                raise RequestValidationError('Kiwix is not installed; the optional kiwix-tools system package is required')
            path, identity = self._validate(relative)
            if not Path('/proc/net/tcp').is_file() or (not Path('/proc/net/tcp6').is_file() and ipv6_available()):
                raise RequestValidationError('Cannot verify Kiwix listener: required IPv4/IPv6 procfs table unavailable')
            self._stop()
            self.state, self.error = 'starting', None
            try:
                # Reserve an available port briefly; a competing process may still win
                # the bind race. Kiwix must remain alive and answer HTTP before ready.
                with socket.socket() as reservation:
                    reservation.bind(('127.0.0.1', 0))
                    port = reservation.getsockname()[1]
                self.mode = isolation_mode()
                if self.mode is None or (self.guest and self.mode != 'landlock'):
                    raise RequestValidationError('Native Kiwix isolation policy changed')
                self.home = tempfile.TemporaryDirectory(prefix='openrf-kiwix-')
                # Preserve the basename for Kiwix search; pin the selected inode.
                with indexed(self.library, relative, allow_zim=True) as (stream, row, _):
                    if row['format'] != 'zim' or self._identity(stream) != identity:
                        raise RequestValidationError('Archive changed during startup')
                    alias = Path(self.home.name) / path.name
                    alias.symlink_to(f'/proc/self/fd/{stream.fileno()}')
                    self.process = SupervisedReader(os.path.abspath(executable), str(alias),
                                                    stream.fileno(), port, self.mode, self.home.name)
                deadline = time.monotonic() + 8
                while time.monotonic() < deadline:
                    if self.process.poll() is not None:
                        if self.process.returncode == 126:
                            raise RequestValidationError('Kiwix isolation could not be enforced; no automatic fallback')
                        if self.process.returncode == 125:
                            raise RequestValidationError('Kiwix exited during hardened startup; check executable and Linux no-new-privileges support')
                        raise RequestValidationError('Kiwix exited during startup; check archive and installed version')
                    if not owns_loopback_listener(self.process, port):
                        time.sleep(0.1)
                        continue
                    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=0.4)
                    try:
                        conn.request('GET', '/')
                        reply = conn.getresponse()
                        if 200 <= reply.status < 400 and owns_loopback_listener(self.process, port):
                            self.port = port
                            self.session = uuid.uuid4().hex
                            self.selected = (relative, path, identity)
                            self.state = 'running'
                            if self.worker is None:
                                self.worker = threading.Thread(target=self._watch, daemon=True, name='openrf-kiwix-watch')
                                self.worker.start()
                            return self.status()
                    except (OSError, http.client.HTTPException):
                        pass
                    finally:
                        conn.close()
                    time.sleep(0.1)
                raise RequestValidationError('Kiwix did not become ready with a verified loopback listener; check archive, installed version and IPv4/IPv6 procfs access')
            except (RequestValidationError, OSError) as exc:
                self._stop()
                self.state, self.error = 'failed', (str(exc) if isinstance(exc, RequestValidationError) else 'Kiwix reader or storage unavailable; reopen the archive')
                raise RequestValidationError(self.error) from exc
            except Exception:
                self._stop()
                self.state, self.error = 'failed', 'Unexpected Kiwix startup failure'
                raise

    def fingerprint(self, relative):
        path, identity = self._validate(relative)
        root = self.library.root()
        if root is None or root / relative != path:
            raise RequestValidationError('Storage changed; reopen the archive')
        value = json.dumps([self.library.identity(root), *identity], separators=(',', ':'))
        return str(root), hashlib.sha256(value.encode()).hexdigest()

    def search(self, query, offset=0):
        with self.lock:
            state = self.status()
            if state['state'] != 'running':
                raise RequestValidationError('Open a local ZIM before searching')
            archive = state['archive']
            root, fingerprint = self.fingerprint(archive)
            location = search_location(archive, query, offset)
            conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=12)
            origin = state['url'].rstrip('/')
            try:
                conn.request('GET', location, headers={'Accept':'text/html'})
                reply = conn.getresponse()
                if reply.status != 200:
                    raise RequestValidationError(f'Kiwix search returned HTTP {reply.status}; this archive may lack a search index. Try the native reader.')
                raw = reply.read(2*1024*1024+1)
                if len(raw) > 2*1024*1024:
                    raise RequestValidationError('Search response too large; use the native reader')
                if 'text/html' not in reply.getheader('Content-Type','').lower():
                    raise RequestValidationError('Unrecognized Kiwix search response; use the native reader')
            except (OSError, http.client.HTTPException) as exc:
                raise RequestValidationError('Local Kiwix search unavailable or timed out') from exc
            finally:
                conn.close()
            parser = SearchHTML(archive, origin)
            parser.feed(raw.decode('utf-8', errors='replace'))
            parser.close()
            self._check()
            if not self.selected or self.fingerprint(archive) != (root, fingerprint):
                raise RequestValidationError('Archive changed during search')
            return {'archive':archive,'root':root,'fingerprint':fingerprint,'results':parser.results,
                    'session':state['session'],'offset':offset,'has_more':len(parser.results)==25,'native_path':location}

    def article_html(self, location, root, fingerprint):
        """Fetch inert HTML from this running archive only; never follow redirects."""
        with self.lock:
            state = self.status()
            if state['state'] != 'running':
                raise RequestValidationError('Local archive reader unavailable')
            archive = state['archive']
            location = article_path(location, archive)
            if location == '/' or self.fingerprint(archive) != (root, fingerprint):
                raise RequestValidationError('Article or archive revision changed')
            conn = http.client.HTTPConnection('127.0.0.1', self.port, timeout=8)
            try:
                conn.request('GET', location, headers={'Accept':'text/html, application/xhtml+xml','Accept-Encoding':'identity'})
                reply = conn.getresponse()
                mime = reply.getheader('Content-Type','').split(';')[0].strip().lower()
                if reply.status != 200 or mime not in ('text/html','application/xhtml+xml'):
                    raise RequestValidationError('Article unavailable or not HTML')
                raw = reply.read(2*1024*1024+1)
                if len(raw) > 2*1024*1024:
                    raise RequestValidationError('Article exceeds retrieval limit')
            except (OSError, http.client.HTTPException) as exc:
                raise RequestValidationError('Local article retrieval failed') from exc
            finally:
                conn.close()
            self._check()
            if not self.selected or self.fingerprint(archive) != (root,fingerprint):
                raise RequestValidationError('Archive changed during retrieval')
            return raw

    def location_action(self, action, entry):
        if not isinstance(entry, dict) or set(entry) != {'archive','root','fingerprint','path','title'}:
            raise RequestValidationError('A saved archive location is required')
        archive, root, fingerprint, location, title = (entry[k] for k in ('archive','root','fingerprint','path','title'))
        if not all(isinstance(x,str) for x in (archive,root,fingerprint,location,title)) or not title.strip() or len(title)>400 or len(root)>4096 or len(fingerprint)!=64 or not archive or len(archive)>4096:
            raise RequestValidationError('Invalid saved location')
        location = article_path(location, archive)
        with self.lock:
            if action == 'remove':
                self.reading.remove(root,fingerprint,archive,location)
                return self.reading.list()
            if self.fingerprint(archive) != (root,fingerprint):
                raise RequestValidationError('Saved archive has changed or is on a different drive; select the current edition')
            if action == 'bookmark':
                self.reading.put(root,fingerprint,archive,location,title,bookmark=True)
                return self.reading.list()
            if action != 'open':
                raise RequestValidationError('Unknown reader action')
            state = self.status()
            if state['state'] != 'running' or state['archive'] != archive:
                state = self.start(archive)
            if self.fingerprint(archive) != (root,fingerprint):
                self.stop()
                raise RequestValidationError('Archive changed; reopen the current edition')
            self.reading.put(root,fingerprint,archive,location,title,opened=True)
            return {'reader':state,'path':location,'saved':self.reading.list()}

    def archive_entry(self, archive):
        with self.lock:
            root, fingerprint = self.fingerprint(archive)
            return {'root':root,'fingerprint':fingerprint,'archive':archive,'path':'/','title':Path(archive).name[:400]}

    def stop(self):
        with self.lock:
            self._stop()
            self.state, self.error = 'stopped', None
            return self.status()

    def close(self):
        self.closed.set()
        self.stop()
        if self.worker and self.worker.ident is not None and self.worker is not threading.current_thread():
            self.worker.join(timeout=1)
        return self.worker is None or not self.worker.is_alive()
