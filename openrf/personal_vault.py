"""Bounded encrypted personal records; passphrase required for every content operation."""
import base64
from contextlib import contextmanager
import os
import fcntl
from pathlib import Path
import secrets
import stat
import threading
import time

from . import vault_crypto as crypto, vault_records as records
from .request_errors import RequestValidationError

MARKER = b'OpenRF empty personal vault v1'
SIZE = crypto.HEADER_BYTES + len(MARKER) + crypto.TAG_BYTES
MAX_SIZE = crypto.HEADER_BYTES + records.MAX_TOTAL + crypto.TAG_BYTES
TIMEOUT = 300
RETRY = 5
FILENAME = 'vault.orfv'


def boot_clock():
    return time.clock_gettime(time.CLOCK_BOOTTIME) if hasattr(time, 'CLOCK_BOOTTIME') else time.monotonic()


def private_dir(info, *, strict=False):
    if info.st_uid != os.getuid() or info.st_mode & (0o077 if strict else 0o022):
        raise PermissionError('Unsafe vault directory permissions')


class PersonalVault:
    def __init__(self, db_path, *, clock=boot_clock):
        db = Path(os.path.abspath(db_path))
        self.parent = db.parent
        self.dirname = db.name + '.personal-vault'
        self.clock = clock
        self.guard = threading.Lock()
        self.deadline = 0
        self.identity = None
        self.retry_at = 0

    @contextmanager
    def directory(self, create=False):
        # Walk each component without following symlinks. Anchor all operations
        # to checked directory descriptors, including atomic publication.
        flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        fd = os.open('/', flags)
        try:
            for part in self.parent.parts[1:]:
                child = os.open(part, flags, dir_fd=fd)
                os.close(fd)
                fd = child
            private_dir(os.fstat(fd))
            if create:
                try:
                    os.mkdir(self.dirname, 0o700, dir_fd=fd)
                    os.fsync(fd)
                except FileExistsError:
                    pass
            vault = os.open(self.dirname, flags, dir_fd=fd)
            try:
                private_dir(os.fstat(vault), strict=True)
                fcntl.flock(vault, fcntl.LOCK_EX | fcntl.LOCK_NB)
                yield vault
            finally:
                os.close(vault)
        finally:
            os.close(fd)

    def read(self, directory):
        fd = os.open(FILENAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_mode & 0o077 or info.st_nlink != 1 or not crypto.HEADER_BYTES + crypto.TAG_BYTES <= info.st_size <= MAX_SIZE):
                raise PermissionError('Unsafe vault file')
            raw = stream.read(MAX_SIZE + 1)
            after = os.fstat(stream.fileno())
            if len(raw) != info.st_size or self.signature(info) != self.signature(after):
                raise OSError('Changed vault file')
            return raw, self.signature(info)

    @staticmethod
    def signature(info):
        return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)

    def publish(self, directory, raw, *, expected=None):
        name = '.pending-' + secrets.token_hex(16)
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            # No overwrite even if a file appears during setup.
            if expected is None:
                os.link(name, FILENAME, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
            else:
                _, current = self.read(directory)
                if current != expected:
                    raise RequestValidationError('Vault changed before write')
                os.replace(name, FILENAME, src_dir_fd=directory, dst_dir_fd=directory)
        finally:
            try:
                os.unlink(name, dir_fd=directory)
            except FileNotFoundError:
                pass
            os.fsync(directory)

    def _lock(self):
        self.deadline = 0
        self.identity = None

    def _status(self):
        state = 'missing'
        identity = None
        try:
            with self.directory() as directory:
                _, identity = self.read(directory)
                state = 'locked'
        except FileNotFoundError:
            pass
        except OSError:
            state = 'unavailable'
        available = crypto.available()
        if not available or identity != self.identity or self.clock() >= self.deadline:
            self._lock()
        if state == 'locked' and self.identity is not None:
            state = 'unlocked'
        return {'state': state, 'crypto_available': available, 'content_enabled': True,
                'session_seconds': max(0, int(self.deadline - self.clock())),
                'retry_seconds': max(0, int(self.retry_at - self.clock() + .999))}

    def status(self):
        if not self.guard.acquire(blocking=False):
            raise RequestValidationError('Vault operation busy; retry shortly')
        try:
            return self._status()
        finally:
            self.guard.release()

    def change(self, body):
        if not isinstance(body, dict) or body.get('confirmed') is not True:
            raise RequestValidationError('Explicit vault confirmation required')
        action = body.get('action')
        if not isinstance(action, str):
            raise RequestValidationError('Invalid vault operation')
        if action in ('backup', 'restore', 'rotate'):
            return self.recovery(body)
        if action in ('list', 'read', 'add', 'update', 'delete'):
            return self.content(body)
        if action not in ('create', 'unlock', 'lock') or set(body) != ({'action', 'confirmed'} if action == 'lock' else {'action', 'confirmed', 'passphrase'}):
            raise RequestValidationError('Invalid vault operation')
        if not self.guard.acquire(blocking=False):
            raise RequestValidationError('Vault operation busy; retry shortly')
        try:
            self._lock()
            if action == 'lock':
                return self._status()
            if self.clock() < self.retry_at:
                raise RequestValidationError('Vault retry cooldown active')
            # Throttle all attempts, including malformed requests after the gate.
            try:
                crypto._password(body['passphrase'])
                if not crypto.available():
                    raise RequestValidationError('Optional vault encryption backend unavailable')
                with self.directory(create=action == 'create') as directory:
                    if action == 'create':
                        # Reject any existing entry, including a broken symlink.
                        try:
                            os.stat(FILENAME, dir_fd=directory, follow_symlinks=False)
                        except FileNotFoundError:
                            pass
                        else:
                            raise RequestValidationError('Vault already exists; never overwritten')
                        self.publish(directory, crypto.seal(MARKER, body['passphrase']))
                    else:
                        raw, identity = self.read(directory)
                        records.decode(crypto.unseal(raw, body['passphrase']), MARKER)
                        _, current = self.read(directory)
                        if current != identity:
                            raise RequestValidationError('Vault changed during unlock')
                        self.identity = identity
                        self.deadline = self.clock() + TIMEOUT
            except OSError:
                raise RequestValidationError('Vault storage unavailable; check private Linux storage and refresh status') from None
            finally:
                self.retry_at = self.clock() + RETRY
            return self._status()
        finally:
            self.guard.release()

    def content(self, body):
        action = body['action']
        fields = {'action', 'confirmed', 'passphrase'}
        if action in ('read', 'update', 'delete'):
            fields.add('id')
        if action in ('add', 'update'):
            fields.update(('kind', 'title', 'content'))
        if set(body) != fields or body.get('confirmed') is not True:
            raise RequestValidationError('Invalid vault content operation')
        if not self.guard.acquire(blocking=False):
            raise RequestValidationError('Vault operation busy; retry shortly')
        try:
            if self._status()['state'] != 'unlocked':
                raise RequestValidationError('Unlock vault first')
            if self.clock() < self.retry_at:
                raise RequestValidationError('Vault retry cooldown active')
            try:
                with self.directory() as directory:
                    raw, identity = self.read(directory)
                    if identity != self.identity:
                        raise RequestValidationError('Vault changed; unlock again')
                    items = records.decode(crypto.unseal(raw, body['passphrase']), MARKER)
                    result, changed = records.apply(items, body)
                    if self.clock() >= self.deadline:
                        raise RequestValidationError('Vault verification expired')
                    if changed:
                        encrypted = crypto.seal(records.encode(items), body['passphrase'])
                        if self.clock() >= self.deadline:
                            raise RequestValidationError('Vault verification expired')
                        self.publish(directory, encrypted, expected=identity)
                        _, self.identity = self.read(directory)
                    else:
                        _, current = self.read(directory)
                        if current != identity:
                            raise RequestValidationError('Vault changed during read')
                status = self._status()
                if status['state'] != 'unlocked':
                    raise RequestValidationError('Vault verification no longer active; inspect status')
                return {**status, **result}
            except (OSError, RequestValidationError):
                self._lock()
                raise RequestValidationError('Vault content operation unsuccessful; unlock and inspect status before retrying') from None
            finally:
                self.retry_at = self.clock() + RETRY
        finally:
            self.guard.release()

    def recovery(self, body):
        action = body['action']
        fields = {'action', 'confirmed', 'passphrase'}
        if action == 'restore':
            fields.add('backup')
        if action == 'rotate':
            fields.add('new_passphrase')
        if set(body) != fields or body.get('confirmed') is not True:
            raise RequestValidationError('Invalid vault recovery operation')
        if not self.guard.acquire(blocking=False):
            raise RequestValidationError('Vault operation busy; retry shortly')
        try:
            state = self._status()['state']
            if state != ('missing' if action == 'restore' else 'unlocked'):
                raise RequestValidationError('Restore requires a missing vault; backup and passphrase change require unlock')
            if self.clock() < self.retry_at:
                raise RequestValidationError('Vault retry cooldown active')
            try:
                crypto._password(body['passphrase'])
                if not crypto.available():
                    raise RequestValidationError('Optional vault encryption backend unavailable')
                result = {}
                if action == 'restore':
                    encoded = body['backup']
                    if not isinstance(encoded, str) or len(encoded) > ((MAX_SIZE + 2) // 3) * 4:
                        raise RequestValidationError('Invalid backup size')
                    try:
                        raw = base64.b64decode(encoded, validate=True)
                    except (ValueError, TypeError):
                        raise RequestValidationError('Invalid backup encoding') from None
                    if len(raw) > MAX_SIZE or base64.b64encode(raw).decode('ascii') != encoded:
                        raise RequestValidationError('Invalid backup encoding or size')
                    plaintext = crypto.unseal(raw, body['passphrase'])
                    records.decode(plaintext, MARKER)
                    encrypted = crypto.seal(plaintext, body['passphrase'])
                    with self.directory(create=True) as directory:
                        self.publish(directory, encrypted)  # Atomic no-clobber, even if state changed.
                    result = {'restored': True}
                else:
                    with self.directory() as directory:
                        raw, identity = self.read(directory)
                        if identity != self.identity:
                            raise RequestValidationError('Vault changed; unlock again')
                        plaintext = crypto.unseal(raw, body['passphrase'])
                        records.decode(plaintext, MARKER)
                        if action == 'rotate':
                            crypto._password(body['new_passphrase'])
                            if body['new_passphrase'] == body['passphrase']:
                                raise RequestValidationError('Choose a different passphrase')
                            encrypted = crypto.seal(plaintext, body['new_passphrase'])
                            if self.clock() >= self.deadline:
                                raise RequestValidationError('Vault verification expired')
                            self.publish(directory, encrypted, expected=identity)
                            result = {'rotated': True}
                        else:
                            _, current = self.read(directory)
                            if current != identity or self.clock() >= self.deadline:
                                raise RequestValidationError('Vault changed or verification expired')
                            result = {'backup': base64.b64encode(raw).decode('ascii')}
                # All recovery operations end verification, including export.
                self._lock()
            except (OSError, RequestValidationError):
                self._lock()
                raise RequestValidationError('Vault recovery operation unsuccessful or outcome uncertain; inspect status before retrying') from None
            finally:
                self.retry_at = self.clock() + RETRY
            return {**self._status(), **result}
        finally:
            self.guard.release()

    def close(self):
        with self.guard:
            self._lock()
