#!/usr/bin/env python3
"""Sign, verify or stage an OpenRF release using an independently trusted Ed25519 key.

Run only from a trusted installed checkout, never from an unverified ZIP.
No network, extraction, execution or installation of candidate software.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile
import warnings
from zipfile import BadZipFile, ZipFile

from build_release_zip import verify as check_bundle, unique_object
from sync_release_version import canonical, ROOT

FORMAT = 'openrf-software-release-v1'
DOMAIN = b'OpenRF software release v1\x00'
MAX_ARCHIVE = 1024**3
MAX_UNPACKED = 2 * 1024**3
MAX_ENTRIES = 100_000
MAX_METADATA = 8192
HEX = re.compile(r'[0-9a-f]{64}\Z')
VERSION = re.compile(r'(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}\Z')


def version_tuple(value):
    if not isinstance(value, str) or not VERSION.fullmatch(value):
        raise ValueError('Invalid canonical release version')
    return tuple(map(int, value.split('.')))


def crypto():
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
        from cryptography.exceptions import InvalidSignature
    except ImportError as exc:
        raise ValueError('Optional offline-update cryptography dependency is unavailable') from exc
    return serialization, Ed25519PrivateKey, Ed25519PublicKey, InvalidSignature


@contextmanager
def regular_input(path):
    # Linux/WSL only. O_NONBLOCK also avoids hanging on a substituted FIFO.
    if not hasattr(os, 'O_NOFOLLOW'):
        raise ValueError('Use a Linux/WSL filesystem with no-follow support')
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError('Input must be a regular file')
        yield stream


def read_small(path, *, private=False):
    with regular_input(path) as stream:
        info = os.fstat(stream.fileno())
        if private and (info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1):
            raise ValueError('Signing key must be owner-only, single-link private storage')
        raw = stream.read(MAX_METADATA + 1)
        if len(raw) > MAX_METADATA:
            raise ValueError('Key or signature metadata exceeds limit')
        return raw


def fingerprint(key):
    serialization, _, public_type, _ = crypto()
    if not isinstance(key, public_type):
        raise ValueError('Only Ed25519 release keys are supported')
    raw = key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return hashlib.sha256(raw).hexdigest()


def load_public(path):
    serialization, _, _, _ = crypto()
    key = serialization.load_pem_public_key(read_small(path))
    fingerprint(key)
    return key


def payload_bytes(payload):
    return DOMAIN + json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')


def parse_sidecar(raw):
    data = json.loads(raw, object_pairs_hook=unique_object)
    if not isinstance(data, dict) or set(data) != {'payload', 'signature'}:
        raise ValueError('Invalid release signature envelope')
    p, sig = data['payload'], data['signature']
    if not isinstance(p, dict) or set(p) != {'format', 'project', 'version', 'filename', 'bytes', 'sha256', 'key_fingerprint'}:
        raise ValueError('Invalid release signature payload')
    version_tuple(p['version'])
    if (p['format'] != FORMAT or p['project'] != 'OpenRF' or p['filename'] != f"OpenRF-v{p['version']}.zip"
            or type(p['bytes']) is not int or not 0 < p['bytes'] <= MAX_ARCHIVE
            or any(not isinstance(p[k], str) or not HEX.fullmatch(p[k]) for k in ('sha256', 'key_fingerprint'))
            or not isinstance(sig, str) or not re.fullmatch(r'[0-9a-f]{128}', sig)):
        raise ValueError('Invalid release signature fields')
    return p, bytes.fromhex(sig)


def authenticate(raw, public_key, pin, installed, floor=None):
    p, signature = parse_sidecar(raw)
    if not isinstance(pin, str) or not HEX.fullmatch(pin) or fingerprint(public_key) != pin or p['key_fingerprint'] != pin:
        raise ValueError('Release key does not match independently trusted fingerprint')
    _, _, _, invalid_signature = crypto()
    try:
        public_key.verify(signature, payload_bytes(p))
    except invalid_signature as exc:
        raise ValueError('Release signature verification failed') from exc
    minimum = version_tuple(installed)
    if floor is not None:
        minimum = max(minimum, version_tuple(floor))
    if version_tuple(p['version']) <= minimum:
        raise ValueError('Release is not newer than the installed/trusted version floor')
    return p


def copy_candidate(source, target, *, expected=None):
    digest = hashlib.sha256()
    size = 0
    if expected is not None and source.name != expected['filename']:
        raise ValueError('Candidate filename does not match signed release')
    with regular_input(source) as stream:
        if os.fstat(stream.fileno()).st_size > MAX_ARCHIVE:
            raise ValueError('Release archive exceeds size limit')
        with target.open('xb') as output:
            os.fchmod(output.fileno(), 0o600)
            while chunk := stream.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_ARCHIVE or (expected is not None and size > expected['bytes']):
                    raise ValueError('Candidate size exceeds declared limit')
                digest.update(chunk)
                output.write(chunk)
            output.flush()
            os.fsync(output.fileno())
    if expected is not None and (size != expected['bytes'] or digest.hexdigest() != expected['sha256']):
        raise ValueError('Candidate bytes do not match signed release')
    return size, digest.hexdigest()


def structural_check(path):
    # Only inspect the ZIP after signature and digest verification on the consumer side.
    with ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) > MAX_ENTRIES or sum(i.file_size for i in entries) > MAX_UNPACKED:
            raise ValueError('Release archive exceeds extraction inventory limits')
    return check_bundle(path)


def write_new(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def sign_release(source, private_key, output):
    serialization, private_type, _, _ = crypto()
    if output.name != source.name + '.sig.json':
        raise ValueError('Signature filename must be ZIP filename plus .sig.json')
    raw = read_small(private_key, private=True)
    try:
        key = serialization.load_pem_private_key(raw, password=None)
    except TypeError:
        if not sys.stdin.isatty():
            raise ValueError('Encrypted signing key requires an interactive terminal') from None
        # Never accept getpass's fallback to echoed terminal input.
        with warnings.catch_warnings():
            warnings.simplefilter('error', getpass.GetPassWarning)
            try:
                password = getpass.getpass('Signing key passphrase: ').encode()
            except getpass.GetPassWarning as exc:
                raise ValueError('Secure signing-key prompt unavailable') from exc
        key = serialization.load_pem_private_key(raw, password=password)
    if not isinstance(key, private_type):
        raise ValueError('Only Ed25519 release keys are supported')
    with tempfile.TemporaryDirectory(prefix='openrf-sign-') as tmp:
        candidate = Path(tmp) / source.name
        size, digest = copy_candidate(source, candidate)
        result = structural_check(candidate)
        version_tuple(result['version'])
        payload = dict(format=FORMAT, project='OpenRF', version=result['version'], filename=source.name,
                       bytes=size, sha256=digest, key_fingerprint=fingerprint(key.public_key()))
        signature = key.sign(payload_bytes(payload)).hex()
        write_new(output, (json.dumps(dict(payload=payload, signature=signature), sort_keys=True, indent=2)+'\n').encode())
    return payload


def verify_release(source, sidecar, public_key, pin, *, installed, floor=None, destination=None):
    raw = read_small(sidecar)
    p = authenticate(raw, load_public(public_key), pin, installed, floor)
    return verify_authenticated(source, raw, p, destination=destination)


def verify_authenticated(source, raw, p, *, destination=None):
    """Internal helper: callers must authenticate the exact raw envelope first."""
    if destination is None:
        with tempfile.TemporaryDirectory(prefix='openrf-verify-') as tmp:
            return checked_copy(source, Path(tmp), p)
    # Caller must choose a private, trusted Linux directory; refuse existing destinations.
    parent = destination.parent
    info = parent.stat()
    if parent.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o077 or not stat.S_ISDIR(info.st_mode):
        raise ValueError('Staging parent must be an owner-only Linux directory')
    if destination.name in ('', '.', '..'):
        raise ValueError('Choose a new staging directory')
    destination.mkdir(mode=0o700)
    try:
        result = checked_copy(source, destination, p)
        write_new(destination / (p['filename'] + '.sig.json'), raw)
    except BaseException:
        shutil.rmtree(destination)
        raise
    return dict(result, staged_zip=str(destination / p['filename']), installed=False)


def checked_copy(source, folder, payload):
    target = folder / payload['filename']
    copy_candidate(source, target, expected=payload)
    result = structural_check(target)
    if (result['version'] != payload['version'] or result['sha256'] != payload['sha256']
            or result['bytes'] != payload['bytes']):
        raise ValueError('Verified ZIP metadata does not match signed release')
    return dict(version=result['version'], sha256=result['sha256'], bytes=result['bytes'], entries=result['entries'],
                key_fingerprint=payload['key_fingerprint'], signature_verified=True, installed=False)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest='command', required=True)
    fp = sub.add_parser('fingerprint'); fp.add_argument('--public-key', type=Path, required=True)
    sign = sub.add_parser('sign'); sign.add_argument('zip', type=Path); sign.add_argument('--private-key', type=Path, required=True); sign.add_argument('--output', type=Path, required=True)
    for command in ('verify', 'stage'):
        parser = sub.add_parser(command)
        parser.add_argument('zip', type=Path)
        parser.add_argument('--signature', type=Path, required=True)
        parser.add_argument('--public-key', type=Path, required=True)
        parser.add_argument('--fingerprint', required=True, help='Independently obtained SHA-256 fingerprint')
        parser.add_argument('--minimum-version', help='Optional higher trusted version floor (exclusive)')
        if command == 'stage':
            parser.add_argument('--destination', type=Path, required=True)
    args = cli.parse_args()
    try:
        if args.command == 'fingerprint':
            result = dict(key_fingerprint=fingerprint(load_public(args.public_key)))
        elif args.command == 'sign':
            result = sign_release(args.zip, args.private_key, args.output)
        else:
            result = verify_release(args.zip, args.signature, args.public_key, args.fingerprint,
                                    installed=canonical(ROOT), floor=args.minimum_version,
                                    destination=getattr(args, 'destination', None))
    except (OSError, ValueError, TypeError, KeyError, BadZipFile, RuntimeError) as exc:
        cli.exit(1, f'Offline release refused: {exc}\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
