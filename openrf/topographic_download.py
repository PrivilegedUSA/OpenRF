"""Explicit, bounded USGS Topographic online preparation for offline raster viewing.

Only saved operator-selected areas may be fetched. The destination is a private
MBTiles archive, never the application's source tree or investigation database.
No URLs are supplied by callers, and failed/cancelled runs leave no published
partial package. USGS raster tiles are *not* a numeric terrain elevation model.
"""
from __future__ import annotations

import os
import json
import stat
import secrets
import sqlite3
from contextlib import closing
from copy import deepcopy
import threading
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPRedirectHandler

from .map_areas import get_area, area_tile_manifest, AreaError
from .offline_maps import MAP_ID, MAX_TILE_BYTES, _image_matches_format, _inspect_map, MapBusy, MapExists

MAX_TOPO_TILES = 96
MAX_TOPO_BYTES = 64 * 1024 * 1024
MAX_JOB_SECONDS = 150
CHECKPOINT_NAME = ".openrf-usgs-resume.part"
MAX_STAGE_BYTES = 80 * 1024 * 1024
BASE_URL = 'https://basemap.nationalmap.gov/arcgis/rest/services/USGSTopo/MapServer/tile'
ATTRIBUTION = 'USGS The National Map, USGSTopo; 3DEP; OpenStreetMap contributors (where applicable)'


class TopoError(ValueError):
    pass


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise TopoError('Unexpected USGS redirect; download stopped')


_opener = build_opener(_NoRedirect())


def fetch_tile(z: int, x: int, y: int) -> bytes:
    """Trusted fixed host and numeric XYZ only; limit redirects and byte count."""
    if not (0 <= z <= 18 and 0 <= x < (1 << z) and 0 <= y < (1 << z)):
        raise TopoError('Invalid requested XYZ tile')
    request = Request(f'{BASE_URL}/{z}/{y}/{x}', headers={'User-Agent': 'OpenRF/0.2 offline-topo-preparation', 'Accept': 'image/png,image/jpeg,image/webp'})
    with _opener.open(request, timeout=5) as response:
        if response.status != 200:
            raise TopoError('Topographic tile service did not return a map image')
        image = response.read(MAX_TILE_BYTES + 1)
    if not (0 < len(image) <= MAX_TILE_BYTES and _image_matches_format(image, 'mixed')):
        raise TopoError('USGS returned an invalid or oversized raster tile')
    return image


def _checkpoint_path(folder):
    return folder / CHECKPOINT_NAME


def _checkpoint_identity(manifest, map_id):
    return {'version': 1, 'provider': BASE_URL, 'map_id': map_id,
            'area_id': manifest['area_id'], 'bounds': manifest['bounds_wgs84'],
            'minzoom': manifest['minzoom'], 'maxzoom': manifest['maxzoom'],
            'candidate_tiles': manifest['candidate_tile_slots']}


def _stage_exists(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_STAGE_BYTES:
        raise TopoError('Invalid saved checkpoint; discard it before retrying')
    return True


def checkpoint_status(folder):
    path = _checkpoint_path(folder)
    try:
        if not _stage_exists(path):
            return None
        with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True, timeout=0.2)) as db:
            db.execute('PRAGMA trusted_schema=OFF')
            row = db.execute("SELECT value FROM metadata WHERE name='openrf_checkpoint'").fetchone()
            ident = json.loads(row[0])
            count = db.execute('SELECT COUNT(*) FROM tiles').fetchone()[0]
            if (ident['version'] != 1 or ident['provider'] != BASE_URL or
                not isinstance(ident['map_id'], str) or not MAP_ID.fullmatch(ident['map_id']) or
                not isinstance(ident['area_id'], str) or not 0 <= count <= ident['candidate_tiles'] <= MAX_TOPO_TILES):
                raise ValueError('Invalid checkpoint')
            return {'state': 'saved', 'area_id': ident['area_id'], 'map_id': ident['map_id'],
                    'downloaded': count, 'candidate_tiles': ident['candidate_tiles']}
    except (OSError, sqlite3.Error, ValueError, TypeError, KeyError, IndexError):
        return {'state': 'unavailable'}


def discard_checkpoint(folder):
    # Caller owns the map lock and has checked that no worker is active.
    path = _checkpoint_path(folder)
    for suffix in ('', '-journal', '-wal', '-shm'):
        Path(str(path) + suffix).unlink(missing_ok=True)


def download_area(folder: Path, plan: dict, map_id: str, lock: threading.Lock,
                  progress=None, cancelled=lambda: False, fetch=fetch_tile, resume=False) -> dict:
    """Build an atomic, non-overwriting raster MBTiles with bounded public tiles."""
    if not isinstance(map_id, str) or not MAP_ID.fullmatch(map_id) or map_id.endswith('.'):
        raise TopoError('Use a safe new map filename, without .mbtiles')
    manifest = area_tile_manifest(plan)
    count = manifest['candidate_tile_slots']
    if count < 1 or count > MAX_TOPO_TILES:
        raise TopoError(f'Area has {count:,} candidate tiles; choose no more than {MAX_TOPO_TILES} (smaller bounds or fewer zoom levels)')
    if not lock.acquire(blocking=False):
        raise MapBusy('Another offline map operation is in progress')
    try:
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f'{map_id}.mbtiles'
        if target.exists() or target.is_symlink():
            raise MapExists('A map with that filename already exists; nothing was replaced')
        stage = _checkpoint_path(folder) if resume else folder / ('.openrf-usgs-topo-' + secrets.token_hex(12) + '.part')
        identity = _checkpoint_identity(manifest, map_id)
        existing = _stage_exists(stage) if resume else False
        expected = {(e['z'], x, (1 << e['z']) - 1 - y) for e in manifest['tile_ranges']
                    for x in range(e['x_min'], e['x_max'] + 1)
                    for y in range(e['y_min_xyz'], e['y_max_xyz'] + 1)}
        saved = set()
        published = False
        begin = time.monotonic()
        downloaded = 0
        total_bytes = 0
        missing = 0
        try:
            if not existing:
                fd = os.open(stage, os.O_WRONLY | os.O_EXCL | os.O_CREAT, 0o600)
                os.close(fd)
            with closing(sqlite3.connect(stage)) as db, db:
                db.execute('PRAGMA trusted_schema=OFF')
                if resume:
                    db.execute(f'PRAGMA max_page_count={MAX_STAGE_BYTES // db.execute("PRAGMA page_size").fetchone()[0]}')
                if existing:
                    row = db.execute("SELECT value FROM metadata WHERE name='openrf_checkpoint'").fetchone()
                    if not row or json.loads(row[0]) != identity:
                        raise TopoError('Saved checkpoint belongs to a different area or filename; resume it or explicitly discard it')
                    for z, x, y, tile in db.execute('SELECT zoom_level,tile_column,tile_row,tile_data FROM tiles LIMIT 97'):
                        key = (z, x, y)
                        if (key not in expected or key in saved or not isinstance(tile, bytes) or
                            not 0 < len(tile) <= MAX_TILE_BYTES or not _image_matches_format(tile, 'mixed')):
                            raise TopoError('Invalid checkpoint tile; discard checkpoint before retrying')
                        saved.add(key)
                        total_bytes += len(tile)
                        if total_bytes > MAX_TOPO_BYTES:
                            raise TopoError('Saved checkpoint exceeds tile payload limit')
                    downloaded = len(saved)
                    if progress:
                        progress(downloaded, 0, count)
                else:
                    db.execute('CREATE TABLE metadata (name TEXT, value TEXT)')
                    db.execute('CREATE TABLE tiles (zoom_level INTEGER, tile_column INTEGER, tile_row INTEGER, tile_data BLOB)')
                    db.execute('CREATE UNIQUE INDEX tile_index ON tiles (zoom_level, tile_column, tile_row)')
                    if resume:
                        db.execute('INSERT INTO metadata VALUES (?,?)', ('openrf_checkpoint', json.dumps(identity)))
                        db.commit()
                for entry in manifest['tile_ranges']:
                    z = entry['z']
                    for x in range(entry['x_min'], entry['x_max'] + 1):
                        for y in range(entry['y_min_xyz'], entry['y_max_xyz'] + 1):
                            if cancelled():
                                raise TopoError('Download cancelled; no package installed')
                            if (z, x, (1 << z) - 1 - y) in saved:
                                continue
                            if time.monotonic() - begin > MAX_JOB_SECONDS:
                                raise TopoError('Download timed out after 150 seconds; try a smaller area')
                            try:
                                tile = fetch(z, x, y)
                            except (HTTPError, URLError, OSError, TimeoutError, TopoError) as exc:
                                # One missing cache tile must not hide other downloaded coverage.
                                missing += 1
                                if progress:
                                    progress(downloaded, missing, count)
                                continue
                            if not isinstance(tile, bytes) or not 0 < len(tile) <= MAX_TILE_BYTES or not _image_matches_format(tile, 'mixed'):
                                raise TopoError('Received invalid raster image; no package installed')
                            total_bytes += len(tile)
                            if total_bytes > MAX_TOPO_BYTES:
                                raise TopoError('Offline package exceeds 64 MiB; select a smaller region')
                            db.execute('INSERT INTO tiles VALUES (?,?,?,?)', (z, x, (1 << z) - 1 - y, tile))
                            if resume:
                                db.commit()
                            downloaded += 1
                            if progress:
                                progress(downloaded, missing, count)
                if resume and missing:
                    raise TopoError('Some tiles were unavailable; checkpoint retained. Retry the same area and filename to fetch missing tiles.')
                if downloaded == 0:
                    raise TopoError('USGS returned no usable topographic tiles; no package installed')
                metadata = {
                    'name': 'USGS Topographic · ' + plan['name'], 'type': 'baselayer',
                    'format': 'mixed', 'minzoom': str(manifest['minzoom']),
                    'maxzoom': str(manifest['maxzoom']),
                    'bounds': ','.join(str(v) for v in manifest['bounds_wgs84']),
                    'attribution': ATTRIBUTION, 'openrf_area_id': plan['id'],
                    'openrf_source': 'USGSTopo (user-initiated, online preparation)',
                }
                if resume:
                    db.execute("DELETE FROM metadata WHERE name != 'openrf_checkpoint'")
                db.executemany('INSERT INTO metadata VALUES (?,?)', metadata.items())
                db.commit()
            _inspect_map(stage, map_id)
            if cancelled():
                raise TopoError('Download cancelled; no package installed')
            try:
                os.link(stage, target)
                published = True
            except FileExistsError as exc:
                raise MapExists('Map filename was occupied during download; existing file preserved') from exc
            return {'map': _inspect_map(target, map_id), 'tiles_downloaded': downloaded,
                    'tiles_missing': missing, 'candidate_tiles': count,
                    'complete': missing == 0, 'source': 'USGS Topographic'}
        finally:
            if not resume or published:
                stage.unlink(missing_ok=True)
    finally:
        lock.release()


class TopographicJobs:
    """One bounded job; one durable private checkpoint, no automatic network resume."""
    def __init__(self, folder: Path, map_lock: threading.Lock):
        self.folder = folder
        self.map_lock = map_lock
        self.guard = threading.Lock()
        self.cancel_event = threading.Event()
        self.job = {'state': 'idle'}
        self.thread = None
        self.closed = False

    def status(self) -> dict:
        with self.guard:
            result = deepcopy(self.job)
            if result.get("state") != "running":
                result["checkpoint"] = checkpoint_status(self.folder)
            return result

    def start(self, area_id: str, map_id: str, confirmed: bool):
        if confirmed is not True:
            raise TopoError('Confirm an online USGS download to the selected private map area')
        plan = get_area(self.folder, area_id)
        candidate = area_tile_manifest(plan)['candidate_tile_slots']
        if candidate < 1 or candidate > MAX_TOPO_TILES:
            raise TopoError(f'Area needs {candidate:,} tiles; prepare a smaller saved area (maximum {MAX_TOPO_TILES})')
        if not isinstance(map_id, str) or not MAP_ID.fullmatch(map_id) or map_id.endswith('.'):
            raise TopoError('Invalid output map filename')
        if (self.folder / f'{map_id}.mbtiles').exists():
            raise MapExists('That map name already exists')
        with self.guard:
            if self.closed:
                raise TopoError('Map download manager is shutting down')
            if self.job.get('state') == 'running' or (self.thread and self.thread.is_alive()):
                raise MapBusy('A topographic download is already running')
            self.cancel_event = threading.Event()
            self.job = {'state': 'running', 'area_id': area_id, 'map_id': map_id,
                        'downloaded': 0, 'missing': 0, 'candidate_tiles': candidate}
            event = self.cancel_event
            def run():
                try:
                    def progress(done, missing, total):
                        with self.guard:
                            self.job.update(downloaded=done, missing=missing, candidate_tiles=total)
                    result = download_area(self.folder, plan, map_id, self.map_lock,
                                           progress=progress, cancelled=event.is_set, resume=True)
                    with self.guard:
                        self.job.update(state='complete', result=result)
                except Exception as exc:
                    with self.guard:
                        self.job.update(state='cancelled' if event.is_set() else 'failed',
                                        error=str(exc)[:200])
            try:
                self.thread = threading.Thread(target=run, name='OpenRF-topographic-download', daemon=True)
                self.thread.start()
            except Exception as exc:
                self.thread = None
                self.job.update(state='failed', error='Unable to start map download worker')
                raise TopoError('Unable to start map download worker') from exc
        return self.status()

    def cancel(self):
        with self.guard:
            self.cancel_event.set()
        return self.status()

    def discard(self):
        with self.guard:
            if self.closed or (self.thread and self.thread.is_alive()):
                raise MapBusy('Stop the download before discarding its checkpoint')
            if not self.map_lock.acquire(blocking=False):
                raise MapBusy('Another offline map operation is in progress')
            try:
                discard_checkpoint(self.folder)
                self.job = {'state': 'idle'}
            finally:
                self.map_lock.release()
        return self.status()

    def close(self, timeout=1.0):
        """Request cancellation, then wait outside the guard; report actual exit."""
        with self.guard:
            self.closed = True
            self.cancel_event.set()
            worker = self.thread
        if worker is not None and worker is not threading.current_thread():
            worker.join(timeout=timeout)
        return worker is None or not worker.is_alive()
