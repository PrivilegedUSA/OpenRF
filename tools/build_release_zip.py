"""Build/verify a deterministic Windows-compatible cumulative OpenRF ZIP.

Use a clean staged project, never a live installation containing personal data.
CLI builds and verifies complete releases; build(..., complete=False) supports
small structural test fixtures. No extraction or installation is performed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import tempfile
import tomllib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

RESERVED = {'.git', '.openrf-state', 'local-data', 'credentials',
            'update-openrf.ps1', 'setup-openrf.ps1', '.gitignore', '.env'}
CACHES = {'__pycache__', '.pytest_cache', '.ruff_cache', '.mypy_cache', '.venv',
          'node_modules', 'node_modules.windows-backup'}
VERSION = r'[0-9]+\.[0-9]+\.[0-9]+'
REQUIRED = {'openrf/__init__.py', 'openrf/__main__.py', 'openrf/server.py',
            'openrf/static/index.html', 'openrf/static/weather.js', 'openrf/static/navigation-workspaces.mjs', 'pyproject.toml',
            'README.md', 'CHANGELOG.md', 'BUNDLE_FORMAT.md', 'LICENSE', 'COPYRIGHT',
            'tools/openrf-electron/backend.js', 'tools/openrf-electron/package.json',
            'tools/openrf-electron/package-lock.json', 'tools/test-openrf-linux.sh',
            'tools/frontend_html/shell-start.html', 'tools/frontend_html/order.json',
            'tests/test_release_versions_v175.py', '.github/workflows/openrf-linux.yml',
            'requirements-dev.txt', 'tools/check_dev_quality.py', 'tools/sync_release_version.py',
            'tools/check_release_bundle.py'}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'Duplicate JSON key: {key}')
        result[key] = value
    return result


def read_manifest(data: bytes) -> dict:
    manifest = json.loads(data, object_pairs_hook=unique_object)
    if (not isinstance(manifest, dict) or set(manifest) != {'project', 'formatVersion', 'version'}
            or manifest['project'] != 'OpenRF' or type(manifest['formatVersion']) is not int
            or manifest['formatVersion'] != 1 or not isinstance(manifest['version'], str)
            or not re.fullmatch(VERSION, manifest['version'])):
        raise ValueError('Invalid OpenRF bundle manifest.')
    return manifest


def check_name(name: str) -> list[str]:
    parts = name.removesuffix('/').split('/')
    if name != 'openrf-bundle.json' and parts[0] != 'project':
        raise ValueError(f'Path outside project/: {name}')
    for part in parts:
        lower = part.casefold()
        if (not part or part in ('.', '..') or part.endswith((' ', '.'))
                or re.search(r'[<>:"\\|?*\x00-\x1f]', part)
                or re.fullmatch(r'(?:con|prn|aux|nul|conin\$|conout\$|com[1-9¹²³]|lpt[1-9¹²³])',
                                lower.split('.')[0].rstrip(' '))):
            raise ValueError(f'Unsafe Windows archive path: {name}')
        if (lower in RESERVED or lower.startswith('.env.') or lower in CACHES
                or lower.endswith(('.pyc', '.pyo', '.pem', '.key', '.pfx', '.p12', '.sqlite', '.sqlite3', '.db', '.sqlite-wal', '.sqlite3-wal', '.db-wal', '.sqlite-shm', '.sqlite3-shm', '.db-shm'))):
            raise ValueError(f'Reserved local/user-managed or generated content: {name}')
    if len(parts) == 1 and parts[0] == 'project' and not name.endswith('/'):
        raise ValueError('project must be a directory')
    return parts


def check_paths(names: list[str]) -> None:
    explicit = set()
    spellings = {}
    files = set()
    dirs = set()
    for name in names:
        parts = check_name(name)
        key = '/'.join(parts).casefold()
        if key in explicit:
            raise ValueError(f'Duplicate/case-colliding archive path: {name}')
        explicit.add(key)
        for index in range(1, len(parts) + 1):
            spelling = '/'.join(parts[:index])
            folded = spelling.casefold()
            if spellings.setdefault(folded, spelling) != spelling:
                raise ValueError(f'Case-colliding archive path: {name}')
            (dirs if index < len(parts) or name.endswith('/') else files).add(folded)
    if dirs & files:
        raise ValueError('Archive file/directory collision')


def check_release(archive: ZipFile, version: str) -> None:
    names = set(archive.namelist())
    missing = {'project/' + name for name in REQUIRED} - names
    if missing:
        raise ValueError('Missing release files: ' + ', '.join(sorted(missing)))

    def read(name: str) -> str:
        return archive.read('project/' + name).decode('utf-8')

    if not re.fullmatch(r'__version__\s*=\s*"' + re.escape(version) + r'"\s*', read('openrf/__init__.py')):
        raise ValueError('Manifest/backend version mismatch')
    for name, marker in [('openrf/static/weather.js', f'/* OpenRF v{version} weather hub'),
                         ('tools/openrf-electron/backend.js', f"const EXPECTED_VERSION = '{version}';"),
                         ('BUNDLE_FORMAT.md', f'"version": "{version}"')]:
        if marker not in read(name):
            raise ValueError(f'Release version mismatch: {name}')
    shell = read('tools/frontend_html/shell-start.html')
    html = read('openrf/static/index.html')
    order = json.loads(read('tools/frontend_html/order.json'))
    if (not isinstance(order, list) or not order or any(not isinstance(n, str) or not re.fullmatch(
            r'(?:shell-(?:start|end)|page-[a-z-]+)\.html', n) for n in order)
            or len(set(order)) != len(order) or order[0] != 'shell-start.html' or order[-1] != 'shell-end.html'):
        raise ValueError('Invalid frontend fragment order')
    fragments = {n for n in names if re.fullmatch(r'project/tools/frontend_html/[^/]+\.html', n)}
    if fragments != {'project/tools/frontend_html/' + n for n in order}:
        raise ValueError('Frontend fragment inventory mismatch')
    if html != ''.join(read('tools/frontend_html/' + n) for n in order):
        raise ValueError('Generated frontend mismatch')
    if (f'FIELD CONSOLE · {version}' not in shell or not re.findall(r'/static/[^"\s?]+\?v=(' + VERSION + ')', shell)
            or any(v != version for v in re.findall(r'/static/[^"\s?]+\?v=(' + VERSION + ')', shell))):
        raise ValueError('Frontend release version mismatch')
    for asset in re.findall(r'\b(?:src|href)="(/static/[^"?]+)\?v=' + VERSION + r'"', shell):
        if 'project/openrf' + asset not in names:
            raise ValueError(f'Missing versioned frontend asset: {asset}')
    for module in ('navigation-workspaces.mjs', 'event-bindings.mjs'):
        imports = re.findall(r'\./([a-z-]+\.mjs)\?v=(' + VERSION + ')', read('openrf/static/' + module))
        if not imports or any(v != version or 'project/openrf/static/' + asset not in names for asset, v in imports):
            raise ValueError('Workspace module import/version mismatch')
    metadata = tomllib.loads(read('pyproject.toml'))
    if (metadata['project']['requires-python'] != '>=3.11' or metadata['project']['dependencies'] != []
            or metadata['tool']['setuptools']['dynamic']['version'] != {'attr': 'openrf.__version__'}):
        raise ValueError('Python package metadata mismatch')
    package = json.loads(read('tools/openrf-electron/package.json'))
    lock = json.loads(read('tools/openrf-electron/package-lock.json'))
    if not package['version'] == lock['version'] == lock['packages']['']['version'] == version:
        raise ValueError('Electron release version mismatch')


def verify(path: Path, *, complete: bool = True, expected_name: str | None = None) -> dict:
    with ZipFile(path) as archive:
        names = archive.namelist()
        check_paths(names)
        if names.count('openrf-bundle.json') != 1 or 'project/' not in names:
            raise ValueError('Missing bundle manifest or project/ directory')
        for info in archive.infolist():
            mode = info.external_attr >> 16
            if (info.orig_filename != info.filename or info.extra or info.extract_version >= 45
                    or info.file_size >= 2**32 or info.compress_size >= 2**32
                    or info.flag_bits & 1 or info.compress_type not in (ZIP_STORED, ZIP_DEFLATED)
                    or stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR)
                    or (info.is_dir() and (info.file_size or stat.S_IFMT(mode) == stat.S_IFREG))
                    or (not info.is_dir() and stat.S_IFMT(mode) == stat.S_IFDIR)):
                raise ValueError(f'Unsupported ZIP entry: {info.filename}')
        if archive.testzip() is not None:
            raise ValueError('Archive CRC verification failed.')
        manifest = read_manifest(archive.read('openrf-bundle.json'))
        version = manifest['version']
        if (expected_name or path.name) != f'OpenRF-v{version}.zip':
            raise ValueError('Archive filename/manifest mismatch')
        if complete:
            check_release(archive, version)
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'file': str(path), 'version': version, 'entries': len(names),
            'bytes': path.stat().st_size, 'sha256': digest}


def build(source_root: Path, output: Path, *, complete: bool = True) -> dict:
    source_root = source_root.resolve()
    if output.is_symlink():
        raise ValueError('Output archive cannot be a symlink')
    output = output.resolve()
    manifest_file = source_root / 'openrf-bundle.json'
    project = source_root / 'project'
    if not manifest_file.is_file() or not project.is_dir() or manifest_file.is_symlink() or project.is_symlink():
        raise ValueError('Source must contain real ZIP-root openrf-bundle.json and project/.')
    manifest = read_manifest(manifest_file.read_bytes())
    if output.name != f"OpenRF-v{manifest['version']}.zip":
        raise ValueError('Unexpected archive filename')
    if output.is_relative_to(project):
        raise ValueError('Output archive cannot be under installable project/.')

    def skipped(path: Path) -> bool:
        parts = path.relative_to(project).parts
        return (path.name == '.DS_Store' or path.suffix in ('.pyc', '.pyo') or path.name in CACHES
                or (len(parts) == 1 and (parts[0] in ('build', 'dist') or parts[0].endswith('.egg-info')))
                or (parts[:2] == ('tools', 'openrf-electron') and len(parts) == 3
                    and parts[2] in ('dist', 'release')))

    dirs = [project]
    files = [manifest_file]
    def walk_error(error: OSError) -> None:
        raise error

    for folder, subdirs, filenames in os.walk(project, followlinks=False, onerror=walk_error):
        base = Path(folder)
        for name in list(subdirs) + filenames:
            path = base / name
            if skipped(path):
                if name in subdirs:
                    subdirs.remove(name)
                continue
            if path.is_symlink() or not (path.is_dir() or path.is_file()):
                raise ValueError('Release source must not contain symlinks or special files.')
            (dirs if path.is_dir() else files).append(path)
    names = [p.relative_to(source_root).as_posix() + '/' for p in dirs] + [p.relative_to(source_root).as_posix() for p in files]
    check_paths(names)
    stamp = (2026, 11, 21, 12, 0, 0)
    # Keep a previous good output intact if writing or validation fails.
    fd, temporary = tempfile.mkstemp(prefix='.openrf-build-', suffix='.zip', dir=output.parent)
    os.close(fd)
    temp = Path(temporary)
    try:
        with ZipFile(temp, 'w', compression=ZIP_DEFLATED, compresslevel=6, allowZip64=False) as archive:
            for directory in sorted(dirs):
                info = ZipInfo(directory.relative_to(source_root).as_posix() + '/', date_time=stamp)
                info.create_system = 0
                info.external_attr = 0x10
                archive.writestr(info, b'')
            for file in [manifest_file] + sorted(files[1:]):
                info = ZipInfo(file.relative_to(source_root).as_posix(), date_time=stamp)
                info.create_system = 0
                archive.writestr(info, file.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=6)
        result = verify(temp, complete=complete, expected_name=output.name)
        os.replace(temp, output)
    finally:
        temp.unlink(missing_ok=True)
    result['file'] = str(output)
    return result


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source-root', type=Path)
    cli.add_argument('--output', type=Path)
    cli.add_argument('--verify', type=Path, help='Verify an existing complete release')
    args = cli.parse_args()
    if args.verify and not (args.source_root or args.output):
        result = verify(args.verify)
    elif args.source_root and args.output and not args.verify:
        result = build(args.source_root, args.output, complete=True)
    else:
        cli.error('Use --verify ZIP or --source-root ROOT --output ZIP')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
