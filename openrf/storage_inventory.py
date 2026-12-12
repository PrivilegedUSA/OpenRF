"""Bounded, local storage inventory and reviewed disposable FCC cache cleanup.

Never scan the entire data parent or return filenames, paths, or file contents.
Sizes are logical file bytes, not allocated disk blocks or a complete backup list.
"""
from contextlib import contextmanager, ExitStack
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import threading
import time

from . import coverage_overview
from .request_errors import RequestValidationError

_GUARD = threading.Lock()
_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
MAX_ENTRIES = 3000
MAX_DEPTH = 12
SCAN_SECONDS = 4
CACHE_LIMIT = 128
CACHE_BYTES = 16 * 1024 * 1024
_PACK = re.compile(r'fcc-[0-9]{2}(?:-[0-9]{6}|-shared)?\.sqlite3')
_CACHE = re.compile(r'[0-9a-f]{24}\.json')


@contextmanager
def directory(path):
    """Open every path component without following symlinks."""
    path = Path(path).absolute()
    if '..' in path.parts:
        raise ValueError('Unsafe directory')
    fd = os.open('/', _FLAGS)
    try:
        for component in path.parts[1:]:
            child = os.open(component, _FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def _volume(fd, volumes):
    dev = os.fstat(fd).st_dev
    if dev not in volumes:
        try:
            v = os.fstatvfs(fd)
            total, free = v.f_blocks * v.f_frsize, v.f_bavail * v.f_frsize
            if not 0 <= free <= total or total == 0:
                total = free = None
        except OSError:
            total = free = None
        volumes[dev] = dict(id=len(volumes)+1, total_bytes=total, free_bytes=free)
    return volumes[dev]['id']


def _walk(fd, dev, deadline, counts, depth=0):
    """Do not cross mount boundaries, follow links, or read file contents."""
    if depth > MAX_DEPTH:
        counts['partial'] = True
        return
    try:
        with os.scandir(fd) as entries:
            for entry in entries:
                if counts['examined'] >= MAX_ENTRIES or time.monotonic() >= deadline:
                    counts['partial'] = True
                    return
                counts['examined'] += 1
                try:
                    info = entry.stat(follow_symlinks=False)
                    if info.st_dev != dev or stat.S_ISLNK(info.st_mode):
                        counts['partial'] = True
                        continue
                    if stat.S_ISDIR(info.st_mode):
                        child = os.open(entry.name, _FLAGS, dir_fd=fd)
                        try:
                            actual = os.fstat(child)
                            if (actual.st_dev, actual.st_ino) != (info.st_dev, info.st_ino):
                                counts['partial'] = True
                            else:
                                _walk(child, dev, deadline, counts, depth+1)
                        finally:
                            os.close(child)
                    elif stat.S_ISREG(info.st_mode):
                        key = (info.st_dev, info.st_ino)
                        if key not in counts['seen']:
                            counts['seen'].add(key)
                            counts['bytes'] += info.st_size
                            counts['files'] += 1
                    else:
                        counts['partial'] = True
                except OSError:
                    counts['partial'] = True
    except OSError:
        counts['partial'] = True


def _category(key, path, files, volumes, deadline):
    result = dict(id=key, state='unavailable', bytes=None, files=None, volume=None)
    if path is None:
        return result
    try:
        with directory(path) as fd:
            result['volume'] = _volume(fd, volumes)
            counts = dict(bytes=0, files=0, examined=0, partial=False, seen=set())
            if files is None:
                _walk(fd, os.fstat(fd).st_dev, deadline, counts)
            else:
                for name in files:
                    try:
                        info = os.stat(name, dir_fd=fd, follow_symlinks=False)
                    except FileNotFoundError:
                        continue
                    except OSError:
                        counts['partial'] = True
                        continue
                    if not stat.S_ISREG(info.st_mode) or info.st_dev != os.fstat(fd).st_dev:
                        counts['partial'] = True
                        continue
                    ident = (info.st_dev, info.st_ino)
                    if ident not in counts['seen']:
                        counts['seen'].add(ident)
                        counts['bytes'] += info.st_size
                        counts['files'] += 1
            result.update(state='partial' if counts['partial'] else 'measured',
                          bytes=counts['bytes'], files=counts['files'])
    except FileNotFoundError:
        result['state'] = 'not_found'
    except (OSError, ValueError):
        pass
    return result


def inventory(server):
    if not _GUARD.acquire(blocking=False):
        raise RequestValidationError('Storage check already running; retry after it finishes')
    try:
        db = Path(server.repository.path)
        base = db.parent
        library = getattr(server, 'survival_library', None)
        try:
            lib_root = library.root() if library is not None else None
        except (OSError, sqlite3.Error, ValueError):
            lib_root = None
        dbs = [db.name, db.name+'.mesh-nodes.sqlite3', 'mesh-history.sqlite3',
               'imported-trails.sqlite3', 'survival-library.sqlite3']
        sidecars = lambda names: [name+suffix for name in names for suffix in ('','-wal','-shm','-journal')]
        roots = [('records', base, sidecars(dbs)),
                 ('maps', server.map_directory, None),
                 ('map_assets', server.map_asset_directory, None),
                 ('cellular_reference', base, sidecars(['cellular-reference.sqlite3'])),
                 ('coverage', base/'fcc-coverage', None),
                 ('library', lib_root, None),
                 ('recordings', base/'surveillance-recordings', None),
                 ('sdr', base/'sdr-captures', None),
                 ('vault', base/(db.name+'.personal-vault'), ['vault.orfv']),
                 ('public_mesh', base, ['public-reticulum.json','public-meshtastic.json','public-meshcore.json'])]
        volumes = {}
        deadline = time.monotonic()+SCAN_SECONDS
        rows = [_category(key,path,files,volumes,deadline) for key,path,files in roots]
        return dict(kind='OPENRF_STORAGE_INVENTORY', read_only=True,
                    collected_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                    categories=rows, volumes=list(volumes.values()),
                    entry_limit=MAX_ENTRIES, depth_limit=MAX_DEPTH,
                    totals_additive=False)
    finally:
        _GUARD.release()


def _stamp(info):
    return [info.st_size, info.st_mtime_ns, info.st_ino, info.st_dev, info.st_ctime_ns]


def _owned(info):
    return stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1


def _candidates(parent, stack, deadline):
    """Review only existing source-fingerprinted, correctly named cache files."""
    folders, rows = [], []
    budget = CACHE_BYTES
    for label, root in enumerate((parent, parent/'compact-v2')):
        if len(rows) >= CACHE_LIMIT:
            break
        try:
            source = stack.enter_context(directory(root))
            cache = stack.enter_context(directory(root/'.overview-v1'))
        except FileNotFoundError:
            continue
        except OSError:
            raise RequestValidationError('Coverage cache directory unavailable or unsafe') from None
        ci = os.fstat(cache)
        if ci.st_uid != os.getuid() or ci.st_mode & 0o022:
            raise RequestValidationError('Coverage cache directory ownership or permissions are unsafe')
        sources = {}
        with os.scandir(source) as entries:
            for i, entry in enumerate(entries):
                if i >= MAX_ENTRIES or time.monotonic() >= deadline:
                    raise RequestValidationError('Coverage cache review limit reached; no cleanup performed')
                if _PACK.fullmatch(entry.name):
                    info = entry.stat(follow_symlinks=False)
                    if stat.S_ISREG(info.st_mode):
                        sources[tuple(_stamp(info))] = entry.name
        folders.append((label,cache))
        with os.scandir(cache) as entries:
            for i, entry in enumerate(entries):
                if i >= MAX_ENTRIES or time.monotonic() >= deadline:
                    raise RequestValidationError('Coverage cache review limit reached; no cleanup performed')
                if not _CACHE.fullmatch(entry.name):
                    continue
                info = entry.stat(follow_symlinks=False)
                if not _owned(info) or info.st_size <= 0 or info.st_size > budget:
                    continue
                try:
                    fd = os.open(entry.name, os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK|os.O_CLOEXEC,dir_fd=cache)
                    with os.fdopen(fd,'rb') as stream:
                        if _stamp(os.fstat(stream.fileno())) != _stamp(info):
                            continue
                        raw = stream.read(info.st_size+1)
                    budget -= len(raw)
                    if len(raw) != info.st_size:
                        continue
                    value = json.loads(raw)
                    if not isinstance(value,dict) or set(value) != {'source','profile','factor','cells'}:
                        continue
                    stamp, profile, factor = value['source'],value['profile'],value['factor']
                    if not isinstance(stamp,list) or len(stamp)!=5 or any(type(v) is not int for v in stamp):
                        continue
                    name = sources.get(tuple(stamp))
                    if not name or not isinstance(profile,list) or len(profile)!=3 or not all(isinstance(p,str) for p in profile):
                        continue
                    if type(factor) is not int or factor not in (1,2,4,8,16,32,64,128) or not isinstance(value['cells'],list):
                        continue
                    key = [name,profile] if factor==1 else [name,profile,factor]
                    expected = hashlib.sha256(json.dumps(key).encode()).hexdigest()[:24]+'.json'
                    if expected != entry.name:
                        continue
                except (OSError, ValueError, TypeError, RecursionError):
                    continue
                rows.append((label,entry.name,_stamp(info),[ci.st_dev,ci.st_ino]))
                if len(rows)>=CACHE_LIMIT:
                    break
    return sorted(rows), dict(folders)


def cleanup(server, body):
    action = body.get('action')
    if action not in ('preview','apply') or set(body) != ({'action'} if action=='preview' else {'action','review','confirm'}):
        raise RequestValidationError('Choose cache preview or explicitly confirmed apply')
    if action=='apply' and (body['confirm'] is not True or not isinstance(body['review'],str) or not re.fullmatch('[0-9a-f]{64}',body['review'])):
        raise RequestValidationError('A reviewed cleanup and explicit confirmation are required')
    if not _GUARD.acquire(blocking=False):
        raise RequestValidationError('Storage check already running')
    try:
        if not coverage_overview._LOCK.acquire(timeout=0.1):
            raise RequestValidationError('Coverage cache is busy; retry later')
        try:
            with ExitStack() as stack:
                try:
                    rows, folders = _candidates(Path(server.repository.path).parent/'fcc-coverage',stack,time.monotonic()+SCAN_SECONDS)
                except OSError:
                    raise RequestValidationError('Coverage cache review unavailable; no cleanup performed') from None
                review = hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()
                result = dict(kind='OPENRF_CACHE_REVIEW',review=review,files=len(rows),bytes=sum(row[2][0] for row in rows),removed_files=0,removed_bytes=0,skipped=0)
                if action=='preview':
                    return result
                if review!=body['review']:
                    raise RequestValidationError('Cache changed since review; preview again')
                for label,name,stamp,_ in rows:
                    try:
                        info=os.stat(name,dir_fd=folders[label],follow_symlinks=False)
                        if not _owned(info) or _stamp(info)!=stamp:
                            result['skipped']+=1
                            continue
                        os.unlink(name,dir_fd=folders[label])
                        result['removed_files']+=1
                        result['removed_bytes']+=stamp[0]
                    except OSError:
                        result['skipped']+=1
                return result
        finally:
            coverage_overview._LOCK.release()
    finally:
        _GUARD.release()
