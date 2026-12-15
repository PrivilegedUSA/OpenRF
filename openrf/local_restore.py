"""Stopped-app, reviewed main-database replacement and retained rollback copies.

Only the main SQLite file is replaced. This is not a whole-device restore.
"""
from __future__ import annotations

import argparse
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import stat
import sys
import zipfile

from . import local_backup_crypto as crypto
from .local_backup import CHUNK, MAX_BYTES, _file, _no_sidecars, _safe_name, _stamp
from .local_recovery import _archive, _review, _copy, _require, _sqlite_check, check_copy
from .restore import exclusive_lock
from .storage_inventory import directory

RESTORE = 'RESTORE MAIN DATABASE'
ROLLBACK = 'ROLL BACK MAIN DATABASE'
FORMAT = 'OpenRF-main-rollback-v1'
PREFIX = '.openrf-main-restore-'
RECEIPT = 'ROLLBACK.json'


def _private(info):
    _require(info.st_uid == os.getuid() and not info.st_mode & 0o077, 'Owner-only file required')


def _schema(path):
    _no_sidecars(path)
    _sqlite_check(path)
    with closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        rows = db.execute('SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name').fetchall()
        tables = {row[1] for row in rows if row[0] == 'table'}
        _require({'sessions', 'observations', 'survey_captures', 'survey_waypoints', 'navigation_destinations'} <= tables,
                 'Not a supported OpenRF main database')
        return hashlib.sha256(json.dumps([rows, db.execute('PRAGMA user_version').fetchone(),
                                         db.execute('PRAGMA application_id').fetchone()]).encode()).hexdigest()


def _inspect(path):
    _no_sidecars(path)
    with _file(path) as (stream, info):
        _private(info)
        _require(0 < info.st_size <= MAX_BYTES, 'Database size outside supported bounds')
        digest = hashlib.sha256()
        while chunk := stream.read(CHUNK):
            digest.update(chunk)
        schema = _schema(path)
        _require(_stamp(os.fstat(stream.fileno())) == _stamp(info) == _stamp(path.lstat()), 'Database changed during review')
        return {'sha256': digest.hexdigest(), 'bytes': info.st_size, 'schema': schema, 'stamp': list(_stamp(info))}


@contextmanager
def _locked(database):
    db = Path(database).expanduser().absolute()
    _require(_safe_name(db.name) and not db.name.startswith('.') and '..' not in db.parts, 'Unsafe database path')
    with directory(db.parent) as fd:
        info = os.fstat(fd)
        _require(info.st_uid == os.getuid() and not info.st_mode & 0o022, 'Data directory must be owned and not group/other writable')
        with exclusive_lock(db):
            yield db, fd


def _outside(path, db):
    path = Path(path).expanduser().absolute()
    _require('..' not in path.parts and not path.is_relative_to(db.parent), 'Use a recovery source outside the live data directory')
    return path


def _restore_plan(db, archive, recovered, passphrase):
    archive, recovered = _outside(archive, db), _outside(recovered, db)
    report = check_copy(archive, recovered, passphrase=passphrase)
    _require(report['database_name'] == db.name and 'records' in report['selected'], 'Archive main database name does not match target')
    source = recovered / 'data' / db.name
    replacement = _inspect(source)
    live = _inspect(db)
    _require(live['schema'] == replacement['schema'], 'Database schemas differ; use matching application versions and isolated migration first')
    return dict(action='restore', database=str(db), archive=str(archive), recovered=str(recovered),
                archive_review=report['review_id'], authenticated=report['authenticated'],
                live=live, replacement=replacement, other_stores_restored=False)


def _rollback_plan(db, transaction):
    tx = Path(transaction).expanduser().absolute()
    _require(tx.parent == db.parent and tx.name.startswith(PREFIX) and _safe_name(tx.name), 'Use a rollback directory beside this database')
    with directory(tx) as fd:
        _private(os.fstat(fd))
        with _file(tx / RECEIPT) as (stream, info):
            _private(info)
            _require(info.st_size <= 65536, 'Oversized rollback receipt')
            receipt = json.load(stream)
        _require(isinstance(receipt, dict) and receipt.get('format') == FORMAT and receipt.get('database') == str(db), 'Rollback receipt does not match target')
        source = tx / 'before.sqlite3'
        replacement = _inspect(source)
        _require(replacement['sha256'] == receipt.get('before_sha256') and replacement['schema'] == receipt.get('schema'), 'Rollback copy does not match receipt')
        live = _inspect(db)
        _require(live['schema'] == replacement['schema'], 'Database schemas differ; rollback refused')
        return dict(action='rollback', database=str(db), transaction=str(tx), live=live, replacement=replacement,
                    matches_original_replacement=live['sha256'] == receipt.get('after_sha256'), other_stores_restored=False)


def _plan_id(plan):
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()


def _write_copy(source, destination, expected):
    with _file(source) as (stream, info):
        _private(info)
        _require(list(_stamp(info)) == expected['stamp'], 'Source changed after review')
        digest = hashlib.sha256()
        size = 0
        with os.fdopen(os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'wb') as out:
            while chunk := stream.read(CHUNK):
                size += len(chunk)
                _require(size <= expected['bytes'], 'Source grew after review')
                digest.update(chunk)
                out.write(chunk)
            _require(size == expected['bytes'] and digest.hexdigest() == expected['sha256'] and
                     list(_stamp(os.fstat(stream.fileno()))) == expected['stamp'], 'Source changed after review')
            out.flush()
            os.fsync(out.fileno())
    actual = _inspect(destination)
    _require(actual['sha256'] == expected['sha256'] and actual['schema'] == expected['schema'], 'Staged database failed verification')


def _publish(db, parent_fd, plan, source, passphrase):
    space = os.fstatvfs(parent_fd)
    _require(space.f_bavail * space.f_frsize >= plan['live']['bytes'] + plan['replacement']['bytes'] + 2*1024**2,
             'Insufficient free space for both safety and replacement copies')
    tx = db.parent / (PREFIX + secrets.token_hex(16))
    os.mkdir(tx.name, 0o700, dir_fd=parent_fd)
    # Keep the transaction directory on any error. A receipt is durable before
    # publication, so a killed process never loses the pre-replacement copy.
    with directory(tx) as tx_fd:
        _private(os.fstat(tx_fd))
        original, staged = tx / 'before.sqlite3', tx / 'replacement.sqlite3'
        _write_copy(db, original, plan['live'])
        _write_copy(source, staged, plan['replacement'])
        if plan['action'] == 'restore':
            # Bind the staged bytes to the original archive, not just the local copy.
            with _archive(plan['archive'], passphrase) as archive:
                rows, report = _review(archive)
                row = next(r for r in rows if r['name'] == 'data/' + db.name)
                _require(report['review_id'] == plan['archive_review'] and row['sha256'] == plan['replacement']['sha256'], 'Archive changed after review')
                _copy(archive, row)
        receipt = dict(format=FORMAT, database=str(db), action=plan['action'],
                       before_sha256=plan['live']['sha256'], after_sha256=plan['replacement']['sha256'],
                       schema=plan['live']['schema'], plan_id=_plan_id(plan))
        with os.fdopen(os.open(tx / RECEIPT, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'w') as out:
            json.dump(receipt, out, indent=2)
            out.flush()
            os.fsync(out.fileno())
        os.fsync(tx_fd)
        os.fsync(parent_fd)
        _require(_inspect(db) == plan['live'], 'Live database changed after review')
        _no_sidecars(db)
        os.replace(staged.name, db.name, src_dir_fd=tx_fd, dst_dir_fd=parent_fd)
        os.fsync(parent_fd)
        os.fsync(tx_fd)
        _require(_inspect(db)['sha256'] == receipt['after_sha256'], 'Published database differs; keep stopped and inspect rollback copy')
    return dict(completed=True, action=plan['action'], database=str(db), rollback_directory=str(tx),
                other_stores_restored=False, warning='Review linked records before restarting. Keep the private safety copy.')


def operate(database, *, archive=None, recovered=None, transaction=None, passphrase=None,
            confirmation=None, expected_plan=None, preview=True):
    """Preview or execute under the same cooperative lock; execution repeats review."""
    _require((transaction is not None and archive is None and recovered is None and passphrase is None) or
             (transaction is None and archive is not None and recovered is not None), 'Choose one restore or rollback source')
    if not preview:
        _require(confirmation == (ROLLBACK if transaction is not None else RESTORE) and isinstance(expected_plan, str), 'Explicit reviewed replacement required')
    with _locked(database) as (db, fd):
        plan = _rollback_plan(db, transaction) if transaction is not None else _restore_plan(db, archive, recovered, passphrase)
        if preview:
            return dict(plan, plan_id=_plan_id(plan), live_restore_performed=False)
        _require(_plan_id(plan) == expected_plan, 'Plan changed since preview; review again')
        source = Path(plan['transaction']) / 'before.sqlite3' if transaction is not None else Path(plan['recovered']) / 'data' / db.name
        return _publish(db, fd, plan, source, passphrase)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path.home()/'.local/share/openrf/openrf.sqlite3')
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument('--backup', type=Path)
    actions.add_argument('--rollback', type=Path)
    parser.add_argument('--recovered', type=Path, help='D1 completed isolated recovery directory')
    parser.add_argument('--apply', action='store_true', help='Explicitly request replacement after preview and typed confirmation')
    args = parser.parse_args(argv)
    try:
        secret = None
        if args.backup:
            with _file(args.backup.absolute()) as (stream, _):
                encrypted = stream.read(len(crypto.MAGIC)) == crypto.MAGIC
            secret = crypto.prompt('Backup passphrase: ') if encrypted else None
        kwargs = dict(archive=args.backup, recovered=args.recovered, transaction=args.rollback, passphrase=secret)
        plan = operate(args.db, **kwargs)
        print(json.dumps(plan, indent=2))
        if args.apply:
            _require(sys.stdin.isatty(), 'Replacement requires an interactive terminal')
            print('Stop every writer. Main database ONLY; linked stores are not rolled back. Safety copy is plaintext. Use trusted storage.')
            if args.backup and not plan['authenticated']:
                print('WARNING: Plaintext archive is not authenticated. Only use your own trusted archive.')
            if args.rollback and not plan['matches_original_replacement']:
                print('WARNING: Current database differs from the original replacement. Newer records will be displaced and saved in a new safety copy.')
            phrase = ROLLBACK if args.rollback else RESTORE
            confirmation = input(f'Type {phrase} to continue: ')
            print(json.dumps(operate(args.db, **kwargs, confirmation=confirmation, expected_plan=plan['plan_id'], preview=False), indent=2))
    except (ValueError, OSError, sqlite3.Error, zipfile.BadZipFile, RuntimeError, EOFError, TypeError, KeyError) as exc:
        parser.exit(1, f'Replacement not confirmed complete: {exc}. Keep OpenRF stopped; inspect retained transaction directories before retrying.\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
