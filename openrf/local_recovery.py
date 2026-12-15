"""Verify a local backup and recover into a new private directory, never live data."""
from __future__ import annotations

import argparse
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import struct
import zipfile

from . import local_backup_crypto as crypto
from .local_backup import (CHUNK, GROUPS, MAX_BYTES, MAX_DEPTH, MAX_ENTRIES,
                           _allowed, _file, _no_sidecars, _safe_name, _stamp)
from .storage_inventory import directory

MANIFEST_LIMIT = 128 * 1024**2
CENTRAL_LIMIT = 128 * 1024**2
CONFIRMATION = 'RECOVER PRIVATE COPY'


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate manifest key')
        result[key] = value
    return result


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _count(value):
    return type(value) is int and value >= 0


def _member_group(name, database):
    parts = name.split('/')
    _require(len(name.encode('utf-8')) <= 4096 and 2 <= len(parts) <= MAX_DEPTH+3
             and all(_safe_name(p) and len(p.encode('utf-8')) <= 255 for p in parts),
             'Unsafe member path')
    fixed = {
        'records': {'data/'+database, 'data/'+database+'.mesh-nodes.sqlite3',
                    'data/mesh-history.sqlite3', 'data/imported-trails.sqlite3',
                    'data/survival-library.sqlite3', 'data/reticulum/reticulum-messages.sqlite3'},
        'vault': {'data/'+database+'.personal-vault/vault.orfv'},
        'coverage': {'data/cellular-reference.sqlite3'},
        'public_mesh': {'data/public-'+s+'.json' for s in ('reticulum','meshtastic','meshcore')},
    }
    for group, names in fixed.items():
        if name in names:
            return group
    if parts[0] == 'library':
        group, nested = 'library', parts[1:]
    elif parts[0] == 'data' and len(parts) >= 3:
        group = {'maps':'maps', 'maps-vector':'maps', 'assets':'maps', 'fcc-coverage':'coverage',
                 'surveillance-recordings':'recordings', 'sdr-captures':'sdr'}.get(parts[1])
        nested = parts[2:]
    else:
        group, nested = None, []
    _require(group is not None and not any(p.startswith('.') for p in nested[:-1])
             and _allowed(group, nested[-1]), 'Member outside supported backup stores')
    return group


def _index(archive):
    infos = archive.infolist()
    _require(2 <= len(infos) <= MAX_ENTRIES+1, 'Invalid archive entry count')
    names = {}
    for info in infos:
        name = info.filename
        mode = stat.S_IFMT(info.external_attr >> 16)
        _require(name == info.orig_filename and name not in names and not info.is_dir()
                 and mode in (0, stat.S_IFREG) and not info.flag_bits & 1
                 and info.compress_type == zipfile.ZIP_STORED and info.compress_size == info.file_size,
                 'Unsupported, duplicate or unsafe ZIP member')
        names[name] = info
    meta = names.pop('manifest.json', None)
    _require(meta is not None and meta.file_size <= MANIFEST_LIMIT, 'Missing or oversized manifest')
    raw = archive.read(meta)
    manifest = json.loads(raw, object_pairs_hook=_unique)
    _require(isinstance(manifest, dict) and manifest.get('format') == 'OpenRF-local-backup-v1'
             and manifest.get('encrypted') is False and manifest.get('stopped_app_required') is True,
             'Unsupported backup format')
    database = manifest.get('database_name')
    selected = manifest.get('selected')
    rows = manifest.get('members')
    _require(isinstance(database, str) and _safe_name(database) and not database.startswith('.')
             and isinstance(selected, list) and bool(selected)
             and all(isinstance(g, str) and g in GROUPS for g in selected)
             and len(set(selected)) == len(selected) and isinstance(rows, list) and len(rows) == len(names),
             'Invalid manifest inventory')
    summaries = {g: {'files':0, 'bytes':0} for g in selected}
    paths, files = {}, set()
    total = 0
    for row in rows:
        _require(isinstance(row, dict) and set(row) == {'group','name','bytes','sha256'}, 'Invalid manifest member')
        name, group, size, digest = (row[k] for k in ('name','group','bytes','sha256'))
        _require(isinstance(name, str) and name in names and name.casefold() not in files
                 and isinstance(group, str) and group in selected and _count(size)
                 and size == names[name].file_size and isinstance(digest, str)
                 and re.fullmatch('[0-9a-f]{64}', digest) is not None, 'Invalid member metadata')
        _require(_member_group(name, database) == group, 'Incorrect member category')
        files.add(name.casefold())
        parts = name.split('/')
        for n in range(1, len(parts)+1):
            prefix = '/'.join(parts[:n])
            _require(paths.setdefault(prefix.casefold(), prefix) == prefix, 'Conflicting member paths')
        summaries[group]['files'] += 1
        summaries[group]['bytes'] += size
        total += size
        _require(total <= MAX_BYTES, 'Backup size limit exceeded')
    for name in files:
        parts = name.split('/')
        _require(not any('/'.join(parts[:n]) in files for n in range(1,len(parts))), 'File/directory collision')
    _require('records' not in selected or 'data/'+database in names, 'Main database missing')
    _require(_count(manifest.get('files')) and manifest['files'] == len(rows)
             and _count(manifest.get('logical_bytes')) and manifest['logical_bytes'] == total
             and manifest.get('categories') == summaries, 'Manifest totals disagree')
    report = {'format':manifest['format'], 'version':manifest.get('version'), 'selected':selected,
              'files':len(rows), 'logical_bytes':total, 'categories':summaries,
              'not_selected':[g for g in GROUPS if g not in selected],
              'missing':manifest.get('missing'), 'excluded':manifest.get('excluded'),
              'omitted_entries':manifest.get('omitted_entries'), 'created_utc':manifest.get('created_utc'),
              'database_name':database, 'library_root_original':manifest.get('library_root'),
              'review_id':hashlib.sha256(raw).hexdigest(), 'authenticated':False}
    return rows, report


def _preflight_zip(stream, size):
    """Bound the central directory before ZipFile allocates its entry table.

    Creation emits a single-disk ZIP with no comment or prepended data. Permit
    standard and ZIP64 end records, including forced ZIP64 local headers.
    """
    _require(size >= 22, 'Truncated backup ZIP')
    stream.seek(size-22)
    sig, disk, start_disk, on_disk, count, length, offset, comment = struct.unpack('<4s4H2LH', stream.read(22))
    _require(sig == b'PK\x05\x06' and disk == start_disk == comment == 0 and on_disk == count,
             'Unsupported ZIP end record')
    end = size-22
    if size >= 98:
        stream.seek(size-42)
        locator = stream.read(20)
        if locator[:4] == b'PK\x06\x07':
            _, zip_disk, record_offset, disks = struct.unpack('<4sLQL', locator)
            _require(zip_disk == 0 and disks == 1 and record_offset == size-98, 'Invalid ZIP64 locator')
            stream.seek(record_offset)
            sig, rec_size, _, _, disk, start_disk, on_disk, count, length, offset = struct.unpack('<4sQ2H2L4Q', stream.read(56))
            _require(sig == b'PK\x06\x06' and rec_size == 44 and disk == start_disk == 0 and on_disk == count,
                     'Invalid ZIP64 end record')
            end = record_offset
    _require(2 <= count <= MAX_ENTRIES+1 and 46*count <= length <= CENTRAL_LIMIT
             and offset+length == end, 'ZIP central directory exceeds limits or is inconsistent')
    stream.seek(0)


@contextmanager
def _archive(path, passphrase=None):
    with _file(Path(path).absolute()) as (stream, info):
        limit = MAX_BYTES + MANIFEST_LIMIT + MAX_ENTRIES*16384
        encrypted = stream.read(len(crypto.MAGIC)) == crypto.MAGIC
        stream.seek(0)
        if encrypted:
            _require(passphrase is not None, 'Encrypted backup requires its passphrase')
            _require(info.st_size <= limit + (limit//crypto.CHUNK+2)*crypto.TAG + crypto.HEADER,
                     'Archive size limit exceeded')
            source = crypto.Reader(stream, info.st_size, passphrase, limit)
            size = source.size
        else:
            _require(passphrase is None and Path(path).suffix != '.orfbackup', 'Expected encrypted backup envelope')
            _require(info.st_size <= limit, 'Archive size limit exceeded')
            source, size = stream, info.st_size
        _preflight_zip(source, size)
        with zipfile.ZipFile(source) as archive:
            yield archive
        _require(_stamp(os.fstat(stream.fileno())) == _stamp(info), 'Backup changed while reading')


def _review(archive):
    rows, report = _index(archive)
    if isinstance(archive.fp, crypto.Reader):
        report['authenticated'] = True
        # Do not let a plaintext copy or separately encrypted archive replace the reviewed envelope.
        report['review_id'] = hashlib.sha256(archive.fp.header + bytes.fromhex(report['review_id'])).hexdigest()
    return rows, report


def _copy(archive, row, output=None):
    digest = hashlib.sha256()
    size = 0
    with archive.open(row['name']) as source:
        while chunk := source.read(CHUNK):
            size += len(chunk)
            _require(size <= row['bytes'], 'Member exceeds declared size')
            digest.update(chunk)
            if output is not None:
                output.write(chunk)
    _require(size == row['bytes'] and digest.hexdigest() == row['sha256'], 'Member checksum mismatch')


def verify(path, *, passphrase=None):
    """Read-only validation; encrypted envelopes also require AEAD authentication."""
    with _archive(path, passphrase) as archive:
        rows, report = _review(archive)
        for row in rows:
            _copy(archive, row)
    return dict(report, verified=True, sqlite_checked=False)


def _sqlite_check(path):
    with path.open('rb') as stream:
        _require(stream.read(16) == b'SQLite format 3\x00', 'Recovered SQLite header invalid')
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1', uri=True)) as conn:
        conn.execute('PRAGMA trusted_schema=OFF')
        conn.execute('PRAGMA query_only=ON')
        _require(conn.execute('PRAGMA quick_check(1)').fetchall() == [('ok',)], 'Recovered SQLite integrity check failed')


def _write_member(root, archive, row, database):
    target = root.joinpath(*row['name'].split('/'))
    parent = root
    for part in row['name'].split('/')[:-1]:
        parent = parent / part
        parent.mkdir(mode=0o700, exist_ok=True)
        _require(parent.is_dir() and not parent.is_symlink() and not parent.stat().st_mode & 0o077,
                 'Recovery directory is not private')
    with os.fdopen(os.open(target, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600), 'wb') as out:
        _require(not os.fstat(out.fileno()).st_mode & 0o077, 'Recovery file is not private')
        _copy(archive, row, out)
        out.flush()
        os.fsync(out.fileno())
    if row['name'] == 'data/'+database or target.suffix.lower() in ('.sqlite3','.mbtiles'):
        _sqlite_check(target)
        return True
    return False


def recover(path, destination, *, confirmation=None, expected_review=None, passphrase=None):
    """Recover all archived members to a fresh, private, isolated directory.

    No existing file is replaced. A completion receipt is written only after
    every member and recovered SQLite file has passed its checks.
    """
    _require(confirmation == CONFIRMATION and isinstance(expected_review, str), 'Explicit reviewed recovery required')
    root = Path(destination).absolute()
    _require(_safe_name(root.name) and '..' not in root.parts, 'Unsafe recovery destination')
    with directory(root.parent) as parent:
        info = os.fstat(parent)
        _require(info.st_uid == os.getuid() and not info.st_mode & 0o077, 'Recovery parent must be an owned private directory (0700)')
        created = False
        try:
            with _archive(path, passphrase) as archive:
                rows, report = _review(archive)
                _require(report['review_id'] == expected_review, 'Backup changed since review')
                free = os.fstatvfs(parent)
                _require(free.f_bavail*free.f_frsize >= report['logical_bytes'] + len(rows)*4096 + 2*1024**2,
                         'Insufficient recovery space')
                os.mkdir(root.name, 0o700, dir_fd=parent)
                created = True
                _require(root.stat().st_mode & 0o077 == 0, 'Recovery destination is not private')
                checked = sum(_write_member(root, archive, row, report['database_name']) for row in rows)
            # fsync each directory before marking completion. A killed process
            # may leave a directory without a receipt; never use such a copy.
            for folder, _, _ in os.walk(root, topdown=False):
                with directory(folder) as fd:
                    os.fsync(fd)
            receipt = dict(report, recovered=True, sqlite_files_checked=checked, output=str(root),
                           warning='Isolated copy only. Review original paths, library identity and excluded stores before any manual migration.')
            with os.fdopen(os.open(root/'.recovery-receipt.tmp', os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600), 'w') as out:
                _require(not os.fstat(out.fileno()).st_mode & 0o077, 'Recovery receipt is not private')
                json.dump(receipt, out, indent=2)
                out.flush()
                os.fsync(out.fileno())
            with directory(root) as fd:
                os.rename('.recovery-receipt.tmp', 'RECOVERY-COMPLETE.json', src_dir_fd=fd, dst_dir_fd=fd)
                os.fsync(fd)
            os.fsync(parent)
            return receipt
        except BaseException:
            if created:
                shutil.rmtree(root.name, dir_fd=parent)
            raise



def check_copy(path, destination, *, passphrase=None):
    """Revalidate a completed isolated copy against its original archive.

    The receipt is not a trust anchor. Every archive and recovered member is
    read again, the exact directory inventory is checked, and SQLite checks
    run without starting services or writing into the copy.
    """
    root = Path(destination).absolute()
    _require('..' not in root.parts and _safe_name(root.name), 'Unsafe recovery destination')
    with directory(root) as root_fd:
        def private(info):
            _require(info.st_uid == os.getuid() and not info.st_mode & 0o077,
                     'Recovery copy must be owner-only')

        root_info = os.fstat(root_fd)
        private(root_info)
        with _archive(path, passphrase) as archive:
            rows, report = _review(archive)
            expected = {row['name']: row for row in rows}
            receipt_name = 'RECOVERY-COMPLETE.json'
            dirs = {prefix for name in expected for prefix in
                    ('/'.join(name.split('/')[:n]) for n in range(1, len(name.split('/'))))}
            files = set(expected) | {receipt_name}
            seen = set()

            def inventory(fd, prefix=''):
                with os.scandir(fd) as scan:
                    for entry in scan:
                        name = prefix + entry.name
                        info = entry.stat(follow_symlinks=False)
                        private(info)
                        _require(info.st_dev == root_info.st_dev, 'Nested mount in recovery copy')
                        if name in dirs and stat.S_ISDIR(info.st_mode):
                            child = os.open(entry.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
                            try:
                                _require(_stamp(os.fstat(child)) == _stamp(info), 'Recovery directory changed')
                                inventory(child, name + '/')
                            finally:
                                os.close(child)
                        else:
                            _require(name in files and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                                     'Unexpected or unsafe file in recovery copy')
                            seen.add(name)
                return seen

            _require(inventory(root_fd) == files, 'Missing recovered file or completion receipt')
            with _file(root/receipt_name) as (stream, info):
                private(info)
                _require(info.st_size <= MANIFEST_LIMIT, 'Oversized recovery receipt')
                receipt_stamp = _stamp(info)
                receipt = json.loads(stream.read(MANIFEST_LIMIT+1), object_pairs_hook=_unique)
                _require(isinstance(receipt, dict) and receipt.get('recovered') is True
                         and all(receipt.get(key) == value for key, value in report.items()),
                         'Recovery receipt does not match original archive')
            checked = 0
            stamps = {root/receipt_name: receipt_stamp}
            groups = {g: {'files_checked': 0, 'sqlite_checked': 0} for g in report['selected']}
            for row in rows:
                _copy(archive, row)
                target = root.joinpath(*row['name'].split('/'))
                digest = hashlib.sha256()
                with _file(target) as (stream, info):
                    private(info)
                    _require(info.st_size == row['bytes'], 'Recovered member size mismatch')
                    size = 0
                    while chunk := stream.read(CHUNK):
                        size += len(chunk)
                        _require(size <= row['bytes'], 'Recovered member grew while checking')
                        digest.update(chunk)
                    _require(size == row['bytes'] and digest.hexdigest() == row['sha256'], 'Recovered member checksum mismatch')
                    _require(_stamp(os.fstat(stream.fileno())) == _stamp(info), 'Recovered member changed while checking')
                    stamps[target] = _stamp(info)
                group = groups[row['group']]
                group['files_checked'] += 1
                if row['name'] == 'data/'+report['database_name'] or target.suffix.lower() in ('.sqlite3', '.mbtiles'):
                    _no_sidecars(target)
                    _sqlite_check(target)
                    checked += 1
                    group['sqlite_checked'] += 1
            _require(receipt.get('sqlite_files_checked') == checked, 'Recovery receipt SQLite count mismatch')
            for target, stamp in stamps.items():
                with _file(target) as (_, info):
                    _require(_stamp(info) == stamp, 'Recovered member changed while checking')
            seen.clear()
            _require(inventory(root_fd) == files, 'Recovery inventory changed while checking')
    return dict(report, copy_verified=True, sqlite_files_checked=checked, groups_checked=groups,
                output=str(root), live_restore_performed=False,
                warning='Verified isolated copy only. External references and excluded stores still require review; do not start services from this copy.')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backup', type=Path, required=True)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument('--destination', type=Path, help='New isolated recovery folder under an owned private parent; omit for read-only verification')
    actions.add_argument('--check-copy', type=Path, help='Read-only recheck of an existing completed isolated copy against the original archive')
    args = parser.parse_args(argv)
    try:
        with _file(args.backup.absolute()) as (stream, _):
            encrypted = stream.read(len(crypto.MAGIC)) == crypto.MAGIC
        passphrase = crypto.prompt('Backup passphrase: ') if encrypted else None
        if args.check_copy:
            print(json.dumps(check_copy(args.backup, args.check_copy, passphrase=passphrase), indent=2))
            return 0
        report = verify(args.backup, passphrase=passphrase)
        print(json.dumps(report, indent=2))
        if args.destination:
            print('Recovery writes plaintext files. Use trusted encrypted storage and a new private folder. Never use a live data directory.')
            if not report['authenticated']:
                print('WARNING: Unencrypted, unauthenticated backup.')
            print('Destination:', args.destination.absolute())
            confirmation = input(f'Type {CONFIRMATION} to continue: ')
            print(json.dumps(recover(args.backup, args.destination, confirmation=confirmation,
                                     expected_review=report['review_id'], passphrase=passphrase), indent=2))
    except (ValueError, OSError, sqlite3.Error, zipfile.BadZipFile, RuntimeError, EOFError, struct.error) as exc:
        parser.exit(1, f'Verification/recovery not completed: {exc}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
