"""Phase 5A: local area pack planning, not an acquisition or coverage check."""
from datetime import datetime, timezone
from pathlib import Path
from shutil import disk_usage

from .map_areas import area_tile_manifest, get_area, AreaError, MAX_DERIVED_TILES
from .offline_maps import available_maps


def _relationship(area, package):
    bounds = package.get('bounds')
    if bounds is None:
        geography = 'unknown'
    else:
        w, s, e, n = area['bounds_wgs84']
        pw, ps, pe, pn = bounds
        if pw <= w and ps <= s and pe >= e and pn >= n:
            geography = 'contains'
        elif pw < e and pe > w and ps < n and pn > s:
            geography = 'overlap'
        else:
            geography = 'outside'
    lo, hi = area['minzoom'], area['maxzoom']
    low, high = package['minzoom'], package['maxzoom']
    zoom = ('unknown' if not package.get('zoom_range_declared') else
            'contains' if low <= lo and high >= hi else
            'overlap' if low <= hi and high >= lo else 'outside')
    return geography, zoom


# Illustrative planning inputs, not observed provider statistics or upper bounds.
RASTER_TILE_KIB = (16, 64, 256)
STORAGE_RESERVE_BYTES = 64 * 1024**2


def raster_storage_plan(folder: Path, slots: int) -> dict:
    """Estimate a new single raster package, with existing files left intact."""
    try:
        usage = disk_usage(folder)
        total, free = usage.total, usage.free
    except OSError:
        total = free = None
    scenarios = []
    for kib in RASTER_TILE_KIB:
        payload = slots * kib * 1024
        # Allow 25% illustrative package overhead and a separate 64 MiB reserve.
        estimated = (payload * 5 + 3) // 4
        required = estimated + STORAGE_RESERVE_BYTES
        scenarios.append({'assumed_tile_kib': kib, 'estimated_package_bytes': estimated,
                          'planning_required_bytes': required,
                          'space_status': 'unknown' if free is None else
                          'fits_estimate' if free >= required else 'below_estimate'})
    return {'scope': 'new_single_raster_package', 'candidate_tile_slots': slots,
            'filesystem': 'map_directory', 'total_bytes': total, 'free_bytes': free,
            'package_overhead_percent': 25, 'reserve_bytes': STORAGE_RESERVE_BYTES,
            'scenarios': scenarios, 'guaranteed_fit': False,
            'notice': 'Illustrative assumptions only; actual tile sizes, staging, filesystem limits and other datasets may require more space. Free space can change.'}


def checked_area_manifest(folder: Path, area_id: str) -> dict:
    """Revalidate persisted area bounds and work limits."""
    try:
        plan = get_area(folder, area_id)
        area = area_tile_manifest(plan)
        if area['candidate_tile_slots'] > MAX_DERIVED_TILES:
            raise AreaError('Saved area exceeds the candidate tile limit')
        if not isinstance(area['title'], str) or not 1 <= len(area['title']) <= 80:
            raise AreaError('Invalid saved area name')
    except (OSError, AttributeError, KeyError, TypeError, ValueError, OverflowError) as exc:
        raise AreaError('Saved area is missing, invalid or unreadable') from exc
    return area


def area_pack_report(folder: Path, area_id: str) -> dict:
    """Compare declared metadata; explicit verification is a separate action."""
    area = checked_area_manifest(folder, area_id)
    rows = []
    for package in available_maps(folder):
        geography, zoom = _relationship(area, package)
        rows.append({**package, 'declared_geography': geography, 'declared_zoom': zoom,
                     'declared_match': geography == 'contains' and zoom == 'contains'})
    return {'schema_version': 1, 'kind': 'OFFLINE_AREA_PACK_PLAN',
            'checked_at_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'area': area, 'raster_packages': rows,
            'storage_plan': raster_storage_plan(folder, area['candidate_tile_slots']),
            'declared_match_count': sum(row['declared_match'] for row in rows),
            'read_only': True, 'external_requests': False,
            'tile_coverage_verified': False, 'integrity_verified': False,
            'regional_pack_created': False,
            'other_datasets': {'vector_basemap': 'not_checked', 'routing_graph': 'not_checked',
                               'terrain': 'not_checked', 'map_intelligence': 'not_checked'},
            'notice': 'Raster bounds and zooms are package-declared; a match does not verify tile completeness or integrity. Storage estimates are illustrative for one raster package; other datasets and downloads are separate checks.'}
