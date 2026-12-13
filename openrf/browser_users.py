"""Bounded local identities. Existing application records remain owner-only."""
from __future__ import annotations

import json
import os
import re
import secrets
import stat
import time
from pathlib import Path

from . import browser_password
from .local_auth import _runtime_fd, publish_token

MAX_USERS = 16
MAX_RECORD = 16384
ROLES = ('standard', 'guest')


def valid_name(name: str) -> bool:
    return isinstance(name, str) and re.fullmatch(r'[a-z][a-z0-9_-]{2,23}', name) is not None and name not in ('owner', 'openrf', 'admin', 'administrator')


def verifier(password: str) -> browser_password.BrowserPassword:
    raw = password.encode('utf-8')
    if len(password) < 12 or len(raw) > 128 or not password.strip() or any(ord(c) < 32 or ord(c) == 127 for c in password):
        raise ValueError('Use at least 12 characters, at most 128 UTF-8 bytes, without control characters.')
    salt = secrets.token_bytes(16)
    return browser_password.BrowserPassword(salt, browser_password.derive(raw, salt))


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate account record field')
        result[key] = value
    return result


class BrowserUsers:
    """Caller serializes operations with the server credential lock."""
    def __init__(self, path: Path):
        self.path = path
        self.users: dict[str, tuple[str, browser_password.BrowserPassword]] = {}
        self.failures = 0
        self.blocked_until = 0.0
        self.dummy = browser_password.BrowserPassword(secrets.token_bytes(16), secrets.token_bytes(32))
        try:
            directory = _runtime_fd(path.parent)
        except FileNotFoundError:
            return
        try:
            try:
                fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
            except FileNotFoundError:
                return
            with os.fdopen(fd, 'rb') as stream:
                info = os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_size > MAX_RECORD:
                    raise PermissionError('Account store must be owner-only and regular')
                record = json.loads(stream.read(MAX_RECORD + 1), object_pairs_hook=unique_object)
            if not isinstance(record, dict) or set(record) != {'version', 'users'} or type(record['version']) is not int or record['version'] != 1:
                raise ValueError('Invalid account store')
            users = record['users']
            if not isinstance(users, dict) or len(users) > MAX_USERS:
                raise ValueError('Invalid account inventory')
            for name, entry in users.items():
                if not valid_name(name) or not isinstance(entry, dict) or set(entry) != {'role', 'salt', 'digest'} or entry['role'] not in ROLES:
                    raise ValueError('Invalid account entry')
                salt, digest = bytes.fromhex(entry['salt']), bytes.fromhex(entry['digest'])
                if len(salt) != 16 or len(digest) != 32:
                    raise ValueError('Invalid account verifier')
                self.users[name] = (entry['role'], browser_password.BrowserPassword(salt, digest))
        finally:
            os.close(directory)

    def listing(self):
        return [(name, role) for name, (role, _) in sorted(self.users.items())]

    def authenticate(self, name, password):
        if time.monotonic() < self.blocked_until:
            return None
        entry = self.users.get(name)
        accepted = (entry[1] if entry else self.dummy).verify_password(password)
        if entry and accepted:
            self.failures = 0
            return entry[0]
        self.failures += 1
        if self.failures >= 5:
            self.blocked_until = time.monotonic() + 300
            self.failures = 0
        return None

    def _save(self, users):
        record = {'version': 1, 'users': {name: {'role': role, 'salt': v.salt.hex(), 'digest': v.digest.hex()} for name, (role, v) in users.items()}}
        publish_token(self.path, json.dumps(record, separators=(',', ':'), sort_keys=True))
        self.users = users

    def change(self, action, name, role='', password=''):
        if not valid_name(name):
            raise ValueError('Use a lowercase username of 3–24 letters, digits, underscores or hyphens; reserved names are not allowed.')
        updated = dict(self.users)
        if action == 'create':
            if name in updated or len(updated) >= MAX_USERS:
                raise ValueError('Username already exists or account limit reached.')
            if role not in ROLES:
                raise ValueError('Choose Standard or Guest.')
            updated[name] = (role, verifier(password))
        elif name not in updated:
            raise ValueError('Account not found.')
        elif action == 'delete':
            del updated[name]
        elif action == 'reset':
            updated[name] = (updated[name][0], verifier(password))
        elif action == 'role':
            if role not in ROLES:
                raise ValueError('Choose Standard or Guest.')
            updated[name] = (role, updated[name][1])
        else:
            raise ValueError('Invalid account action.')
        self._save(updated)
