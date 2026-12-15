#!/usr/bin/env python3
"""Persistent operator-pinned release trust and monotonic, verified offline staging.
Run from a trusted installed checkout, on a private Linux filesystem. Never
executes or installs a candidate. Legacy/manual installers do not enforce this.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import stat
import tempfile
from zipfile import BadZipFile

import offline_release as release

FORMAT = 'openrf-release-trust-v1'


def private(info, *, directory=False):
    if (info.st_uid != os.getuid() or info.st_mode & 0o077 or
            not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)) or
            (not directory and info.st_nlink != 1)):
        raise ValueError('Trust storage must be owner-only, regular and single-link (files)')


def outside_checkout(path):
    if path.resolve().is_relative_to(release.ROOT.resolve()):
        raise ValueError('Trust storage must be outside the managed source checkout')


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def serialize(state):
    return (json.dumps(state, sort_keys=True, indent=2) + '\n').encode('ascii')


def initialize(root, public_key, pin, *, installed, minimum=None):
    outside_checkout(root)
    key = release.load_public(public_key)
    if not isinstance(pin, str) or not release.HEX.fullmatch(pin) or release.fingerprint(key) != pin:
        raise ValueError('Key does not match independently trusted fingerprint')
    floor = max((installed, minimum or installed), key=release.version_tuple)
    serialization, _, _, _ = release.crypto()
    raw = key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    state = dict(format=FORMAT, key=raw.hex(), fingerprint=pin, floor=floor, accepted=None)
    # Require a trusted owner-controlled parent; the root itself is always new.
    parent = root.parent
    info = parent.stat()
    if parent.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o022 or not stat.S_ISDIR(info.st_mode):
        raise ValueError('Trust parent must be owner-controlled and not group/world writable')
    root.mkdir(mode=0o700)
    # If interrupted, leave incomplete storage for explicit operator inspection.
    release.write_new(root / 'lock', b'')
    release.write_new(root / 'state.json', serialize(state))
    sync_dir(root)
    sync_dir(parent)
    return summary(state, installed)


@contextmanager
def locked(root):
    outside_checkout(root)
    private(root.lstat(), directory=True)
    fd = os.open(root / 'lock', os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        private(os.fstat(fd))
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def read_state(root):
    state = json.loads(release.read_small(root / 'state.json', private=True), object_pairs_hook=release.unique_object)
    if not isinstance(state, dict) or set(state) != {'format', 'key', 'fingerprint', 'floor', 'accepted'} or state['format'] != FORMAT:
        raise ValueError('Invalid trust state')
    if not isinstance(state['key'], str) or not release.HEX.fullmatch(state['key']):
        raise ValueError('Invalid stored key')
    _, _, public_type, _ = release.crypto()
    key = public_type.from_public_bytes(bytes.fromhex(state['key']))
    if release.fingerprint(key) != state['fingerprint']:
        raise ValueError('Stored trust fingerprint mismatch')
    release.version_tuple(state['floor'])
    accepted = state['accepted']
    if accepted is not None:
        if (not isinstance(accepted, dict) or set(accepted) != {'version', 'sha256', 'bytes'} or
                accepted['version'] != state['floor'] or not isinstance(accepted['sha256'], str) or
                not release.HEX.fullmatch(accepted['sha256']) or type(accepted['bytes']) is not int or
                not 0 < accepted['bytes'] <= release.MAX_ARCHIVE):
            raise ValueError('Invalid accepted release record')
    return state, key


def summary(state, installed):
    floor = max((installed, state['floor']), key=release.version_tuple)
    return dict(key_fingerprint=state['fingerprint'], installed_version=installed,
                recorded_floor=state['floor'], effective_floor=floor,
                accepted_release=state['accepted'], installer_enforced=False)


def status(root, *, installed):
    with locked(root):
        state, _ = read_state(root)
        return summary(state, installed)


def persist(root, state):
    fd, name = tempfile.mkstemp(prefix='.trust-', dir=root)
    path = Path(name)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(serialize(state))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(path, root / 'state.json')
        sync_dir(root)
    finally:
        path.unlink(missing_ok=True)


def check(root, source, sidecar, *, installed, destination=None):
    """Verify using the pin; successful staging records the exact accepted release.

    An identical already-accepted future release may be staged again. A lower
    version or different bytes for the same accepted version are rejected.
    """
    with locked(root):
        state, key = read_state(root)
        raw = release.read_small(sidecar)
        payload = release.authenticate(raw, key, state['fingerprint'], installed)
        version = release.version_tuple(payload['version'])
        floor = release.version_tuple(state['floor'])
        record = {k: payload[k] for k in ('version', 'sha256', 'bytes')}
        if version < floor or (version == floor and record != state['accepted']):
            raise ValueError('Release rejected by persistent version floor or same-version digest')
        if destination is not None:
            outside_checkout(destination)
            if destination.resolve().is_relative_to(root.resolve()):
                raise ValueError('Stage outside trust storage')
        result = release.verify_authenticated(source, raw, payload, destination=destination)
        if destination is not None:
            sync_dir(destination)
            sync_dir(destination.parent)
        if destination is not None and version > floor:
            state.update(floor=payload['version'], accepted=record)
            # The staged bytes are already authenticated. If recording fails, do
            # not return a successful handoff; retain stage for manual inspection.
            persist(root, state)
        return dict(result, **summary(state, installed), trust_recorded=destination is not None)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--trust-dir', required=True, type=Path)
    sub = cli.add_subparsers(dest='command', required=True)
    init = sub.add_parser('init')
    init.add_argument('--public-key', type=Path, required=True)
    init.add_argument('--fingerprint', required=True)
    init.add_argument('--minimum-version')
    sub.add_parser('status')
    for command in ('verify', 'stage'):
        parser = sub.add_parser(command)
        parser.add_argument('zip', type=Path)
        parser.add_argument('--signature', type=Path, required=True)
        if command == 'stage':
            parser.add_argument('--destination', type=Path, required=True)
    args = cli.parse_args()
    try:
        installed = release.canonical(release.ROOT)
        if args.command == 'init':
            result = initialize(args.trust_dir, args.public_key, args.fingerprint, installed=installed, minimum=args.minimum_version)
        elif args.command == 'status':
            result = status(args.trust_dir, installed=installed)
        else:
            result = check(args.trust_dir, args.zip, args.signature, installed=installed, destination=getattr(args, 'destination', None))
    except (OSError, ValueError, TypeError, KeyError, BadZipFile, RuntimeError) as exc:
        cli.exit(1, f'Trusted release refused: {exc}\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
