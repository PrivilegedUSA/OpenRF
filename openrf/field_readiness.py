"""Private, explicit local field-preparation inventory, not certification."""
from datetime import datetime, timezone
import sqlite3

from . import device_survival, map_areas, map_intelligence_status, offline_maps, terrain_hgt, vector_maps
from .area_readiness import _routing_status

_EXPECTED = (OSError, ValueError, sqlite3.Error, KeyError, TypeError,
             AttributeError, OverflowError, RecursionError)


def _row(key, label, state, detail):
    return dict(id=key, label=label, state=state, detail=detail)


def _check(key, label, read):
    try:
        state, detail = read()
        return _row(key, label, state, detail)
    except _EXPECTED:
        return _row(key, label, 'unknown', 'Local inventory unavailable. Check the corresponding workspace separately.')


def snapshot(server):
    """Reuse local readers; discard private paths, identifiers, bounds and content.

    Independent snapshots may change during collection. Only the existing strict
    loopback routing status probe performs HTTP; no GPS, scans or downloads.
    """
    def routing():
        if _routing_status().get('reachable') is True:
            return 'reported', 'Local Valhalla responds. Actual road graph coverage and the intended route remain unverified.'
        return 'attention', 'Local Valhalla is unavailable. Check the local router before relying on offline directions.'

    def vector():
        data = vector_maps.status()
        if data.get('ready') is True and data.get('fonts_ready') is True:
            return 'reported', 'Local vector archive and basic fonts reported. Coverage and all required glyphs are not verified.'
        return 'attention', 'Complete local vector archive and basic fonts not reported; check Map offline tools.'

    def raster():
        count = len(offline_maps.available_maps(server.map_directory))
        return ('reported' if count else 'attention',
                f'{count} recognized local raster package(s). Missing or damaged packages may be omitted; tile integrity and coverage not verified.')

    def areas():
        count = len(map_areas.list_areas(server.map_directory))
        return ('reported' if count else 'attention',
                f'{count} saved area plan(s). Plans do not establish installed coverage. Use Offline Area Manager to check a selected area and verify tiles.')

    def terrain():
        count = len(terrain_hgt.list_tiles(server.terrain_directory))
        return ('reported' if count else 'unknown',
                f'{count} recognized HGT file(s) in the bounded inventory. Optional terrain; samples, datum, voids and coverage not verified.')

    def references():
        rows = map_intelligence_status.inventory(server.map_directory)['rows']
        if len(rows) != len(map_intelligence_status.LAYERS):
            raise ValueError('Incomplete inventory')
        states = ('saved', 'saved_empty', 'missing', 'unavailable')
        if any(r['state'] not in states for r in rows):
            raise ValueError('Unrecognized inventory')
        counts = {s: sum(r['state'] == s for r in rows) for s in states}
        stale = sum(r['state'] in ('saved', 'saved_empty') and r.get('freshness') == 'stale' for r in rows)
        undated = sum(r['state'] in ('saved', 'saved_empty') and r.get('freshness') == 'unknown' for r in rows)
        attention = counts['missing'] or counts['unavailable'] or stale or undated
        return ('attention' if attention else 'reported',
                f"{counts['saved']} saved, {counts['saved_empty']} saved-empty, {counts['missing']} missing, {counts['unavailable']} unavailable; {stale} stale, {undated} unknown freshness. Local reference snapshots, not live hazards or geographic coverage.")

    def library():
        if server.survival_library is None:
            return 'unknown', 'Survival Library index unavailable.'
        data = server.survival_library.status()
        state = data.get('storage')
        notes = {'not_configured': 'Library storage not configured.', 'directory_changed': 'Configured library directory identity changed; review the storage configuration.', 'unavailable': 'Configured library storage unavailable.'}
        if state == 'available':
            reader = 'Kiwix executable reported' if data.get('kiwix_serve') else 'Kiwix executable not reported'
            return 'reported', f'Configured library storage accessible; {reader}. No document, ZIM, model or reader operation tested.'
        return ('attention', notes[state]) if state in notes else ('unknown', 'Library storage status unknown.')

    def storage():
        data = device_survival.storage_status(server.repository.path)['storage']
        free, total = data.get('free_bytes'), data.get('total_bytes')
        if data.get('state') != 'OS_REPORTED' or type(free) is not int or type(total) is not int or not 0 <= free <= total or total == 0:
            return 'unknown', 'Usable Linux filesystem capacity not reported.'
        low = free < 1024**3 or free / total < .1
        return ('attention' if low else 'reported', f'{free / 1024**3:.1f} GiB free of {total / 1024**3:.1f} GiB on the main data filesystem. ' + ('Low space. ' if low else '') + 'External drive capacity and backup destination not verified.')

    def battery():
        batteries = device_survival.power_status()['battery']['batteries']
        value = batteries[0].get('capacity_percent') if len(batteries) == 1 else None
        if type(value) is not int or not 0 <= value <= 100:
            return 'unknown', 'No single valid Linux battery percentage reported. WSL may omit the gauge; UPS support is unverified.'
        return ('attention' if value <= 20 else 'reported', f'{value}% reported by Linux. Runtime, charging and safe shutdown unverified.')

    def checklist():
        checks = server.emergency_store.preflight()
        keys = set(device_survival.PREFLIGHT)
        if len(checks) != len(keys) or {c['key'] for c in checks} != keys or any(type(c['confirmed']) is not bool for c in checks):
            raise ValueError('Incomplete checklist')
        count = sum(c['confirmed'] for c in checks)
        return 'unknown', f'{count} of {len(keys)} Emergency checklist items previously confirmed. Historical manual attestations only; recheck for this trip in Emergency.'

    sources = [('routing', 'Road routing', routing), ('vector', 'Offline vector map', vector),
               ('raster', 'Offline raster maps', raster), ('areas', 'Saved area plans', areas),
               ('terrain', 'Terrain elevation', terrain), ('references', 'Reference snapshots', references),
               ('library', 'Survival Library', library), ('storage', 'Storage', storage),
               ('battery', 'Battery', battery), ('checklist', 'Emergency checklist', checklist)]
    rows = [_check(*source) for source in sources]
    rows += [_row('gps', 'GPS and route coverage', 'unknown', 'Not checked. Obtain an actual fix with consent and verify the intended route and access.'),
             _row('communications', 'Communications and emergency contacts', 'unknown', 'Not tested. Confirm actual authorized message exchange, delivery and fallback arrangements before departure.'),
             _row('backup', 'Backup and offline documents', 'unknown', 'Not tested. Open essential documents and verify a recent private backup; test recovery separately.'),
             _row('offline_test', 'Disconnected rehearsal', 'unknown', 'Not tested. Before travel, deliberately disconnect internet and test required local functions; preserve alternate navigation and emergency options.')]
    return dict(kind='OPENRF_FIELD_READINESS', schema_version=1,
                checked_at_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                read_only=True, external_requests=False, gps_fix_checked=False,
                hardware_verified=False, overall_readiness_verified=False, rows=rows)
