"""Offline read-only authentication and record comparison for exported vault copies.

No server, live vault lookup, writes, plaintext output or new encryption format.
Run on stable disposable backup copies, not a vault being modified by the app.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
from pathlib import Path
import stat
import warnings

from . import vault_crypto as crypto, vault_records as records
from .personal_vault import MARKER, MAX_SIZE, PersonalVault
from .request_errors import RequestValidationError


def read_copy(path):
    """Bounded regular-file read; anchor paths and reject links and changing files."""
    path = Path(os.path.abspath(path))
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    parent = os.open('/', flags)
    try:
        for part in path.parts[1:-1]:
            child = os.open(part, flags, dir_fd=parent)
            os.close(parent)
            parent = child
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        with os.fdopen(fd, 'rb') as stream:
            before = os.fstat(stream.fileno())
            if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                    or not crypto.HEADER_BYTES + crypto.TAG_BYTES <= before.st_size <= MAX_SIZE):
                raise RequestValidationError('Expected a bounded regular vault copy without links')
            raw = stream.read(MAX_SIZE + 1)
            signature = PersonalVault.signature(before)
            if (len(raw) != before.st_size
                    or signature != PersonalVault.signature(os.fstat(stream.fileno()))
                    or signature != PersonalVault.signature(os.stat(path.name, dir_fd=parent, follow_symlinks=False))):
                raise RequestValidationError('Vault copy changed during read')
            return raw
    finally:
        os.close(parent)


def verify_copy(path, passphrase, *, compare=None, compare_passphrase=None):
    """Authenticate a backup and optionally another independently encrypted copy.

    A match includes every record ID, type, title, content and ordering. The
    report contains no decrypted records, passwords, paths, counts or hashes.
    A successful check says nothing about freshness or actual storage durability.
    """
    if (compare is None) != (compare_passphrase is None):
        raise RequestValidationError('Comparison requires a second copy and passphrase')
    first = records.decode(crypto.unseal(read_copy(path), passphrase), MARKER)
    matched = None
    if compare is not None:
        second = records.decode(crypto.unseal(read_copy(compare), compare_passphrase), MARKER)
        matched = first == second
    return {'backup_authenticated': True, 'record_schema_valid': True,
            'comparison_performed': compare is not None, 'records_match': matched,
            'live_restore_performed': False, 'freshness_verified': False}


def prompt(label):
    # getpass normally falls back to visible input without a terminal. Refuse
    # that fallback before reading anything; no secrets in args or environment.
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        return getpass.getpass(label)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backup', required=True, type=Path, help='Exported or isolated recovered .orfv file')
    parser.add_argument('--compare', type=Path, help='Optional second isolated .orfv copy')
    args = parser.parse_args(argv)
    try:
        if not crypto.available():
            raise RequestValidationError('Optional vault encryption backend unavailable')
        password = prompt('Backup vault passphrase: ')
        other = prompt('Comparison vault passphrase: ') if args.compare is not None else None
        result = verify_copy(args.backup, password, compare=args.compare, compare_passphrase=other)
    except (OSError, ValueError, EOFError, KeyboardInterrupt, getpass.GetPassWarning):
        parser.exit(1, 'Vault verification unsuccessful: check copy, passphrase, private storage, terminal and crypto backend. No data replaced.\n')
    print(json.dumps(result, indent=2))
    return 2 if result['records_match'] is False else 0


if __name__ == '__main__':
    raise SystemExit(main())
