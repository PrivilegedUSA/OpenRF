"""Phase 9A: bounded, in-memory authenticated vault envelope; no I/O or sessions.

The v1 header fixes the algorithm and work factor. A fresh salt and nonce are
created for each encryption. No user-controlled KDF parameters are accepted.
"""
from __future__ import annotations

import hashlib
import secrets

from .request_errors import RequestValidationError

MAGIC = b'OpenRF-vault-v1\x00'
ITERATIONS = 600_000
SALT_BYTES = 16
NONCE_BYTES = 12
TAG_BYTES = 16
HEADER_BYTES = len(MAGIC) + SALT_BYTES + NONCE_BYTES
MAX_PLAINTEXT_BYTES = 16 * 1024 * 1024
MAX_ENVELOPE_BYTES = HEADER_BYTES + MAX_PLAINTEXT_BYTES + TAG_BYTES
INVALID_ENVELOPE = 'Vault could not be authenticated: incorrect passphrase or invalid envelope'


def _backend():
    try:
        from cryptography.exceptions import InvalidTag
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError:
        raise RequestValidationError('Vault encryption unavailable: optional cryptography package required') from None
    return AESGCM, InvalidTag


def available() -> bool:
    """Dependency import availability, not a guarantee of operational security."""
    try:
        _backend()
    except RequestValidationError:
        return False
    return True


def _password(passphrase: str) -> bytes:
    if not isinstance(passphrase, str) or not 12 <= len(passphrase) <= 256 or not passphrase.strip():
        raise RequestValidationError('Use a nonempty vault passphrase of 12–256 characters')
    try:
        return passphrase.encode('utf-8', errors='strict')
    except UnicodeError:
        raise RequestValidationError('Invalid vault passphrase encoding') from None


def _key(password: bytes, salt: bytes) -> bytes:
    return hashlib.pbkdf2_hmac('sha256', password, MAGIC + salt, ITERATIONS, dklen=32)


def seal(plaintext: bytes, passphrase: str) -> bytes:
    """Encrypt a bounded opaque byte payload; returns an authenticated envelope."""
    if not isinstance(plaintext, bytes) or len(plaintext) > MAX_PLAINTEXT_BYTES:
        raise RequestValidationError('Invalid vault payload type or size')
    password = _password(passphrase)
    aesgcm, _ = _backend()
    salt = secrets.token_bytes(SALT_BYTES)
    nonce = secrets.token_bytes(NONCE_BYTES)
    header = MAGIC + salt + nonce
    return header + aesgcm(_key(password, salt)).encrypt(nonce, plaintext, header)


def unseal(envelope: bytes, passphrase: str) -> bytes:
    """Authenticate before returning any plaintext; never writes or logs secrets."""
    if (not isinstance(envelope, bytes) or not HEADER_BYTES + TAG_BYTES <= len(envelope) <= MAX_ENVELOPE_BYTES
            or not envelope.startswith(MAGIC)):
        raise RequestValidationError(INVALID_ENVELOPE)
    password = _password(passphrase)
    aesgcm, invalid_tag = _backend()
    header = envelope[:HEADER_BYTES]
    salt = header[len(MAGIC):len(MAGIC) + SALT_BYTES]
    nonce = header[-NONCE_BYTES:]
    try:
        return aesgcm(_key(password, salt)).decrypt(nonce, envelope[HEADER_BYTES:], header)
    except invalid_tag:
        raise RequestValidationError(INVALID_ENVELOPE) from None
