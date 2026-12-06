"""Explicit standalone-pack lifecycle; never manage legacy originals or compiler staging."""
from __future__ import annotations
from .request_errors import RequestValidationError
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import shutil
from . import coverage_compact as compact


def maintenance_blocker(folder):
    folder=Path(folder)
    if folder.is_symlink() and not folder.exists(): return 'Coverage storage disconnected'
    # The existing CLI has a workspace lock, not a destination-wide lock. Be
    # conservative: block management while a visible compiler is running, even
    # if it may be using a different destination. The operator must also avoid
    # starting a compiler during management (other namespaces are not visible).
    try:
        for p in Path('/proc').iterdir():
            if not p.name.isdecimal(): continue
            try:
                args=(p/'cmdline').read_bytes().split(b'\0')
            except (FileNotFoundError, ProcessLookupError, PermissionError): continue
            if any(a in (b'openrf.coverage_nationwide',b'openrf.coverage_compact',b'openrf.fcc_coverage') for a in args):
                # Nonmutating status/scan commands do not block.
                if any(a in (b'run',b'build',b'optimize',b'activate',b'deactivate',b'build-direct',b'direct') for a in args):
                    return 'Coverage compiler or activation is running; finish or pause it before managing installed packs'
    except OSError:
        return 'Unable to check for active coverage compiler'
    root=folder.resolve()
    for workspace in (root.parent/'fcc-nationwide',root.parent/'fcc-nationwide-pilot'):
        lock=workspace/'job.lock'
        if not lock.is_file(): continue
        try:
            with lock.open('rb') as f:
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: return 'Coverage compiler workspace is busy'
        except OSError: return 'Unable to check coverage compiler workspace'
    return None


def recovery_dir(folder,state):
    return compact.compact_target(folder,state).parent/'.maintenance'/state


def manageable(folder,state):
    from .coverage_downloads import NAMES
    if state not in NAMES: raise RequestValidationError('Unknown coverage state')
    target=compact.compact_target(folder,state); flag=target.with_suffix('.active')
    if recovery_dir(folder,state).exists(): raise RequestValidationError('Interrupted maintenance backup exists; manual recovery required')
    if compact.originals(folder,state): raise RequestValidationError('Legacy original packs retained; manage separately')
    if target.is_symlink() or flag.is_symlink(): raise RequestValidationError('Linked state files require manual review')
    active=compact.active_pack(folder,state,[])
    if not active: raise RequestValidationError('Only active standalone packs can be managed')
    import json
    marker=json.loads(flag.read_text())
    if not isinstance(marker,dict) or marker.get('mode')!='standalone': raise RequestValidationError('Only active standalone packs can be managed')
    return target,active[1],compact.stamp(target)


@contextmanager
def mutation_lock(folder,state):
    from .coverage_downloads import NAMES
    if state not in NAMES: raise RequestValidationError('Unknown coverage state')
    folder=Path(folder)
    if folder.is_symlink() and not folder.exists(): raise RequestValidationError('Coverage storage disconnected')
    root=compact.compact_target(folder,state).parent
    root.mkdir(parents=True,exist_ok=True)
    with (root/'.lifecycle.lock').open('a+b') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: raise RequestValidationError('Another coverage installation or management operation is active') from None
        yield


def guard(folder):
    blocker=maintenance_blocker(folder)
    if blocker: raise RequestValidationError(blocker)


def replace_pack(folder,state,staged,expected):
    with mutation_lock(folder,state):
        guard(folder)
        target,old,stamp=manageable(folder,state)
        if stamp!=expected: raise RequestValidationError('Installed coverage changed during download; refresh inventory')
        new=compact.manifest(staged)
        if new['vintage']<=old['vintage']: raise RequestValidationError('Replacement must have a newer revision')
        def keys(meta): return {(p['carrier'],p['technology'],p['environment']) for p in meta['layers']}
        if not keys(old)<=keys(new): raise RequestValidationError('Replacement omits existing coverage profiles; manual review required')
        flag=target.with_suffix('.active'); backup=recovery_dir(folder,state)
        backup.mkdir(parents=True,exist_ok=False)
        old_db=backup/target.name; old_flag=backup/flag.name
        changed=False
        try:
            os.link(target,old_db); os.link(flag,old_flag)
            os.replace(staged,target); changed=True
            os.replace(staged.with_suffix('.active'),flag)
            if not compact.active_pack(folder,state,[]): raise RequestValidationError('Replacement activation failed')
        except BaseException:
            if changed:
                os.replace(old_db,target); os.replace(old_flag,flag)
            shutil.rmtree(backup)
            raise
        # Old pack remains recoverable if the process crashes before cleanup.
        shutil.rmtree(backup)
        return 'updated'


def remove_pack(folder,state):
    with mutation_lock(folder,state):
        guard(folder)
        target,_,_=manageable(folder,state); flag=target.with_suffix('.active')
        backup=recovery_dir(folder,state); backup.mkdir(parents=True,exist_ok=False)
        old_db=backup/target.name; old_flag=backup/flag.name
        size=target.stat().st_size
        try:
            os.replace(flag,old_flag); os.replace(target,old_db)
        except BaseException:
            if old_db.exists(): os.replace(old_db,target)
            if old_flag.exists(): os.replace(old_flag,flag)
            shutil.rmtree(backup)
            raise
        shutil.rmtree(backup)
        return size
