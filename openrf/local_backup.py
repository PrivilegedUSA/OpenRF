"""Explicit stopped-app data archive. No HTTP, upload or live restore."""
from __future__ import annotations

import argparse
from contextlib import contextmanager, closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import secrets
import zipfile

from . import __version__, local_backup_crypto as crypto
from .restore import exclusive_lock, lock_path
from .storage_inventory import directory
from .survival_library import FORMATS

GROUPS = ('records', 'vault', 'maps', 'coverage', 'library', 'recordings', 'sdr', 'public_mesh')
MAX_ENTRIES = 100_000
MAX_BYTES = 256 * 1024**3
MAX_DEPTH = 16
CHUNK = 1024**2
EXCLUSIONS = ['Browser profile and preferences', 'Reticulum identities, keys, runtime and LXMF store',
              'Authentication tokens, signing keys, guest security identities and authorization, arbitrary data directories and OS credentials',
              'External routing containers, model and education stores, and unrecognized files',
              'Derived FCC overview cache and temporary/partial downloads']


def _stamp(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _safe_name(name):
    return bool(name and name not in ('.', '..') and not any(c in name for c in '\\/:\x00')
                and not any(ord(c) < 32 for c in name))


@contextmanager
def _file(path):
    with directory(path.parent) as parent:
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=parent)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError('Source must be a regular single-link file')
            yield stream, info


def _no_sidecars(path):
    with directory(path.parent) as fd:
        for suffix in ('-wal', '-shm', '-journal'):
            try:
                os.stat(path.name + suffix, dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                continue
            raise ValueError('SQLite sidecars present; close all writers safely before backup')


def _library_config(base):
    path = base / 'survival-library.sqlite3'
    try:
        with _file(path) as (_, info):
            _no_sidecars(path)
            with closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True)) as conn:
                settings = dict(conn.execute("SELECT key,value FROM settings WHERE key IN ('root','identity')"))
            if _stamp(path.stat()) != _stamp(info):
                raise ValueError('Library index changed')
    except FileNotFoundError:
        return None, None
    except sqlite3.Error as exc:
        raise ValueError('Could not read configured library root') from exc
    root = Path(settings['root']) if settings.get('root') else None
    if root is not None and (not root.is_absolute() or root == Path('/') or '..' in root.parts):
        raise ValueError('Unsafe configured library root')
    return root, settings.get('identity')


def _allowed(group, name):
    lower = name.lower()
    if name.startswith('.') and not (group == 'maps' and name in ('.openrf-map-areas.json', '.openrf-route-elevation.json')):
        return False
    if lower.endswith(('-wal', '-shm', '-journal', '.part', '.tmp', '.partial')):
        return False
    suffixes = {'maps': {'.mbtiles', '.pmtiles', '.hgt', '.tif', '.tiff', '.json', '.geojson', '.png', '.jpg', '.webp'},
                'coverage': {'.sqlite3', '.json'}, 'library': set(FORMATS),
                'recordings': {'.mp4', '.mkv', '.avi', '.webm', '.jpg', '.jpeg', '.json'},
                'sdr': {'.raw', '.iq', '.bin', '.json', '.csv', '.wav', '.sigmf-data', '.sigmf-meta'}}
    return Path(lower).suffix in suffixes[group]


def _plan(database, groups, destination):
    base = database.parent
    root, identity = _library_config(base)
    fixed = {'records': [database, base/(database.name+'.mesh-nodes.sqlite3'), base/'mesh-history.sqlite3',
                         base/'imported-trails.sqlite3', base/'survival-library.sqlite3',
                         base/'reticulum'/'reticulum-messages.sqlite3'],
             'vault': [base/(database.name+'.personal-vault')/'vault.orfv'],
             'public_mesh': [base/f'public-{name}.json' for name in ('reticulum','meshtastic','meshcore')]}
    trees = {'maps': [base/'maps', base/'maps-vector', base/'assets'], 'coverage': [base/'fcc-coverage'],
             'library': [root] if root else [], 'recordings': [base/'surveillance-recordings'], 'sdr': [base/'sdr-captures']}
    fixed['coverage'] = [base/'cellular-reference.sqlite3']
    if destination.is_relative_to(base) or (root and destination.is_relative_to(root)):
        raise ValueError('Choose a destination outside the data and configured library roots')
    if root and 'library' in groups and (base.is_relative_to(root) or root == base):
        raise ValueError('Library root overlaps private data; use separate manual backup')
    entries, missing, omitted = [], [], {}
    examined = 0
    total = 0
    def add(group, path, name, info):
        nonlocal total
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError('Unsafe source file (non-regular or linked)')
        if path == database or path.suffix.lower() in ('.sqlite3', '.mbtiles'):
            _no_sidecars(path)
        if not all(_safe_name(p) for p in name.split('/')):
            raise ValueError('Unsafe archive member name')
        total += info.st_size
        if total > MAX_BYTES or len(entries) >= MAX_ENTRIES:
            raise ValueError('Backup size or entry limit exceeded; choose fewer groups')
        entries.append((group, path, name, _stamp(info)))
    def walk(group, path, prefix, dev, depth):
        nonlocal examined
        if depth > MAX_DEPTH:
            raise ValueError('Backup directory depth limit exceeded')
        with directory(path) as fd:
            if os.fstat(fd).st_dev != dev:
                raise ValueError('Nested mount encountered; back it up separately')
            with os.scandir(fd) as scan:
                for entry in scan:
                    examined += 1
                    if examined > MAX_ENTRIES:
                        raise ValueError('Backup scan limit exceeded')
                    name = entry.name
                    info = entry.stat(follow_symlinks=False)
                    if name.startswith('.') and not (group == 'maps' and name in ('.openrf-map-areas.json', '.openrf-route-elevation.json')):
                        omitted[group] = omitted.get(group, 0)+1
                        continue
                    if not _safe_name(name) or info.st_dev != dev or stat.S_ISLNK(info.st_mode):
                        raise ValueError('Unsafe path, link or nested mount in selected store')
                    if stat.S_ISDIR(info.st_mode):
                        walk(group, path/name, prefix+'/'+name, dev, depth+1)
                    elif stat.S_ISREG(info.st_mode) and _allowed(group, name):
                        add(group, path/name, prefix+'/'+name, info)
                    else:
                        omitted[group] = omitted.get(group, 0)+1
    for group in groups:
        for path in fixed.get(group, []):
            name = 'data/'+path.relative_to(base).as_posix()
            try:
                with _file(path) as (_, info):
                    add(group, path, name, info)
            except FileNotFoundError:
                if path == database:
                    raise ValueError('Main database missing') from None
                missing.append(name)
        if group == 'library' and not root:
            missing.append('library (not configured)')
        for path in trees.get(group, []):
            prefix = 'library' if group == 'library' else 'data/'+path.relative_to(base).as_posix()
            try:
                with directory(path) as fd:
                    info = os.fstat(fd)
            except FileNotFoundError:
                missing.append(prefix)
                continue
            if group == 'library' and identity != f'{info.st_dev}:{info.st_ino}':
                raise ValueError('Configured library identity changed; review storage in OpenRF first')
            walk(group, path, prefix, info.st_dev, 0)
    if len({row[2].casefold() for row in entries}) != len(entries):
        raise ValueError('Conflicting archive names')
    summaries = {g: {'files': 0, 'bytes': 0} for g in groups}
    for group, _, _, stamp in entries:
        summaries[group]['files'] += 1
        summaries[group]['bytes'] += stamp[2]
    report = {'format': 'OpenRF-local-backup-v1', 'version': __version__, 'selected': list(groups),
              'not_selected': [g for g in GROUPS if g not in groups], 'missing': missing,
              'omitted_entries': omitted, 'categories': summaries, 'excluded': EXCLUSIONS, 'files': len(entries), 'logical_bytes': total,
              'library_root': str(root) if root else None, 'database_name': database.name,
              'encrypted': False, 'stopped_app_required': True}
    entries.sort(key=lambda row: row[2])
    fingerprint = hashlib.sha256(json.dumps([(g, name, stamp) for g, _, name, stamp in entries], ensure_ascii=True).encode())
    fingerprint.update(json.dumps(report, sort_keys=True, ensure_ascii=True).encode())
    report['plan_id'] = fingerprint.hexdigest()
    return entries, report


def create(database, output, groups=('records',), *, confirmation=None, preview=False, expected_plan=None, passphrase=None):
    database, output = Path(database).absolute(), Path(output).absolute()
    if '..' in database.parts or '..' in output.parts or not _safe_name(output.name) or output.suffix not in ('.zip', '.orfbackup'):
        raise ValueError('Use safe absolute paths and a .zip or .orfbackup destination')
    encrypted = output.suffix == '.orfbackup'
    if (encrypted and not preview and passphrase is None) or (not encrypted and passphrase is not None):
        raise ValueError('Encrypted .orfbackup requires a passphrase; .zip is plaintext')
    groups = tuple(dict.fromkeys(groups))
    if not groups or any(g not in GROUPS for g in groups):
        raise ValueError('Select known backup groups')
    if not preview and confirmation != 'CREATE PRIVATE BACKUP':
        raise ValueError('Explicit CREATE PRIVATE BACKUP confirmation required')
    with directory(database.parent) as source_fd, directory(output.parent) as dest_fd:
        try:
            lock_info = os.stat(lock_path(database).name, dir_fd=source_fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            if not stat.S_ISREG(lock_info.st_mode) or lock_info.st_nlink != 1 or lock_info.st_uid != os.getuid():
                raise ValueError('Unsafe recovery lock file')
        with _file(database):
            pass
        with exclusive_lock(database):
            entries, report = _plan(database, groups, output)
            if not entries:
                raise ValueError('No selected files available')
            # Bind the reviewed plan to the chosen protection mode.
            report['plan_id'] = hashlib.sha256((report['plan_id'] + (':encrypted' if encrypted else '')).encode()).hexdigest() if encrypted else report['plan_id']
            if expected_plan is not None and expected_plan != report['plan_id']:
                raise ValueError('Source inventory changed since preview; review again')
            capacity = os.fstatvfs(dest_fd)
            free = capacity.f_bavail * capacity.f_frsize
            required = report['logical_bytes'] + 2*1024**2 + len(entries)*4096
            if encrypted:
                required += (required // crypto.CHUNK + 2) * crypto.TAG + crypto.HEADER
            report.update(free_bytes=free, required_bytes=required, space_ok=free >= required, encrypted=encrypted)
            try:
                os.stat(output.name, dir_fd=dest_fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise ValueError('Destination already exists; choose a new filename')
            if preview:
                return report
            if free < required:
                raise ValueError('Insufficient destination free space')
            # Private temporary file in the destination. Publish with no-overwrite hard link.
            temp = '.openrf-backup-' + secrets.token_hex(16)
            fd = os.open(temp, os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_NOFOLLOW, 0o600, dir_fd=dest_fd)
            try:
                with os.fdopen(fd, 'w+b') as stream:
                    os.fchmod(stream.fileno(), 0o600)
                    if os.fstat(stream.fileno()).st_mode & 0o077:
                        raise ValueError('Destination cannot enforce private file permissions')
                    # Inner ZIP format stays compatible; the outer envelope supplies encryption.
                    manifest = dict(report, encrypted=False, created_utc=datetime.now(timezone.utc).isoformat(), members=[])
                    sink = crypto.Writer(stream, passphrase) if encrypted else stream
                    with zipfile.ZipFile(sink, 'w', compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
                        for group, path, name, stamp in entries:
                            with _file(path) as (source, info):
                                if _stamp(info) != stamp:
                                    raise ValueError('Source changed after inventory')
                                digest = hashlib.sha256()
                                size = 0
                                with archive.open(name, 'w', force_zip64=True) as member:
                                    while chunk := source.read(CHUNK):
                                        size += len(chunk)
                                        if size > stamp[2]:
                                            raise ValueError('Source grew during backup')
                                        digest.update(chunk)
                                        member.write(chunk)
                                if size != stamp[2] or _stamp(os.fstat(source.fileno())) != stamp:
                                    raise ValueError('Source changed during backup')
                            manifest['members'].append(dict(group=group, name=name, bytes=size, sha256=digest.hexdigest()))
                        # Reject changes to the reviewed selection before completing the archive.
                        final, final_report = _plan(database, groups, output)
                        if encrypted:
                            final_report['plan_id'] = hashlib.sha256((final_report['plan_id'] + ':encrypted').encode()).hexdigest()
                            final_report['encrypted'] = True
                        if final != entries or final_report != {k: report[k] for k in final_report}:
                            raise ValueError('Source inventory changed during backup')
                        archive.writestr('manifest.json', json.dumps(manifest, indent=2, ensure_ascii=True))
                    if encrypted:
                        sink.finish()
                    stream.flush()
                    os.fsync(stream.fileno())
                os.link(temp, output.name, src_dir_fd=dest_fd, dst_dir_fd=dest_fd, follow_symlinks=False)
                try:
                    os.fsync(dest_fd)
                except OSError:
                    # A failed directory sync means publication durability is unknown.
                    if os.stat(temp, dir_fd=dest_fd, follow_symlinks=False) == os.stat(output.name, dir_fd=dest_fd, follow_symlinks=False):
                        os.unlink(output.name, dir_fd=dest_fd)
                    raise
            finally:
                os.unlink(temp, dir_fd=dest_fd)
            return dict(report, created=True, output=str(output))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path.home()/'.local/share/openrf/openrf.sqlite3')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--include', nargs='+', choices=GROUPS, default=['records'])
    parser.add_argument('--preview', action='store_true')
    args = parser.parse_args(argv)
    try:
        report = create(args.db, args.output, args.include, preview=True)
        print(json.dumps(report, indent=2))
        if not args.preview:
            print('Stop OpenRF and all external writers.')
            passphrase = None
            if report['encrypted']:
                passphrase = crypto.prompt('Backup passphrase: ')
                if passphrase != crypto.prompt('Repeat backup passphrase: '):
                    raise ValueError('Passphrases do not match')
            else:
                print('WARNING: Unencrypted private archive. Use trusted encrypted storage.')
            confirmation = input('Type CREATE PRIVATE BACKUP to continue: ')
            print(json.dumps(create(args.db, args.output, args.include, confirmation=confirmation, expected_plan=report['plan_id'], passphrase=passphrase), indent=2))
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.exit(1, f'Backup not completed: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
