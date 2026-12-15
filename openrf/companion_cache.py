"""H4/H5: opt-in, bounded, read-only Companion event and hike snapshot (Linux).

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
from .companion_routes import match_event, selected_revision, validate_event_id, validate_shared

FORMAT = 'openrf-companion-event-cache'
TTL_SECONDS = 24 * 60 * 60
MAX_BYTES = 256 * 1024
MAX_ROUTE_CACHE_BYTES = 512 * 1024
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
        raw = stream.read(MAX_ROUTE_CACHE_BYTES + 1)
        value = _json(raw, MAX_ROUTE_CACHE_BYTES)
    if (not isinstance(value, dict)
            or value.get('format') != FORMAT or type(value.get('version')) is not int
            or value['version'] not in (1, 2)
            or set(value) != ({'format', 'version', 'scope', 'retrieved_at', 'expires_at', 'events'}
                              | ({'shared_route'} if value['version'] == 2 else set()))
            or (value['version'] == 1 and len(raw) > MAX_BYTES)
            or not isinstance(value['scope'], dict)
            or set(value['scope']) != {'host', 'certificate_sha256', 'participant_id'}
            or any(not isinstance(v, str) for v in value['scope'].values())
            or type(value['retrieved_at']) is not int or type(value['expires_at']) is not int
            or value['retrieved_at'] < 0
            or value['expires_at'] != value['retrieved_at'] + TTL_SECONDS):
        raise CompanionError('Invalid event cache format; clear it explicitly')
    value['events'] = _project_events(value['events'], stored=True)
    if value['version'] == 2:
        validate_shared(value['shared_route'])
        match_event(value['shared_route'], value['events'])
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
    if len(raw) > (MAX_ROUTE_CACHE_BYTES if value['version'] == 2 else MAX_BYTES):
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
    return capabilities


def _event_listing(client, key):
    response = client.events(key)
    if not isinstance(response, dict) or set(response) != {'events'}:
        raise CompanionError('Unexpected event schedule response')
    return response['events'], _project_events(response['events'])


def _schedule_only(snapshot):
    return {**{key: value for key, value in snapshot.items() if key != 'shared_route'}, 'version': 1}


def refresh(path, client, key, participant_id, *, consent=False, route_id=None, route_consent=False):
    """Explicit read synchronization; one selected route with separate consent.

    After verifying identity/access, forget any previous geometry before refreshing.
    A pre-authorization transport failure leaves only the old historical status.
    """
    if consent is not True:
        raise CompanionError('Explicit consent to private plaintext event retention is required')
    if route_id is not None:
        validate_event_id(route_id)
        if route_consent is not True:
            raise CompanionError('Separate explicit consent to plaintext route geometry is required')
    elif route_consent is not False:
        raise CompanionError('Select exactly one hike for route retention')
    scope = _scope(client, participant_id)
    with _locked(path, create=True) as fd:
        previous = _load(fd)
        _match(previous, scope)
        started = int(time.time())
        shared = None
        route_state = 'NOT_REQUESTED'
        try:
            capabilities = _authorize(client, key, scope)
            if previous is not None and previous['version'] == 2:
                # Do not preserve stale geometry once a new authorized refresh starts.
                _save(fd, _schedule_only(previous))
            raw, events = _event_listing(client, key)
            if route_id is not None:
                route_state = 'UNAVAILABLE'
                revision = selected_revision(raw, events, route_id) if capabilities['features']['event_routes'] else None
                if revision is not None:
                    try:
                        response = client.event_route(key, route_id)
                    except CompanionHTTPError as exc:
                        if exc.status != 404:
                            raise
                    else:
                        if not isinstance(response, dict) or set(response) != {'route', 'revision'}:
                            raise CompanionError('Unexpected shared route response')
                        candidate = validate_shared({'event_id': route_id, **response})
                        if candidate['revision'] == revision:
                            # Read current listing again to detect replacement/removal/cancellation.
                            shared = candidate
                        else:
                            route_state = 'CHANGED'
                raw, events = _event_listing(client, key)
                if shared is not None:
                    if selected_revision(raw, events, route_id) != shared['revision']:
                        shared = None
                        route_state = 'CHANGED'
                    else:
                        match_event(shared, events)
                        route_state = 'SAVED_UNVERIFIED'
            final_capabilities = _authorize(client, key, scope)
            if shared is not None and not final_capabilities['features']['event_routes']:
                shared = None
                route_state = 'UNAVAILABLE'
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
        if shared is not None:
            snapshot.update(version=2, shared_route=shared)
        _save(fd, snapshot)
        return {'state': 'SAVED_SNAPSHOT', 'event_count': len(events), 'retrieved_at': now,
                'expires_at': snapshot['expires_at'], 'route_state': route_state}


def _read_snapshot(fd, scope):
    snapshot = _load(fd) if fd is not None else None
    _match(snapshot, scope)
    if snapshot is None:
        raise CompanionError('No saved event snapshot')
    now = int(time.time())
    if not snapshot['retrieved_at'] <= now < snapshot['expires_at']:
        _remove(fd)
        raise CompanionError('Cached event schedule expired or device clock moved backward; refresh online')
    return snapshot


def offline(path, client, participant_id):
    """Read only local historical schedule data; no route geometry or network."""
    scope = _scope(client, participant_id)
    with _locked(path) as fd:
        snapshot = _read_snapshot(fd, scope)
        shared = snapshot.get('shared_route')
        return {**_schedule_only(snapshot), 'state': 'OFFLINE_STALE', 'access_verified_now': False,
                'cached_route_event_id': shared['event_id'] if shared is not None else None,
                'warning': 'Historical snapshot only; events, access and cancellations may have changed.'}


def offline_route(path, client, participant_id, event_id):
    """Explicit read of the one selected route, marked stale and unverified."""
    validate_event_id(event_id)
    scope = _scope(client, participant_id)
    with _locked(path) as fd:
        snapshot = _read_snapshot(fd, scope)
        shared = snapshot.get('shared_route')
        if shared is None or shared['event_id'] != event_id:
            raise CompanionError('No saved route for the selected hike')
        return {**shared, 'state': 'OFFLINE_STALE_UNVERIFIED', 'access_verified_now': False,
                'retrieved_at': snapshot['retrieved_at'], 'expires_at': snapshot['expires_at'],
                'warning': 'Historical unverified GPX only. Route, access and conditions may have changed.'}


def clear(path):
    """Explicitly remove the single cache file; no request to the server."""
    with _locked(path) as fd:
        _remove(fd)
