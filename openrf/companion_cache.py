"""H4: opt-in, bounded, read-only Companion event schedule snapshot (Linux).

Private plaintext reference storage, not a native secure credential store.
Only explicit refresh/read/clear; never queues or sends a guest mutation.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import json
import os
import re
import stat
import time

from .companion_trust import CompanionError, CompanionHTTPError, _json

FORMAT = 'openrf-companion-event-cache'
TTL_SECONDS = 24 * 60 * 60
MAX_BYTES = 256 * 1024
MAX_EVENTS = 32
FILENAME = 'events-v1.json'
TEMPFILE = '.events-v1.tmp'
ID = re.compile(r'[0-9a-f]{32}')
EVENT_FIELDS = {'id', 'title', 'kind', 'start_utc', 'meeting', 'details', 'cancelled', 'route'}
ROUTE_FIELDS = {'name', 'attribution', 'source'}


def _text(value, maximum, *, empty=False):
    if not isinstance(value, str) or not (empty and value == '' or
            1 <= len(value) <= maximum and value.isprintable() and value.strip() == value):
        raise CompanionError('Invalid cached event text')
    try:
        value.encode('utf-8')
    except UnicodeError:
        raise CompanionError('Invalid cached event text') from None
    return value


def _project_events(value, *, stored=False):
    if not isinstance(value, list) or len(value) > MAX_EVENTS:
        raise CompanionError('Invalid event schedule size')
    result, seen = [], set()
    for item in value:
        if not isinstance(item, dict) or not EVENT_FIELDS - {'route'} <= set(item):
            raise CompanionError('Invalid event schedule record')
        if stored and set(item) != EVENT_FIELDS:
            raise CompanionError('Unexpected cached event fields')
        ident = item['id']
        if not isinstance(ident, str) or not ID.fullmatch(ident) or ident in seen:
            raise CompanionError('Invalid or duplicate event identifier')
        seen.add(ident)
        if item['kind'] not in ('gathering', 'hike') or type(item['cancelled']) is not bool:
            raise CompanionError('Invalid event status')
        start = item['start_utc']
        try:
            if not isinstance(start, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}\+00:00', start):
                raise ValueError
            if datetime.fromisoformat(start).astimezone(timezone.utc).isoformat(timespec='minutes') != start:
                raise ValueError
        except (ValueError, OverflowError):
            raise CompanionError('Invalid event date') from None
        route = item.get('route')
        summary = None
        if route is not None:
            if (not isinstance(route, dict) or not ROUTE_FIELDS <= set(route)
                    or (stored and set(route) != ROUTE_FIELDS)
                    or item['kind'] != 'hike' or item['cancelled']
                    or route['source'] != 'USER_IMPORTED_GPX_UNVERIFIED'):
                raise CompanionError('Invalid shared route summary')
            summary = {'name': _text(route['name'], 100),
                       'attribution': _text(route['attribution'], 240),
                       'source': route['source']}
        result.append({'id': ident, 'title': _text(item['title'], 80), 'kind': item['kind'],
                       'start_utc': start, 'meeting': _text(item['meeting'], 160),
                       'details': _text(item['details'], 500, empty=True),
                       'cancelled': item['cancelled'], 'route': summary})
    return result


def _private(info, *, directory):
    expected = stat.S_ISDIR if directory else stat.S_ISREG
    if (not expected(info.st_mode) or info.st_uid != os.getuid()
            or info.st_mode & 0o077 or (not directory and info.st_nlink != 1)):
        raise CompanionError('Cache requires a private user-owned directory and regular file')


@contextmanager
def _locked(path, *, create=False):
    # Use a dedicated local Linux filesystem directory. No final symlink or
    # lock-file path traversal; all file operations relative to the opened dir.
    if create:
        try:
            os.mkdir(path, mode=0o700)
        except FileExistsError:
            pass
    try:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except FileNotFoundError:
        if create:
            raise
        yield None
        return
    try:
        _private(os.fstat(fd), directory=True)
        # Serialize refresh, reads and removal across reference-client processes.
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield fd
    finally:
        os.close(fd)


def _load(fd):
    try:
        file = os.open(FILENAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    except FileNotFoundError:
        return None
    with os.fdopen(file, 'rb') as stream:
        _private(os.fstat(stream.fileno()), directory=False)
        value = _json(stream.read(MAX_BYTES + 1), MAX_BYTES)
    if (not isinstance(value, dict)
            or set(value) != {'format', 'version', 'scope', 'retrieved_at', 'expires_at', 'events'}
            or value['format'] != FORMAT or type(value['version']) is not int or value['version'] != 1
            or not isinstance(value['scope'], dict)
            or set(value['scope']) != {'host', 'certificate_sha256', 'participant_id'}
            or any(not isinstance(v, str) for v in value['scope'].values())
            or type(value['retrieved_at']) is not int or type(value['expires_at']) is not int
            or value['retrieved_at'] < 0
            or value['expires_at'] != value['retrieved_at'] + TTL_SECONDS):
        raise CompanionError('Invalid event cache format; clear it explicitly')
    value['events'] = _project_events(value['events'], stored=True)
    return value


def _remove(fd):
    if fd is not None:
        for name in (FILENAME, TEMPFILE):
            try:
                os.unlink(name, dir_fd=fd)
            except FileNotFoundError:
                pass
        os.fsync(fd)


def _save(fd, value):
    raw = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8')
    if len(raw) > MAX_BYTES:
        raise CompanionError('Event snapshot exceeds cache size limit')
    # At most one temporary name; recover an interrupted prior write while
    # holding the directory lock. Unlinking a symlink does not follow it.
    temp = TEMPFILE
    try:
        os.unlink(temp, dir_fd=fd)
    except FileNotFoundError:
        pass
    file = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                   0o600, dir_fd=fd)
    try:
        with os.fdopen(file, 'wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, FILENAME, src_dir_fd=fd, dst_dir_fd=fd)
        os.fsync(fd)
    finally:
        try:
            os.unlink(temp, dir_fd=fd)
        except FileNotFoundError:
            pass


def _scope(client, participant_id):
    if not isinstance(participant_id, str) or not ID.fullmatch(participant_id):
        raise CompanionError('A valid participant ID from verified status is required')
    host, pin = client.identity
    return {'host': host, 'certificate_sha256': pin, 'participant_id': participant_id}


def _match(snapshot, scope):
    if snapshot is not None and snapshot['scope'] != scope:
        raise CompanionError('Cache belongs to a different base or participant; clear it explicitly first')


class _AccessLost(CompanionError):
    pass


def _authorize(client, key, scope):
    profile = client.me(key)
    if profile['id'] != scope['participant_id']:
        raise CompanionError('Participant key does not match selected cache identity')
    capabilities = client.capabilities(key)
    if ('community:feed' not in profile['permissions'] or not capabilities['community_available']
            or not capabilities['features']['events']):
        raise _AccessLost('Community events access unavailable')


def refresh(path, client, key, participant_id, *, consent=False):
    """Replace the one schedule only after authorized reads and explicit opt-in.

    A verified access denial removes the selected snapshot. Network failure
    cannot prove revocation; a previously saved snapshot stays historical.
    """
    if consent is not True:
        raise CompanionError('Explicit consent to private plaintext event retention is required')
    scope = _scope(client, participant_id)
    with _locked(path, create=True) as fd:
        _match(_load(fd), scope)
        started = int(time.time())
        try:
            _authorize(client, key, scope)
            response = client.events(key)
            if not isinstance(response, dict) or set(response) != {'events'}:
                raise CompanionError('Unexpected event schedule response')
            events = _project_events(response['events'])
            _authorize(client, key, scope)
        except _AccessLost:
            _remove(fd)
            raise
        except CompanionHTTPError as exc:
            if exc.status in (401, 403):
                _remove(fd)
            raise
        now = int(time.time())
        if not 0 <= started <= now:
            raise CompanionError('Device clock changed during refresh')
        snapshot = {'format': FORMAT, 'version': 1, 'scope': scope,
                    'retrieved_at': now, 'expires_at': now + TTL_SECONDS, 'events': events}
        _save(fd, snapshot)
        return {'state': 'SAVED_SNAPSHOT', 'event_count': len(events), 'retrieved_at': now,
                'expires_at': snapshot['expires_at']}


def offline(path, client, participant_id):
    """Read only local historical data; never authenticate or contact a base."""
    scope = _scope(client, participant_id)
    with _locked(path) as fd:
        snapshot = _load(fd) if fd is not None else None
        _match(snapshot, scope)
        if snapshot is None:
            raise CompanionError('No saved event snapshot')
        now = int(time.time())
        if not snapshot['retrieved_at'] <= now < snapshot['expires_at']:
            _remove(fd)
            raise CompanionError('Cached event schedule expired or device clock moved backward; refresh online')
        return {**snapshot, 'state': 'OFFLINE_STALE', 'access_verified_now': False,
                'warning': 'Historical snapshot only; events, access and cancellations may have changed.'}


def clear(path):
    """Explicitly remove the single cache file; no request to the server."""
    with _locked(path) as fd:
        _remove(fd)
