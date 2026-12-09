"""Selected-region preflight: local availability is not field readiness."""
from datetime import datetime, timezone
from math import ceil, floor
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler
import sqlite3

from . import vector_maps, terrain_hgt, map_intelligence_status, routing
from .offline_area_manager import area_pack_report


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _routing_status():
    # Never follow a local server's redirect or honor an external HTTP proxy.
    return routing.local_status(open_connection=build_opener(ProxyHandler({}), _NoRedirect()).open)


def terrain_inventory(area, tiles):
    """Count nominal 1-degree cells intersecting the rectangle's interior.

    This deliberately does not read elevation samples, voids or edge seams.
    Avoid enumerating every expected cell for large regions.
    """
    west, south, east, north = area['bounds_wgs84']
    x0, x1, y0, y1 = floor(west), ceil(east), floor(south), ceil(north)
    expected = (x1 - x0) * (y1 - y0)
    matching = {}
    for tile in tiles:
        match = terrain_hgt.NAME.fullmatch(tile['name'])
        if not match:
            continue
        lat = int(match[2]) * (1 if match[1] == 'N' else -1)
        lon = int(match[4]) * (1 if match[3] == 'E' else -1)
        if x0 <= lon < x1 and y0 <= lat < y1:
            matching[(lon, lat)] = tile
    present = len(matching)
    return {'state': 'nominal_cells_present' if present == expected else 'partial' if present else 'missing',
            'expected_cells': expected, 'present_cells': present, 'missing_cells': expected - present,
            'matching_tiles': list(matching.values()), 'samples_verified': False,
            'notice': 'Filename and supported file size only; interior cells, not boundary seams, voids or elevation accuracy.'}


def area_readiness(folder, terrain_folder, area_id):
    pack = area_pack_report(folder, area_id)
    area = pack['area']
    try:
        v = vector_maps.status()
        vector = {'state': 'assets_reported' if v.get('ready') and v.get('fonts_ready') else 'unavailable',
                  'archive_reported_ready': v.get('ready') is True, 'fonts_reported_ready': v.get('fonts_ready') is True,
                  'coverage_verified': False, 'notice': 'Local vector archive and basic font inventory only; selected-area coverage not checked.'}
    except (OSError, ValueError, sqlite3.Error):
        vector = {'state': 'unavailable', 'coverage_verified': False, 'notice': 'Local vector status unavailable.'}
    try:
        terrain = terrain_inventory(area, terrain_hgt.list_tiles(terrain_folder))
    except (OSError, ValueError):
        terrain = {'state': 'unavailable', 'samples_verified': False, 'notice': 'Local terrain inventory unavailable.'}
    try:
        route = {'state': 'reachable' if _routing_status().get('reachable') is True else 'unavailable',
                 'coverage_verified': False, 'notice': 'Loopback Valhalla status only; no route or graph coverage tested.'}
    except (OSError, ValueError):
        route = {'state': 'unavailable', 'coverage_verified': False, 'notice': 'Local routing status unavailable.'}
    try:
        refs = map_intelligence_status.inventory(folder)['rows']
    except (OSError, ValueError):
        refs = []
    return {'kind': 'OFFLINE_AREA_READINESS', 'schema_version': 1, 'area_id': area_id,
            'checked_at_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'raster': {'package_count': len(pack['raster_packages']), 'declared_match_count': pack['declared_match_count'],
                       'coverage_verified': False, 'integrity_verified': False},
            'vector': vector, 'routing': route, 'terrain': terrain,
            'reference_layers': refs, 'reference_coverage_verified': False,
            'storage_plan': pack['storage_plan'], 'gps_fix_checked': False,
            'overall_readiness_verified': False, 'read_only': True, 'external_requests': False,
            'notice': 'Independent local inventory snapshots, not a travel-safety decision or guarantee of offline operation. No provider requests; routing status probes loopback only. Verify raster tiles separately and refresh after changes.'}
