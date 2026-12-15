"""Per-launch local credentials; no secrets in URLs, source or application data."""
from __future__ import annotations

import base64
import binascii
import hmac
import os
import secrets
import stat
from pathlib import Path
from typing import Protocol


class AuthorizationHeaders(Protocol):
    """Minimal interface shared by HTTPMessage and test header containers."""

    def get_all(self, name: str, failobj: list[str], /) -> list[str]: ...

REALM = 'OpenRF local administration'
USERNAME = 'openrf'


def private_get(path: str) -> bool:
    """Private API and shell gate; the opt-in Medical ID document has a separate exact-path gate."""
    return path in ('/', '/index.html') or (path.startswith('/api/') and path != '/api/health')


def new_token() -> str:
    return secrets.token_urlsafe(32)


def authorized(headers: AuthorizationHeaders, token: str) -> bool:
    values = headers.get_all('Authorization', [])
    if len(values) != 1 or len(values[0]) > 512:
        return False
    scheme, sep, value = values[0].partition(' ')
    if not sep:
        return False
    try:
        if scheme.lower() == 'basic':
            candidate = base64.b64decode(value, validate=True)
            expected = f'{USERNAME}:{token}'.encode('ascii')
        elif scheme.lower() == 'bearer':
            candidate = value.encode('ascii')
            expected = token.encode('ascii')
        else:
            return False
        return hmac.compare_digest(candidate, expected)
    except (UnicodeError, ValueError, binascii.Error):
        return False


def credential_path(port: int, home: Path | None = None) -> Path:
    return (home or Path.home()) / '.local' / 'share' / 'openrf' / 'runtime' / f'admin-{port}.token'


def _runtime_fd(parent: Path) -> int:
    # Anchor operations to the checked directory rather than resolving it again.
    fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    info = os.fstat(fd)
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        os.close(fd)
        raise PermissionError('OpenRF runtime directory must be owner-only (0700)')
    return fd


def publish_token(path: Path, token: str, *, durable: bool = False) -> None:
    """Atomically replace a credential inside a verified private directory."""
    parent = path.parent
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory = _runtime_fd(parent)
    name = '.admin-' + secrets.token_hex(16)
    created = False
    try:
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                     0o600, dir_fd=directory)
        created = True
        with os.fdopen(fd, 'w', encoding='ascii') as file:
            file.write(token + '\n')
            if durable:
                file.flush()
                os.fsync(file.fileno())
        os.replace(name, path.name, src_dir_fd=directory, dst_dir_fd=directory)
        if durable:
            os.fsync(directory)
    finally:
        try:
            if created:
                try:
                    os.unlink(name, dir_fd=directory)
                except FileNotFoundError:
                    pass
        finally:
            os.close(directory)


def remove_token(path: Path, token: str) -> None:
    """Read only a bounded, owner-only regular file; never follow a leaf link.

    The CLI calls this while it still owns the listening port, preventing an
    orderly shutdown from removing a replacement launch's credential.
    """
    try:
        directory = _runtime_fd(path.parent)
    except OSError:
        return
    try:
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                     dir_fd=directory)
        with os.fdopen(fd, 'rb') as file:
            info = os.fstat(file.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_mode & 0o077 or info.st_size > 128):
                return
            if not hmac.compare_digest(file.read(129), (token + '\n').encode('ascii')):
                return
            current = os.stat(path.name, dir_fd=directory, follow_symlinks=False)
            if (current.st_dev, current.st_ino) == (info.st_dev, info.st_ino):
                os.unlink(path.name, dir_fd=directory)
    except (OSError, UnicodeError):
        pass
    finally:
        os.close(directory)
