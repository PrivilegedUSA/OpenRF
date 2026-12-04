"""Per-launch local credentials; no secrets in URLs, source or application data."""
from __future__ import annotations

import base64
import binascii
import hmac
import os
import secrets
import stat
import tempfile
from pathlib import Path

REALM = 'OpenRF local administration'
USERNAME = 'openrf'


def private_get(path: str) -> bool:
    """Only the health probe and allowlisted static source are public on loopback."""
    return path in ('/', '/index.html') or (path.startswith('/api/') and path != '/api/health')


def new_token() -> str:
    return secrets.token_urlsafe(32)


def authorized(headers, token: str) -> bool:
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


def publish_token(path: Path, token: str) -> None:
    """Atomic owner-only file. Fail closed on an insecure runtime directory."""
    parent = path.parent
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = parent.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise PermissionError('OpenRF runtime directory must be owner-only (0700)')
    fd, name = tempfile.mkstemp(prefix='.admin-', dir=parent)
    try:
        with os.fdopen(fd, 'w', encoding='ascii') as file:
            file.write(token + '\n')
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def remove_token(path: Path, token: str) -> None:
    # Never delete a different launch's credential.
    try:
        if not path.is_symlink() and path.read_text(encoding='ascii').strip() == token:
            path.unlink()
    except (OSError, UnicodeError):
        pass
