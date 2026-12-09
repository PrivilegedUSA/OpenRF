"""Bounded, local, read-only MBTiles structural and selected-area slot checks."""
from contextlib import closing
from datetime import datetime, timezone
from time import monotonic
import sqlite3

from .map_areas import MAX_DERIVED_TILES
from .offline_maps import (_connection, _map_path, _image_matches_format, _int_field,
                           MAX_TILE_BYTES, SUPPORTED_FORMATS, MapNotFound)

CHECK_SECONDS = 8
MAX_ROWS = 2 * MAX_DERIVED_TILES
MAX_DATABASE_BYTES = 1024**3


def verify_raster_area(folder, area, map_id, *, staged_path=None):
    """Check a single stable raster package; no checksum or image decoding claim."""
    total = area['candidate_tile_slots']
    result = {'kind': 'OFFLINE_RASTER_VERIFICATION', 'area_id': area['area_id'],
              'map_id': map_id, 'checked_at_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
              'candidate_tiles': total, 'database_check': 'not_checked',
              'coverage_status': 'not_checked', 'usable_tiles': None, 'missing_tiles': None,
              'invalid_tiles': None, 'duplicate_slots': None, 'zoom_excluded_tiles': None,
              'image_decoding_verified': False, 'provider_authenticity_verified': False,
              'external_requests': False, 'read_only': True,
              'notice': 'SQLite quick_check and selected slot image-header/size checks only; no full image decoding, checksum comparison, geographic accuracy or provider verification.'}
    deadline = monotonic() + CHECK_SECONDS
    def expired():
        return monotonic() >= deadline
    def fingerprint(path):
        stat = path.stat()
        return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns
    def sidecars(path):
        return any(path.with_name(path.name + suffix).exists() or path.with_name(path.name + suffix).is_symlink()
                   for suffix in ('-wal', '-journal'))
    try:
        path = staged_path if staged_path is not None else _map_path(folder, map_id)
        if path.is_symlink() or not path.is_file() or path.resolve().parent != folder.resolve():
            raise MapNotFound('Unsafe package path')
        before = fingerprint(path)
        if sidecars(path):
            result['reason'] = 'active_or_unrecovered_database'
            return result
        if before[2] > MAX_DATABASE_BYTES:
            result['reason'] = 'database_size_limit'
            return result
        if not 1 <= total <= MAX_DERIVED_TILES:
            result['reason'] = 'area_limit'
            return result
        with closing(_connection(path)) as db:
            db.set_progress_handler(lambda: int(expired()), 1000)
            db.execute('PRAGMA trusted_schema=OFF')
            db.execute('PRAGMA query_only=ON')
            if db.execute('PRAGMA quick_check(1)').fetchone() != ('ok',):
                result.update(database_check='failed', reason='sqlite_quick_check_failed')
                return result
            result['database_check'] = 'quick_check_passed'
            metadata = dict(db.execute('SELECT name, value FROM metadata WHERE name IN (\'format\',\'type\',\'minzoom\',\'maxzoom\') LIMIT 16'))
            fmt = str(metadata.get('format', '')).lower()
            lo, hi = _int_field(metadata, 'minzoom', 0), _int_field(metadata, 'maxzoom', 18)
            if fmt not in SUPPORTED_FORMATS or metadata.get('type', 'baselayer') not in ('baselayer', '') or lo > hi:
                result['reason'] = 'unsupported_raster_metadata'
                return result
            seen = {}
            rows = 0
            excluded = 0
            for span in area['tile_ranges']:
                z = span['z']; top = (1 << z) - 1
                if z < lo or z > hi:
                    excluded += span['candidate_tiles']
                    continue
                for x, y, kind, size, header in db.execute(
                    'SELECT tile_column,tile_row,typeof(tile_data),length(tile_data),substr(tile_data,1,12) '
                    'FROM tiles WHERE zoom_level=? AND tile_column BETWEEN ? AND ? AND tile_row BETWEEN ? AND ? LIMIT ?',
                    (z, span['x_min'], span['x_max'], top-span['y_max_xyz'], top-span['y_min_xyz'], MAX_ROWS+1-rows)):
                    rows += 1
                    if rows > MAX_ROWS or expired():
                        result['reason'] = 'work_limit'
                        return result
                    if type(x) is not int or type(y) is not int:
                        result['reason'] = 'invalid_coordinates'
                        return result
                    key = (z, x, y)
                    if key in seen:
                        seen[key] = 'duplicate'
                    else:
                        seen[key] = ('usable' if kind == 'blob' and isinstance(size, int) and 0 < size <= MAX_TILE_BYTES
                                     and isinstance(header, bytes) and _image_matches_format(header, fmt) else 'invalid')
            if expired() or sidecars(path) or fingerprint(staged_path if staged_path is not None else _map_path(folder, map_id)) != before:
                result.update(database_check='not_checked', reason='changed_or_timed_out')
                return result
            usable = sum(v == 'usable' for v in seen.values())
            invalid = sum(v == 'invalid' for v in seen.values())
            duplicate = sum(v == 'duplicate' for v in seen.values())
            missing = total - excluded - len(seen)
            result.update(usable_tiles=usable, invalid_tiles=invalid, duplicate_slots=duplicate,
                          missing_tiles=missing, zoom_excluded_tiles=excluded,
                          coverage_status='all_slots_header_checked' if usable == total else 'incomplete')
    except (sqlite3.Error, OSError, MapNotFound):
        result.update(database_check='not_checked' if expired() else 'unavailable',
                      reason='work_limit' if expired() else 'unreadable_database')
    return result
