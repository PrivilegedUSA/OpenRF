"""Versioned chunked authenticated local backup envelope, no plaintext staging.

Each frame uses AES-256-GCM from cryptography. A fresh salt and nonce prefix
are generated per archive; frame index and final flag are authenticated.
The mandatory short final frame (possibly empty) binds the end of the stream.
This composition is experimental pending independent security review.
"""
from __future__ import annotations

import hashlib
import io
import secrets
import struct
import getpass
import warnings

MAGIC = b'OpenRF-backup-v1\x00'
CHUNK = 1024**2
TAG = 16
FRAME = CHUNK + TAG
HEADER = len(MAGIC) + 16 + 4
ITERATIONS = 600_000
INVALID = 'Encrypted backup could not be authenticated (wrong passphrase or damaged archive)'


def _cipher(passphrase, header):
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError:
        raise ValueError('Encrypted backup requires the optional cryptography package') from None
    if not isinstance(passphrase, str) or not 12 <= len(passphrase) <= 256 or not passphrase.strip():
        raise ValueError('Use a nonempty backup passphrase of 12–256 characters')
    try:
        password = passphrase.encode('utf-8', errors='strict')
    except UnicodeError:
        raise ValueError('Invalid backup passphrase encoding') from None
    key = hashlib.pbkdf2_hmac('sha256', password, header[:-4], ITERATIONS, dklen=32)
    return AESGCM(key)


def prompt(label):
    # Refuse getpass's echoed-input fallback (including noninteractive pipes).
    with warnings.catch_warnings():
        warnings.simplefilter('error', getpass.GetPassWarning)
        try:
            return getpass.getpass(label)
        except (getpass.GetPassWarning, EOFError):
            raise ValueError('An interactive non-echoing terminal is required') from None


def _params(header, index, final):
    counter = struct.pack('>Q', index)
    return header[-4:] + counter, header + counter + bytes([final])


class Writer:
    """Non-seekable ZIP output; finish explicitly only after ZIP close succeeds."""
    def __init__(self, stream, passphrase):
        self.stream = stream
        self.header = MAGIC + secrets.token_bytes(20)
        self.cipher = _cipher(passphrase, self.header)
        self.index = 0
        self.buffer = bytearray()
        self.finished = False
        stream.write(self.header)

    def _frame(self, data, final):
        nonce, aad = _params(self.header, self.index, final)
        self.stream.write(self.cipher.encrypt(nonce, data, aad))
        self.index += 1

    def write(self, data):
        if self.finished:
            raise ValueError('Encrypted backup already finalized')
        view = memoryview(data)
        for offset in range(0, len(view), CHUNK):
            self.buffer.extend(view[offset:offset+CHUNK])
            if len(self.buffer) >= CHUNK:
                self._frame(bytes(self.buffer[:CHUNK]), False)
                del self.buffer[:CHUNK]
        return len(view)

    def flush(self):
        self.stream.flush()

    def finish(self):
        if self.finished:
            raise ValueError('Encrypted backup already finalized')
        self._frame(bytes(self.buffer), True)
        self.buffer.clear()
        self.finished = True


class Reader(io.RawIOBase):
    """Seekable, bounded-memory plaintext view over independently authenticated frames."""
    def __init__(self, stream, size, passphrase, max_plaintext):
        try:
            from cryptography.exceptions import InvalidTag
        except ImportError:
            raise ValueError('Encrypted backup requires the optional cryptography package') from None
        self.invalid_tag = InvalidTag
        self.stream = stream
        stream.seek(0)
        self.header = stream.read(HEADER)
        if len(self.header) != HEADER or not self.header.startswith(MAGIC):
            raise ValueError(INVALID)
        self.full, remainder = divmod(size-HEADER, FRAME)
        if self.full < 0 or not TAG <= remainder < FRAME:
            raise ValueError(INVALID)
        self.tail = remainder - TAG
        self.size = self.full * CHUNK + self.tail
        if self.size > max_plaintext:
            raise ValueError('Encrypted archive size limit exceeded')
        self.cipher = _cipher(passphrase, self.header)
        self.position = 0
        self.cached_index = -1
        self.cached = b''
        # Authenticate every frame, including bytes not visited by ZIP parsing.
        for index in range(self.full+1):
            self._chunk(index)

    def _chunk(self, index):
        if index != self.cached_index:
            final = index == self.full
            length = self.tail + TAG if final else FRAME
            self.stream.seek(HEADER + index*FRAME)
            data = self.stream.read(length)
            if len(data) != length:
                raise ValueError(INVALID)
            nonce, aad = _params(self.header, index, final)
            try:
                self.cached = self.cipher.decrypt(nonce, data, aad)
            except self.invalid_tag:
                raise ValueError(INVALID) from None
            self.cached_index = index
        return self.cached

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        base = {io.SEEK_SET:0, io.SEEK_CUR:self.position, io.SEEK_END:self.size}[whence]
        if base+offset < 0:
            raise OSError('Negative archive position')
        self.position = base+offset
        return self.position

    def readinto(self, buffer):
        view = memoryview(buffer).cast('B')
        written = 0
        while written < len(view) and self.position < self.size:
            index, offset = divmod(self.position, CHUNK)
            data = self._chunk(index)
            count = min(len(view)-written, len(data)-offset)
            view[written:written+count] = data[offset:offset+count]
            self.position += count
            written += count
        return written
