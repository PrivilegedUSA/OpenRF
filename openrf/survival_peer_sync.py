"""Bounded, read-only manifests for operator-controlled offline peer exchanges."""
from __future__ import annotations

import hashlib
import re
import threading
import time
from contextlib import contextmanager

from . import survival_documents as documents
from .request_errors import RequestValidationError
from .survival_sharing import MAX_FILES, file_identity, selections
from .survival_library import document_revision

FORMAT = 'openrf-peer-files-v1'
MAX_BYTES = 128 * 1024**2
MAX_SECONDS = 10
CHUNK = 1024**2
_SLOT = threading.Lock()


@contextmanager
def operation():
    if not _SLOT.acquire(blocking=False):
        raise RequestValidationError('Another peer manifest check is running; retry later')
    try:
        yield [MAX_BYTES], time.monotonic() + MAX_SECONDS
    finally:
        _SLOT.release()


def digest(stream, size, budget, deadline):
    """Return no digest if the bounded scan cannot finish; never return a partial hash."""
    if size > budget[0] or time.monotonic() >= deadline:
        return None
    before = file_identity(stream)
    if before[2] != size:
        raise RequestValidationError('File size changed; rescan the library')
    h = hashlib.sha256()
    remaining = size
    while remaining:
        if time.monotonic() >= deadline:
            return None
        block = stream.read(min(CHUNK, remaining))
        if not block:
            raise RequestValidationError('File changed during checksum check')
        h.update(block)
        remaining -= len(block)
        budget[0] -= len(block)
    if file_identity(stream) != before:
        raise RequestValidationError('File changed during checksum check')
    return h.hexdigest()


def export(library, files):
    with operation() as (budget, deadline):
        chosen = selections(library, files)
        result = []
        for item in chosen:
            with documents.indexed(library, item['file'], item['revision'], allow_zim=True) as (stream, _, _):
                if file_identity(stream) != item['fingerprint']:
                    raise RequestValidationError('Selection changed; rescan the library')
                checksum = digest(stream, item['size'], budget, deadline)
                if file_identity(stream) != item['fingerprint']:
                    raise RequestValidationError('Selection changed; rescan the library')
            result.append({'file': item['file'], 'size': item['size'], 'sha256': checksum})
        return {'format': FORMAT, 'files': result}


def validate(manifest):
    if (not isinstance(manifest, dict) or set(manifest) != {'format', 'files'}
            or manifest['format'] != FORMAT or not isinstance(manifest['files'], list)
            or not 1 <= len(manifest['files']) <= MAX_FILES):
        raise RequestValidationError('Invalid peer file manifest')
    seen = set()
    for item in manifest['files']:
        if not isinstance(item, dict) or set(item) != {'file', 'size', 'sha256'}:
            raise RequestValidationError('Invalid peer manifest entry')
        documents.parts(item['file'])
        checksum = item['sha256']
        if (item['file'] in seen or type(item['size']) is not int or not 0 <= item['size'] < 2**63
                or (checksum is not None and (not isinstance(checksum, str) or not re.fullmatch('[0-9a-f]{64}', checksum)))):
            raise RequestValidationError('Invalid peer manifest metadata')
        seen.add(item['file'])


def compare(library, manifest):
    validate(manifest)
    with operation() as (budget, deadline):
        with library.lock, documents.root_fd(library) as (root, _, identity), library.connect() as db:
            indexed = {}
            for item in manifest['files']:
                row = db.execute('SELECT * FROM resources WHERE root=? AND relative_path=?',
                                 (str(root), item['file'])).fetchone()
                if row is not None:
                    indexed[item['file']] = dict(row)
        result = []
        for item in manifest['files']:
            row = indexed.get(item['file'])
            state = 'not_indexed'
            if row is not None:
                state = 'unavailable_or_changed'
                if row['availability'] == 'present':
                    try:
                        revision = document_revision(str(root), identity, item['file'], row['size_bytes'], row['mtime_ns'])
                        with documents.indexed(library, item['file'], revision, allow_zim=True) as (stream, local, _):
                            if local['size_bytes'] != item['size']:
                                state = 'different_size'
                            elif item['sha256'] is None:
                                state = 'checksum_not_supplied'
                            else:
                                checksum = digest(stream, item['size'], budget, deadline)
                                state = ('not_checked_limit' if checksum is None else
                                         'checksum_match' if checksum == item['sha256'] else 'checksum_conflict')
                    except (ValueError, OSError):
                        state = 'unavailable_or_changed'
            result.append({'file': item['file'], 'size': item['size'], 'state': state})
        with library.lock, documents.root_fd(library) as (current_root, _, current_identity):
            if (current_root, current_identity) != (root, identity):
                raise RequestValidationError('Library location changed; compare again')
        return {'files': result, 'notice': 'Read-only exact-relative-path comparison. Not indexed does not prove absent. Matching SHA-256 checks content, not provenance or trust. Unchecked files are not verified; no files or labels were changed.'}
