"""Inspect a built Debian archive without installing or executing it.

Use --source-root to additionally compare every packaged OpenRF source file
and notice byte-for-byte against the reviewed source tree.
"""
from __future__ import annotations

import argparse
import hashlib
import posixpath
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path, PurePosixPath
from typing import BinaryIO

RESOURCE = 'opt/OpenRF/resources/'
APP = RESOURCE + 'project/openrf/'
EXECUTABLE = 'opt/OpenRF/openrf'
NOTICES = ('LICENSE', 'COPYRIGHT', 'docs/THIRD_PARTY.md', 'docs/OPENRF_MAP_STYLE_NOTICES.md')
REQUIRED = (EXECUTABLE, APP + '__init__.py', APP + '__main__.py', APP + 'static/index.html',
            RESOURCE + 'pi-startup.py', RESOURCE + 'app.asar',
            'usr/share/applications/org.openrf.fieldconsole.desktop',
            'opt/OpenRF/LICENSE.electron.txt', 'opt/OpenRF/LICENSES.chromium.html',
            *(RESOURCE + n for n in NOTICES), APP + 'vendor_qrcode/LICENSE')
MACHINES = {'amd64': 62, 'arm64': 183}
FORBIDDEN = {'.git', '.openrf-state', 'local-data', 'credentials', 'node_modules',
             '__pycache__', '.venv', '.env', '.gitignore', 'update-openrf.ps1', 'setup-openrf.ps1'}
SUFFIXES = ('.sqlite', '.sqlite3', '.db', '.key', '.pem', '.p12', '.pfx', '.pyc', '.pyo',
            '.sqlite-wal', '.sqlite3-wal', '.db-wal', '.sqlite-shm', '.sqlite3-shm', '.db-shm')


def _dpkg(*args: str) -> str:
    result = subprocess.run(('dpkg-deb', *args), capture_output=True,
                            text=True, check=False, timeout=60)
    if result.returncode:
        raise ValueError(f'dpkg-deb failed ({result.returncode}): {result.stderr.strip()}')
    return result.stdout.strip()


def _name(name: str) -> str:
    if name in ('.', './'):
        return ''
    name = name.removeprefix('./').rstrip('/')
    parts = name.split('/')
    if any(not p or p in ('.', '..') or '\\' in p or any(ord(c) < 32 for c in p) for p in parts):
        raise ValueError(f'Unsafe Debian payload path: {name!r}')
    if any(p.casefold() in FORBIDDEN or p.casefold().startswith('.env.')
           or p.casefold().endswith(SUFFIXES) for p in parts):
        raise ValueError(f'Forbidden local data/build content: {name}')
    return name


def _digest(stream: BinaryIO) -> str:
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b''):
        h.update(block)
    return h.hexdigest()


def source_inventory(root: Path) -> dict[str, Path]:
    result = {RESOURCE + n: root / n for n in NOTICES}
    result[RESOURCE + 'pi-startup.py'] = root / 'tools/openrf-electron/pi-startup.py'
    for p in (root / 'openrf').rglob('*'):
        rel = p.relative_to(root / 'openrf')
        if '__pycache__' in rel.parts or p.suffix == '.pyc' or p.name == '.DS_Store':
            continue
        if p.is_symlink():
            raise ValueError(f'Symlink in managed source: {p}')
        if p.is_file():
            result[APP + rel.as_posix()] = p
    for p in sorted((root / 'docs/licenses').glob('*.txt')):
        result[RESOURCE + 'docs/licenses/' + p.name] = p
    for name, p in result.items():
        _name(name)
        if not p.is_file() or p.is_symlink():
            raise ValueError(f'Missing or linked managed source: {p}')
    return result


def verify_payload(stream: BinaryIO, version: str, architecture: str,
                   source: Path | None = None) -> int:
    expected = source_inventory(source) if source is not None else {}
    paths: dict[str, str] = {}
    links: dict[str, str] = {}
    matched: set[str] = set()
    with tarfile.open(fileobj=stream, mode='r|') as archive:
        for member in archive:
            name = _name(member.name)
            if name in paths:
                raise ValueError(f'Duplicate Debian payload path: {name}')
            if member.isdir():
                paths[name] = 'dir'
                continue
            if not name:
                raise ValueError('Invalid payload root')
            if member.issym():
                if name == RESOURCE.rstrip('/') or name.startswith(RESOURCE) or name in REQUIRED or name in expected:
                    raise ValueError(f'Unexpected link in managed payload: {name}')
                target = member.linkname
                if not target or '\\' in target or any(ord(c) < 32 for c in target):
                    raise ValueError(f'Unsafe Debian link: {name}')
                # Debian launchers can link to an absolute path within the package.
                resolved = posixpath.normpath(target.lstrip('/') if target.startswith('/') else
                                               posixpath.join(posixpath.dirname(name), target))
                links[name] = _name(resolved)
                paths[name] = 'link'
                continue
            if not member.isfile():
                raise ValueError(f'Unsupported Debian payload entry: {name}')
            paths[name] = 'file'
            if name not in REQUIRED and name not in expected:
                continue
            file = archive.extractfile(member)
            if file is None or (name in REQUIRED and not member.size):
                raise ValueError(f'Empty or unreadable required payload: {name}')
            with file:
                if name == EXECUTABLE:
                    header = file.read(64)
                    if (len(header) < 64 or header[:6] != b'\x7fELF\x02\x01'
                            or int.from_bytes(header[18:20], 'little') != MACHINES[architecture]
                            or not member.mode & 0o111):
                        raise ValueError(f'Executable ELF architecture/mode mismatch: {architecture}')
                elif name == APP + '__init__.py':
                    data = file.read(4097)
                    if not re.fullmatch(rb'__version__\s*=\s*"' + re.escape(version.encode()) + rb'"\s*', data):
                        raise ValueError('Packaged Python version mismatch')
                    if name in expected and data != expected[name].read_bytes():
                        raise ValueError(f'Packaged source mismatch: {name}')
                elif name in expected:
                    with expected[name].open('rb') as original:
                        if _digest(file) != _digest(original):
                            raise ValueError(f'Packaged source mismatch: {name}')
            if name in expected:
                matched.add(name)
    for name in paths:
        for parent in PurePosixPath(name).parents:
            key = '' if str(parent) == '.' else str(parent)
            if key in paths and paths[key] != 'dir':
                raise ValueError(f'Debian payload parent is not a directory: {name}')
    for name, target in links.items():
        if paths.get(target) not in ('file', 'dir'):
            raise ValueError(f'Debian link target is absent or linked: {name}')
    missing = set(REQUIRED) - {n for n, kind in paths.items() if kind == 'file'}
    if missing:
        raise ValueError(f'Package missing required files: {sorted(missing)}')
    if source is not None:
        actual = {n for n, kind in paths.items() if n.startswith(APP) and kind != 'dir'}
        if expected.keys() - matched or actual != {n for n in expected if n.startswith(APP)}:
            raise ValueError(f'Packaged source inventory mismatch; missing={sorted(expected.keys() - matched)}, '
                             f'extra={sorted(actual - expected.keys())}')
    return len(matched)


def verify(path: Path, version: str, architecture: str,
           source: Path | None = None) -> dict[str, str]:
    if architecture not in MACHINES or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version):
        raise ValueError('Expected amd64/arm64 and a numeric release version.')
    if not path.is_file() or path.name != f'OpenRF-{version}-{architecture}.deb':
        raise ValueError(f'Missing expected package OpenRF-{version}-{architecture}.deb')
    for field, expected in [('Package', 'openrf'), ('Version', version), ('Architecture', architecture)]:
        actual = _dpkg('-f', str(path), field)
        if actual != expected:
            raise ValueError(f'{field} mismatch: expected {expected}, got {actual!r}')
    depends = _dpkg('-f', str(path), 'Depends')
    required_deps = {'python3 (>= 3.11)', 'libnss3', 'libgtk-3-0 | libgtk-3-0t64',
                     'libatspi2.0-0 | libatspi2.0-0t64', 'libasound2 | libasound2t64'}
    groups = {re.sub(r'\s+', ' ', group.strip()) for group in depends.split(',')}
    if not required_deps <= groups:
        raise ValueError(f'Missing mandatory Debian dependencies: {sorted(required_deps - groups)}')
    if _dpkg('-f', str(path), 'Homepage') != 'https://github.com/PrivilegedUSA/OpenRF':
        raise ValueError('Unexpected package homepage')
    maintainer = _dpkg('-f', str(path), 'Maintainer')
    if 'PrivilegedUSA' not in maintainer or 'localhost' in maintainer:
        raise ValueError('Missing public project maintainer name.')
    # Decompress to disposable storage, never extract paths or execute scripts.
    with tempfile.TemporaryFile() as payload:
        result = subprocess.run(('dpkg-deb', '--fsys-tarfile', str(path)), stdout=payload,
                                stderr=subprocess.PIPE, check=False, timeout=300)
        if result.returncode:
            raise ValueError(f'Unable to read Debian payload: {result.stderr.decode(errors="replace")}')
        payload.seek(0)
        count = verify_payload(payload, version, architecture, source)
    return {'package': str(path), 'version': version, 'architecture': architecture,
            'maintainer': maintainer, 'status': 'metadata, ELF and contents passed', 'source_files': str(count)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('version')
    parser.add_argument('architecture', choices=tuple(MACHINES))
    parser.add_argument('--source-root', type=Path)
    args = parser.parse_args()
    result = verify(args.package.resolve(), args.version, args.architecture, args.source_root)
    print('PASS: {package}: {status}; {source_files} source/notice files compared'.format(**result))


if __name__ == '__main__':
    main()
