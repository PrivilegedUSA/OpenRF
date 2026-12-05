"""Offline installed-wheel CLI lifecycle checks; disposable child processes only.

Python audit restrictions are a test guard, not an OS sandbox.
"""
from contextlib import closing, contextmanager
import http.client
import json
from pathlib import Path
import socket
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time

BOOTSTRAP = r'''
import os, runpy, sys
from pathlib import Path
port = int(sys.argv[1])
root = Path(os.environ['OPENRF_TEST_ROOT'])
def guard(event, args):
    if event in ('socket.connect', 'socket.bind'):
        addr = args[1]
        if not isinstance(addr, tuple) or addr[:2] != ('127.0.0.1', port):
            raise RuntimeError('Installed CLI check prohibits non-fixture sockets')
    if event in ('socket.getaddrinfo', 'socket.gethostbyname', 'socket.gethostbyaddr') and args[0] != '127.0.0.1':
        raise RuntimeError('Installed CLI check prohibits external DNS')
    if event in ('subprocess.Popen', 'os.system', 'os.posix_spawn', 'os.exec'):
        raise RuntimeError('Installed CLI check prohibits native command launches')
sys.addaudithook(guard)
import openrf
if not Path(openrf.__file__).resolve().is_relative_to(root / 'installed'):
    raise RuntimeError('Wrong installed package')
sys.argv = ['openrf', '--port', str(port), '--db', sys.argv[2]]
runpy.run_module('openrf', run_name='__main__')
'''


def require(value, message):
    if not value:
        raise RuntimeError(message)


def free_port():
    with closing(socket.socket()) as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def request(port, path, token=None):
    headers = {'Authorization': 'Bearer ' + token} if token else {}
    with closing(http.client.HTTPConnection('127.0.0.1', port, timeout=5)) as conn:
        conn.request('GET', path, headers=headers)
        response = conn.getresponse()
        return response.status, response.read()


def command(port, db):
    return [sys.executable, '-S', '-B', '-c', BOOTSTRAP, str(port), str(db)]


def rejected(root, env, port, db, expected):
    result = subprocess.run(command(port, db), cwd=root, env=env, capture_output=True,
                            text=True, timeout=30)
    require(result.returncode != 0 and expected in result.stderr,
            f'Expected CLI failure was not observed: {expected}\n{result.stderr[-2000:]}')
    print(f'PASS: rejected startup ({expected})', flush=True)


@contextmanager
def running(root, env, port, db, token_path):
    require(not token_path.exists(), 'Unexpected pre-existing fixture credential')
    with tempfile.TemporaryFile(mode='w+t', encoding='utf-8', dir=root) as log:
        proc = subprocess.Popen(command(port, db), cwd=root, env=env, stdout=log, stderr=log)
        try:
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    raise RuntimeError('Installed CLI exited before readiness')
                if token_path.is_file():
                    token = token_path.read_text('ascii').strip()
                    try:
                        status, body = request(port, '/api/meta', token)
                    except OSError:
                        time.sleep(.05)
                        continue
                    require(status == 200 and json.loads(body)['version'] == env['OPENRF_TEST_VERSION'],
                            'Installed CLI returned wrong version or credential')
                    break
                time.sleep(.05)
            else:
                raise RuntimeError('Installed CLI startup deadline exceeded')
            require(stat.S_IMODE(token_path.stat().st_mode) == 0o600, 'Credential permissions')
            require(stat.S_IMODE(token_path.parent.stat().st_mode) == 0o700, 'Runtime directory permissions')
            yield token
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
                    raise RuntimeError('Installed CLI did not stop on SIGTERM')
            if proc.returncode != 0:
                log.seek(0)
                raise RuntimeError('Installed CLI failed:\n' + log.read()[-4000:])
    require(not token_path.exists(), 'Credential remained after shutdown')
    with closing(socket.socket()) as sock:
        sock.settimeout(2)
        require(sock.connect_ex(('127.0.0.1', port)) != 0, 'Listener remained after shutdown')
    with closing(sqlite3.connect(db)) as conn:
        require(conn.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'Installed database integrity failure')
        require(not conn.execute('PRAGMA foreign_key_check').fetchall(), 'Installed database foreign-key failure')


def check(root, base_env):
    source = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(source))
    try:
        from openrf.optional_features import DISABLEABLE
    finally:
        sys.path.pop(0)
    for profile, disabled in (('default', ''), ('reduced', ','.join(sorted(DISABLEABLE)))):
        home = root / ('cli-' + profile)
        home.mkdir()
        env = dict(base_env, HOME=str(home), XDG_DATA_HOME=str(home / 'data'),
                   XDG_CONFIG_HOME=str(home / 'config'), XDG_CACHE_HOME=str(home / 'cache'),
                   XDG_RUNTIME_DIR=str(home / 'runtime'), OPENRF_DISABLED_FEATURES=disabled,
                   OPENRF_DISABLE_NATIVE_KIWIX='1', OPENRF_VALHALLA_AUTOSTART='0')
        db = home / 'database' / 'openrf.sqlite3'
        port = free_port()
        token_path = home / '.local/share/openrf/runtime' / f'admin-{port}.token'
        require(not db.exists(), 'Expected a fresh CLI database')
        with running(root, env, port, db, token_path) as token:
            for path in ('/', '/api/observations'):
                require(request(port, path)[0] == 401, f'Unauthenticated {path}')
            for path in ('/', '/static/app.js', '/api/observations', '/api/vector/styles/dark.json?offline=1',
                         '/api/vector/tiles/8/42/97.pbf', '/api/vector/fonts/Noto%20Sans%20Regular/0-255.pbf'):
                status, body = request(port, path, token)
                require(status == 200 and bool(body), f'Installed offline asset/API failed: {path}')
            status, body = request(port, '/api/emergency/backup/status', token)
            require(status == 200 and json.loads(body)['available'] is False,
                    'Optional encryption must be unavailable with site-packages disabled')
            status, body = request(port, '/api/device/features', token)
            require(status == 200, 'Missing installed feature status')
            features = json.loads(body)['features']
            require(DISABLEABLE <= features.keys(), 'Missing optional service status')
            for name in DISABLEABLE:
                require(features[name]['state'] == ('disabled' if disabled else 'initialized'),
                        f'Unexpected {profile} service status: {name}')
            if profile == 'default':
                rejected(root, env, port, home / 'other-db' / 'openrf.sqlite3', 'Address already in use')
                second_port = free_port()
                rejected(root, env, second_port, db, 'another recovery operation holds the database lock')
                require(token_path.read_text('ascii').strip() == token, 'Live credential was replaced')
                require(request(port, '/api/meta', token)[0] == 200, 'Original server affected by rejection')
        token_path.parent.chmod(0o755)
        rejected(root, env, port, db, 'runtime directory must be owner-only')
        require(not token_path.exists(), 'Rejected startup published a token')
        token_path.parent.chmod(0o700)
        with running(root, env, port, db, token_path) as new_token:
            require(new_token != token and request(port, '/api/meta', token)[0] == 401,
                    'Old launch credential remained valid')
        print(f'PASS: installed CLI {profile} profile, offline assets, credential rotation and shutdown', flush=True)
