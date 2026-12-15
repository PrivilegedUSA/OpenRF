"""Transitional, OS-owner-provisioned browser password; not a user/session system."""
from __future__ import annotations

import base64
import getpass
import hashlib
import hmac
import json
import os
import secrets
import stat
import threading
import time
import warnings
from pathlib import Path

from .local_auth import USERNAME, _runtime_fd, publish_token

ITERATIONS = 600_000


def password_path(token_path: Path) -> Path:
    return token_path.with_name(token_path.stem + '.browser.json')


def derive(password: bytes, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac('sha256', password, salt, ITERATIONS)


class BrowserPassword:
    def __init__(self, salt: bytes, digest: bytes):
        self.salt, self.digest = salt, digest
        self._lock = threading.Lock()
        self._cache_key = secrets.token_bytes(32)
        self._accepted: bytes | None = None
        self._failures = 0
        self._blocked_until = 0.0
        self.cooldown = 30

    def authorized(self, headers) -> bool:
        values = headers.get_all('Authorization', [])
        if len(values) != 1 or len(values[0]) > 512:
            return False
        scheme, sep, value = values[0].partition(' ')
        if not sep or scheme.lower() != 'basic':
            return False
        try:
            user, separator, password = base64.b64decode(value, validate=True).partition(b':')
            if not separator or user != USERNAME.encode('ascii') or not 1 <= len(password) <= 128:
                return False
        except ValueError:
            return False
        return self._verify_bytes(password)

    def verify_password(self, password: str) -> bool:
        try:
            raw = password.encode('utf-8')
        except UnicodeError:
            return False
        if not 1 <= len(raw) <= 128:
            return False
        return self._verify_bytes(raw)

    def _verify_bytes(self, password: bytes) -> bool:
        fingerprint = hmac.digest(self._cache_key, password, 'sha256')
        with self._lock:
            now = time.monotonic()
            if self.cooldown > 30 and now < self._blocked_until:
                return False
            if self._accepted is not None and hmac.compare_digest(fingerprint, self._accepted):
                return True
            if now < self._blocked_until:
                return False
            if hmac.compare_digest(derive(password, self.salt), self.digest):
                self._accepted = fingerprint
                self._failures = 0
                return True
            self._failures += 1
            if self._failures >= 5:
                self._blocked_until = time.monotonic() + self.cooldown
                self._failures = 0
            return False


def load(path: Path) -> BrowserPassword | None:
    try:
        directory = _runtime_fd(path.parent)
    except FileNotFoundError:
        return None
    try:
        try:
            fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        except FileNotFoundError:
            return None
        with os.fdopen(fd, 'rb') as f:
            info = os.fstat(f.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_size > 512:
                raise PermissionError('Browser password file must be private and regular')
            raw = f.read(513)
        try:
            record = json.loads(raw)
            if not isinstance(record, dict) or set(record) != {'version', 'salt', 'digest'} or type(record['version']) is not int or record['version'] != 1:
                raise ValueError
            salt, digest = bytes.fromhex(record['salt']), bytes.fromhex(record['digest'])
            if len(salt) != 16 or len(digest) != 32:
                raise ValueError
        except (ValueError, TypeError, KeyError) as exc:
            raise ValueError('Invalid browser password record; refusing fallback') from exc
        return BrowserPassword(salt, digest)
    finally:
        os.close(directory)


def validate_password(password: str) -> bytes:
    raw = password.encode('utf-8')
    if not 12 <= len(password) or len(raw) > 128 or not password.strip() or any(ord(c) < 32 or ord(c) == 127 for c in password):
        raise ValueError('Choose at least 12 characters, at most 128 UTF-8 bytes, without control characters')
    return raw


def provision(path: Path, password: str) -> BrowserPassword:
    return _provision_bytes(path, validate_password(password))


def _provision_bytes(path: Path, raw: bytes) -> BrowserPassword:
    salt = secrets.token_bytes(16)
    digest = derive(raw, salt)
    publish_token(path, json.dumps({'version': 1, 'salt': salt.hex(), 'digest': digest.hex()}, separators=(',', ':')), durable=True)
    return BrowserPassword(salt, digest)


def prompt(path: Path) -> BrowserPassword:
    # Caller checks interactive TTY and holds the listening port before provisioning.
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        first = getpass.getpass('Choose your OpenRF browser password (12+ characters): ')
        second = getpass.getpass('Confirm your OpenRF browser password: ')
    if first != second:
        raise ValueError('Passwords do not match')
    return provision(path, first)


def prompt_retry(path: Path) -> BrowserPassword:
    while True:
        try:
            return prompt(path)
        except (ValueError, UnicodeError) as exc:
            print(str(exc) + '. Try again, or press Ctrl+C to cancel.')
