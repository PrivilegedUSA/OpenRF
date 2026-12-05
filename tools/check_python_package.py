#!/usr/bin/env python3
"""Build and smoke-test a local wheel in a disposable directory, without downloads.

Requires pip and setuptools >=77 already installed in the selected interpreter.
No installation into the operator's Python, no upload, no native hardware use.
"""
from __future__ import annotations

import os
from email.parser import BytesParser
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from check_installed_cli import check as check_installed_cli

ROOT = Path(__file__).resolve().parents[1]


def run(*args: str, cwd: Path, env: dict[str, str] | None = None) -> None:
    subprocess.run([sys.executable, *args], cwd=cwd, env=env, check=True, timeout=180)


def verify_wheel(wheel: Path, source: Path, version: str) -> int:
    prefix = f'openrf-{version}.dist-info/'
    expected = {p.relative_to(source).as_posix(): p for p in (source / 'openrf').rglob('*')
                if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'}
    with ZipFile(wheel) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or archive.testzip() is not None:
            raise ValueError('Invalid wheel entries or CRC')
        if {n for n in names if n.startswith('openrf/')} != set(expected):
            raise ValueError('Wheel package files differ from managed source')
        for name, path in expected.items():
            if archive.read(name) != path.read_bytes():
                raise ValueError(f'Wheel content mismatch: {name}')
        metadata = BytesParser().parsebytes(archive.read(prefix + 'METADATA'))
        if (metadata['Name'] != 'openrf' or metadata['Version'] != version
                or metadata['Requires-Python'] != '>=3.11'
                or metadata['License-Expression'] != 'GPL-3.0-or-later'):
            raise ValueError('Wheel metadata mismatch')
        if any('; extra ==' not in req for req in metadata.get_all('Requires-Dist', [])):
            raise ValueError('Unexpected mandatory wheel dependency')
        for name in ('LICENSE', 'COPYRIGHT', 'docs/THIRD_PARTY.md',
                     'docs/OPENRF_MAP_STYLE_NOTICES.md', 'openrf/vendor_qrcode/LICENSE'):
            if archive.read(prefix + 'licenses/' + name) != (source / name).read_bytes():
                raise ValueError(f'Wheel license/notice mismatch: {name}')
        if 'openrf = openrf.server:main' not in archive.read(prefix + 'entry_points.txt').decode():
            raise ValueError('Missing OpenRF command entry point')
        if any(n not in expected and not n.startswith(prefix) for n in names):
            raise ValueError('Unexpected wheel files outside package or metadata')
    return len(expected)


SMOKE = '''
import http.client, os, pathlib, threading
import openrf
from openrf.server import create_server
from openrf.storage import Repository
root = pathlib.Path(os.environ['OPENRF_TEST_ROOT'])
assert pathlib.Path(openrf.__file__).is_relative_to(root / 'installed')
assert openrf.__version__ == os.environ['OPENRF_TEST_VERSION']
server = create_server(Repository(root / 'data' / 'openrf.sqlite3'), port=0)
worker = threading.Thread(target=server.serve_forever, daemon=True)
worker.start()
try:
    for path, auth, expected in [('/api/health', False, 200), ('/', False, 401),
                                 ('/', True, 200), ('/static/app.js', True, 200),
                                 ('/api/meta', True, 200)]:
        conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=10)
        try:
            conn.request('GET', path, headers={'Authorization': 'Bearer ' + server.admin_token} if auth else {})
            response = conn.getresponse()
            body = response.read()
            assert response.status == expected, (path, response.status)
            if path == '/' and auth:
                assert b'FIELD CONSOLE' in body
        finally:
            conn.close()
finally:
    server.shutdown()
    worker.join(5)
    assert not worker.is_alive()
    assert server.server_close(), "Incomplete installed-server shutdown"
print('PASS: installed wheel starts an authenticated loopback server with stdlib-only imports')
'''


def main() -> None:
    version = (ROOT / 'openrf/__init__.py').read_text('utf-8').split('"')[1]
    with tempfile.TemporaryDirectory(prefix='openrf-package-check-') as temp:
        root = Path(temp)
        source = root / 'source'
        source.mkdir()
        for name in ('pyproject.toml', 'LICENSE', 'COPYRIGHT'):
            shutil.copy2(ROOT / name, source / name)
        shutil.copytree(ROOT / 'openrf', source / 'openrf',
                        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        (source / 'docs').mkdir()
        for name in ('THIRD_PARTY.md', 'OPENRF_MAP_STYLE_NOTICES.md'):
            shutil.copy2(ROOT / 'docs' / name, source / 'docs' / name)
        shutil.copytree(ROOT / 'docs/licenses', source / 'docs/licenses')
        wheels = root / 'wheels'
        run('-m', 'pip', 'wheel', '--disable-pip-version-check', '--no-cache-dir', '--no-deps',
            '--no-index', '--no-build-isolation', '-w', str(wheels), '.', cwd=source)
        wheel = wheels / f'openrf-{version}-py3-none-any.whl'
        count = verify_wheel(wheel, source, version)
        run('-m', 'pip', 'install', '--disable-pip-version-check', '--no-cache-dir', '--no-index',
            '--no-deps', '--target', str(root / 'installed'), str(wheel), cwd=root)
        env = {k: v for k, v in os.environ.items() if k in ('PATH', 'LANG', 'LC_ALL', 'TZ')}
        (root / 'home').mkdir()
        env.update(HOME=str(root / 'home'), PYTHONPATH=str(root / 'installed'),
                   OPENRF_TEST_ROOT=str(root), OPENRF_TEST_VERSION=version,
                   OPENRF_DISABLE_NATIVE_KIWIX='1', OPENRF_VALHALLA_AUTOSTART='0')
        run('-S', '-m', 'openrf', '--help', cwd=root, env=env)
        run('-S', str(root / 'installed/bin/openrf'), '--help', cwd=root, env=env)
        run('-S', '-c', SMOKE, cwd=root, env=env)
        check_installed_cli(root, env)
        print(f'PASS: {count} wheel package files verified byte-for-byte; metadata, licenses and installed startup checked')


if __name__ == '__main__':
    main()
