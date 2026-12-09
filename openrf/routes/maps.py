"""Existing maps HTTP handlers, extracted from the private API dispatcher."""
from ..request_errors import RequestValidationError
from functools import partial
import sqlite3
from ..router import Route
from ..map_areas import AreaError
from ..offline_maps import MapBusy
from ..offline_maps import MapExists
from ..topographic_download import TopoError
from ..trip_maps import TripMapError
from ..trip_maps import estimate_trip
from ..map_areas import list_areas
from ..map_areas import save_area
from urllib.parse import urlparse

def get_maps_areas(self, body, path):
    try:
        return self._json(200, {'areas': list_areas(self.server.map_directory),
            'source': 'user-planned-regions', 'downloads_enabled': False})
    except AreaError as exc:
        return self._error(409, str(exc))


def get_maps_topographic_status(self, body, path):
    if self.server.topo_jobs is None:
        return self._error(503, 'Optional service unavailable: topo_jobs', 'feature_unavailable')
    return self._json(200, {'download': self.server.topo_jobs.status()})


def get_maps_trips_status(self, body, path):
    if self.server.trip_map_jobs is None:
        return self._error(503, 'Optional service unavailable: trip_map_jobs', 'feature_unavailable')
    if urlparse(self.path).query:
        return self._error(400, 'Trip download status accepts no query parameters')
    return self._json(200, {'download': self.server.trip_map_jobs.status()})


def get_area_region_presets(self, body):
    from ..area_region_presets import region_catalog
    if urlparse(self.path).query:
        return self._error(400, 'Region presets accept no query parameters')
    return self._json(200, region_catalog())


def post_maps_areas(self, body, path):
    if set(body) - {'name', 'bounds', 'minzoom', 'maxzoom', 'preset_id'}:
        raise RequestValidationError('Unexpected map area fields')
    created = save_area(self.server.map_directory, body.get('name'), body.get('bounds'),
                        body.get('minzoom'), body.get('maxzoom'), self.server.map_lock,
                        preset_id=body.get('preset_id'))
    return self._json(201, {'area': created})


def post_maps_topographic_start(self, body, path):
    if self.server.topo_jobs is None:
        return self._error(503, 'Optional service unavailable: topo_jobs', 'feature_unavailable')
    if set(body) != {'area_id', 'map_id', 'confirm_network'}:
        raise RequestValidationError('Topographic download needs a saved area, safe output filename and explicit network confirmation')
    try:
        return self._json(202, {'download': self.server.topo_jobs.start(
            body['area_id'], body['map_id'], body['confirm_network'])})
    except (TopoError, AreaError, MapExists, MapBusy) as exc:
        return self._error(409, str(exc))


def post_maps_topographic_cancel(self, body, path):
    if self.server.topo_jobs is None:
        return self._error(503, 'Optional service unavailable: topo_jobs', 'feature_unavailable')
    if body == {'discard_checkpoint': True} and body['discard_checkpoint'] is True:
        try:
            return self._json(200, {'download': self.server.topo_jobs.discard()})
        except (MapBusy, OSError) as exc:
            return self._error(409, 'Unable to discard checkpoint while busy or storage is unavailable')
    if body:
        raise RequestValidationError('Cancellation accepts no fields; explicit discard requires discard_checkpoint=true')
    return self._json(200, {'download': self.server.topo_jobs.cancel()})


def post_maps_trips_estimate(self, body, path):
    if urlparse(self.path).query or set(body) != {'points','corridor_miles','minzoom','maxzoom','source'}:
        raise RequestValidationError('Trip map estimate accepts only route points, corridor, zoom range and source')
    return self._json(200, {'estimate': estimate_trip(**body)})


def post_maps_trips_start(self, body, path):
    if self.server.trip_map_jobs is None:
        return self._error(503, 'Optional service unavailable: trip_map_jobs', 'feature_unavailable')
    if urlparse(self.path).query or set(body) != {'points','corridor_miles','minzoom','maxzoom','source','preview_id','map_id','confirm_network'}:
        raise RequestValidationError('Trip download requires an unchanged preview, new filename and explicit USGS consent')
    try:
        return self._json(202, {'download': self.server.trip_map_jobs.start(body)})
    except (TripMapError, MapExists, MapBusy) as exc:
        return self._error(409, str(exc))


def post_maps_trips_cancel(self, body, path):
    if self.server.trip_map_jobs is None:
        return self._error(503, 'Optional service unavailable: trip_map_jobs', 'feature_unavailable')
    if body or urlparse(self.path).query:
        raise RequestValidationError('Trip download cancellation accepts an empty JSON object only')
    return self._json(200, {'download': self.server.trip_map_jobs.cancel()})



def get_vector_streets(self, body):
    from urllib.parse import parse_qs
    from urllib.parse import urlparse
    from .. import vector_maps
    params=parse_qs(urlparse(self.path).query)
    if set(params)-{'q'} or len(params.get('q',[])) != 1:
        return self._error(400,'Supply a single street-name prefix')
    query=params['q'][0]
    if len(query)>140:
        return self._error(400,'Street-name prefix too long')
    return self._json(200,{'results':vector_maps.street_name_suggestions(query),
        'source':'OSM-derived regional offline road names',
        'geocoded':False,'house_numbers_verified':False,
        'coverage':'Amador/Calaveras prototype region; no precise address coordinates'})


def get_vector_status(self, body):
    from .. import vector_maps
    return self._json(200, vector_maps.status())


def get_vector_style(self, body):
    from urllib.parse import parse_qs
    from urllib.parse import urlparse
    from .. import vector_maps
    path = urlparse(self.path).path
    mode = parse_qs(urlparse(self.path).query).get('offline',['0'])
    if len(mode)!=1 or mode[0] not in ('0','1'):
        return self._error(400,'Unsupported map source')
    try:
        return self._json(200,vector_maps.style(path.rsplit('/',1)[-1][:-5], offline=mode[0]=='1'))
    except vector_maps.VectorStyleUnavailable as exc:
        return self._error(503,str(exc))


def get_vector_tile(self, body, route_match):
    import re
    import sqlite3
    from .. import vector_maps
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    m=re.fullmatch(r'/api/vector/tiles/(\d{1,2})/(\d{1,8})/(\d{1,8})\.pbf',path)
    if not m:return self._error(404,'Unknown vector tile')
    try:
        raw, compressed=vector_maps.tile(*(int(i) for i in m.groups()))
        headers={'Content-Encoding':'gzip'} if compressed else {}
        return self._send(200,raw,'application/vnd.mapbox-vector-tile',headers,cache_control='private, max-age=120')
    except (vector_maps.VectorResourceUnavailable,OSError,sqlite3.Error):
        return self._error(404,'Vector tile unavailable outside regional coverage')


def get_vector_font(self, body, route_match):
    import re
    from urllib.parse import unquote
    from .. import vector_maps
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    m=re.fullmatch(r'/api/vector/fonts/([^/]+)/(\d{1,5})-(\d{1,5})\.pbf',path)
    if not m:return self._error(404,'Invalid font request')
    try:
        raw=vector_maps.font(unquote(m.group(1)),int(m.group(2)),int(m.group(3)))
        return self._send(200,raw,'application/x-protobuf',cache_control='private, max-age=86400')
    except (vector_maps.VectorResourceUnavailable,OSError):
        return self._error(404,'Local glyph range unavailable')


def get_area_geojson(self, body, route_match):
    from ..map_areas import AreaError
    from ..map_areas import area_geojson
    from ..map_areas import get_area
    import json
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    ident = path[len('/api/maps/areas/'):-len('.geojson')]
    try:
        plan = get_area(self.server.map_directory, ident)
        raw = json.dumps(area_geojson(plan), ensure_ascii=False, indent=2).encode('utf-8')
        return self._send(200, raw, 'application/geo+json; charset=utf-8',
                          {'Content-Disposition': 'attachment; filename="openrf-area-' + ident + '.geojson"'})
    except AreaError as exc:
        return self._error(404, str(exc))


def get_area_plan(self, body, route_match):
    from ..map_areas import AreaError
    from ..map_areas import area_tile_manifest
    from ..map_areas import get_area
    import json
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    ident = path[len('/api/maps/areas/'):-len('.plan.json')]
    try:
        plan = get_area(self.server.map_directory, ident)
        raw = json.dumps(area_tile_manifest(plan), ensure_ascii=False, indent=2).encode('utf-8')
        return self._send(200, raw, 'application/json; charset=utf-8',
                          {'Content-Disposition': 'attachment; filename="openrf-tile-plan-' + ident + '.json"'})
    except AreaError as exc:
        return self._error(404, str(exc))


def get_maps_inventory(self, body):
    from ..offline_maps import MAX_IMPORT_BYTES
    from ..offline_maps import available_maps
    return self._json(200, {'maps': available_maps(self.server.map_directory),
                            'storage': 'local-raster-mbtiles',
                            'downloads_enabled': self.server.topo_jobs is not None or self.server.trip_map_jobs is not None,
                            'imports_enabled': True, 'max_import_bytes': MAX_IMPORT_BYTES,
                            'topographic_download': 'explicit-bounded-usgs-region-only' if self.server.topo_jobs is not None else 'unavailable',
                            'trip_download_enabled': self.server.trip_map_jobs is not None})


def get_area_manager(self, body):
    from urllib.parse import parse_qs
    from ..offline_area_manager import area_pack_report, checked_area_manifest
    from ..offline_maps import MAP_ID
    from ..raster_verification import verify_raster_area
    try:
        query = parse_qs(urlparse(self.path).query, strict_parsing=True, keep_blank_values=True, max_num_fields=2)
        if set(query) not in ({'area_id'}, {'area_id', 'map_id'}, {'area_id', 'readiness'}) or any(len(v) != 1 or not v[0] for v in query.values()):
            raise ValueError('Expected one area_id and optional map_id')
        if 'readiness' in query and query['readiness'] != ['1']:
            raise ValueError('Invalid readiness option')
        map_id = query.get('map_id', [None])[0]
        if map_id is not None and (not MAP_ID.fullmatch(map_id) or map_id.endswith('.')):
            raise ValueError('Invalid map identifier')
    except ValueError:
        return self._error(400, 'Provide one saved area_id and optional map_id or readiness=1')
    try:
        if 'readiness' in query:
            from ..area_readiness import area_readiness
            return self._json(200, area_readiness(self.server.map_directory, self.server.terrain_directory, query['area_id'][0]))
        if map_id is None:
            return self._json(200, area_pack_report(self.server.map_directory, query['area_id'][0]))
        if not self.server.map_lock.acquire(blocking=False):
            return self._error(409, 'Another map operation is in progress')
        try:
            area = checked_area_manifest(self.server.map_directory, query['area_id'][0])
            report = verify_raster_area(self.server.map_directory, area, map_id)
        finally:
            self.server.map_lock.release()
        return self._json(200, report)
    except AreaError as exc:
        return self._error(409, str(exc))


def get_maps_catalog(self, body):
    from ..map_areas import AreaError
    from ..offline_maps import available_maps
    from ..map_areas import list_areas
    from urllib.parse import urlparse
    if urlparse(self.path).query:
        return self._error(400, 'Offline map catalog accepts no query options')
    try:
        maps = available_maps(self.server.map_directory)
        areas = list_areas(self.server.map_directory)
    except AreaError as exc:
        return self._error(409, str(exc))
    return self._json(200, {'maps': maps, 'area_plans': areas,
        'package_count': len(maps), 'total_bytes': sum(item['size_bytes'] for item in maps),
        'local_only': True, 'read_only': True, 'bounds_verified': False,
        'routing_graph_included': False,
        'notice': 'Bounds and sources are package-declared. An installed raster does not verify continuous route tiles, trail access, Valhalla graph coverage, or GNSS.'})


def get_terrain_tiles(self, body):
    from ..terrain_hgt import list_tiles as list_terrain_tiles
    return self._json(200,{'tiles':list_terrain_tiles(self.server.terrain_directory),
                           'format':'SRTM-compatible-HGT','local_only':True})


def get_raster_tile(self, body, route_match):
    from ..offline_maps import MapNotFound
    from ..offline_maps import TileMissing
    import logging
    from ..offline_maps import tile_bytes
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    pieces = path.split('/')
    if len(pieces) != 8 or pieces[:3] != ['', 'api', 'maps'] or pieces[4] != 'tiles':
        return self._error(404, 'Not found')
    try:
        zoom, x = int(pieces[5]), int(pieces[6])
        if not pieces[7].endswith('.png'):
            return self._error(404, 'Not found')
        y = int(pieces[7][:-4])
        raw, mime = tile_bytes(self.server.map_directory, pieces[3], zoom, x, y)
        return self._send(200, raw, mime, cache_control='no-store')
    except (MapNotFound, TileMissing, ValueError, OSError):
        return self._error(404, 'Tile unavailable in local offline package')
    except sqlite3.Error:
        logging.warning('Local map database unavailable')
        return self._error(404, 'Tile unavailable in local offline package')


def post_terrain_import(self, body):
    from ..terrain_hgt import SIZES as HGT_SIZES
    from ..terrain_hgt import TerrainError
    from ..terrain_hgt import install as import_terrain_hgt
    from urllib.parse import unquote
    if self.headers.get('Content-Type','').lower().split(';')[0]!='application/octet-stream':
        return self._error(415,'Select a local .hgt terrain file')
    try:declared=int(self.headers.get('Content-Length','0'))
    except ValueError:return self._error(400,'Invalid HGT upload length')
    if declared not in HGT_SIZES:
        self.close_connection=True
        return self._error(413,'Only raw 1201×1201 or 3601×3601 SRTM-compatible HGT files are accepted')
    try:
        installed=import_terrain_hgt(self.server.terrain_directory,
            self.headers.get('X-OpenRF-Terrain-Name',''),
            unquote(self.headers.get('X-OpenRF-Terrain-Source','')),
            self.rfile,declared,self.server.terrain_lock)
        return self._json(201,installed)
    except TerrainError as exc:
        self.close_connection=True
        return self._error(400,str(exc))
    except OSError:
        self.close_connection=True
        return self._error(503, 'Local terrain upload or storage unavailable')


def post_xyz_import(self, body, route_match):
    from ..map_areas import AreaError
    from ..tile_archive import MAX_ZIP_BYTES
    from ..offline_maps import MapBusy
    from ..offline_maps import MapExists
    from ..tile_archive import TileArchiveError
    from ..tile_archive import import_xyz_zip
    from urllib.parse import unquote
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    # Locally selected raster tile ZIP only. Never fetch provider URLs,
    # download tiles, or accept arbitrary target paths from the client.
    area_id = path[len('/api/maps/areas/'):-len('/import-xyz')]
    if self.headers.get('Content-Type', '').lower().split(';')[0] not in ('application/zip', 'application/octet-stream'):
        return self._error(415, 'Select a local .zip raster tile archive')
    try:
        declared = int(self.headers.get('Content-Length', '0'))
    except ValueError:
        return self._error(400, 'Invalid ZIP size')
    if not 100 <= declared <= MAX_ZIP_BYTES:
        self.close_connection = True
        return self._error(413, 'ZIP size must be 100 bytes–512 MiB')
    try:
        result = import_xyz_zip(self.server.map_directory, area_id,
            self.headers.get('X-OpenRF-Map-Id', ''), self.rfile, declared,
            unquote(self.headers.get('X-OpenRF-Attribution', '')),
            unquote(self.headers.get('X-OpenRF-Source-Name', '')),
            self.headers.get('X-OpenRF-Tile-Scheme', 'xyz').lower(),
            self.headers.get('X-OpenRF-Rights-Confirmed', '') == 'true',
            self.server.map_lock)
        return self._json(201, result)
    except (MapBusy, MapExists) as exc:
        self.close_connection = True
        return self._error(409, str(exc))
    except (AreaError, TileArchiveError, RequestValidationError) as exc:
        self.close_connection = True
        return self._error(400, str(exc))
    except OSError:
        self.close_connection = True
        return self._error(503, 'Local ZIP upload or storage unavailable')


def post_map_import(self, body):
    from ..offline_maps import MAX_IMPORT_BYTES
    from ..offline_maps import MapBusy
    from ..offline_maps import MapExists
    from ..offline_maps import MapNotFound
    from ..offline_maps import import_map
    # A browser-selected file only. Never fetch a remote URL, traverse
    # arbitrary local filesystem paths, or decode the whole file in RAM.
    if self.headers.get('Content-Type', '').lower().split(';')[0] != 'application/octet-stream':
        return self._error(415, 'Select a local .mbtiles file for upload')
    try:
        declared = int(self.headers.get('Content-Length', '0'))
    except ValueError:
        return self._error(400, 'Invalid upload size')
    if not 100 <= declared <= MAX_IMPORT_BYTES:
        self.close_connection = True
        return self._error(413, 'Upload must be between 100 bytes and 1 GiB')
    map_id = self.headers.get('X-OpenRF-Map-Id', '')
    try:
        area_headers = self.headers.get_all('X-OpenRF-Update-Area') or []
        previous_headers = self.headers.get_all('X-OpenRF-Previous-Map') or []
        if area_headers or previous_headers:
            from ..regional_raster_update import import_regional_update
            if (len(area_headers) != 1 or len(previous_headers) != 1 or
                    not area_headers[0] or not previous_headers[0] or urlparse(self.path).query):
                raise RequestValidationError('Regional update requires one saved area and one previous map')
            updated = import_regional_update(self.server.map_directory, area_headers[0],
                previous_headers[0], map_id, self.rfile, declared, self.server.map_lock)
            return self._json(201, updated)
        installed = import_map(self.server.map_directory, map_id,
                               self.rfile, declared, self.server.map_lock)
        return self._json(201, {'map': installed})
    except MapExists as exc:
        self.close_connection = True
        return self._error(409, str(exc))
    except MapBusy as exc:
        self.close_connection = True
        return self._error(409, str(exc))
    except (MapNotFound, RequestValidationError, AreaError) as exc:
        self.close_connection = True
        return self._error(400, str(exc))
    except OSError:
        self.close_connection = True
        return self._error(503, 'Local map upload or storage unavailable')


def post_area_build(self, body, route_match):
    from ..map_areas import build_subset
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    if set(body) - {'source_map_id', 'output_map_id', 'rights_confirmed'}:
        raise RequestValidationError('Unexpected map build fields; remote URLs are not supported')
    area_id = path[len('/api/maps/areas/'):-len('/build')]
    built = build_subset(self.server.map_directory, area_id,
        body.get('source_map_id'), body.get('output_map_id'),
        body.get('rights_confirmed'), self.server.map_lock)
    return self._json(201, built)

def get_map_intelligence(self, body):
    from ..map_intelligence import snapshot
    if urlparse(self.path).query:
        raise RequestValidationError('Reference directory accepts no query')
    try:
        return self._json(200, snapshot(self.server.map_directory))
    except (OSError, ValueError, KeyError, TypeError):
        return self._error(503, 'Local reference directory unavailable; original file preserved')


def post_map_intelligence(self, body):
    from ..map_intelligence import replace
    if urlparse(self.path).query:
        raise RequestValidationError('Reference import accepts no query')
    if not self.server.map_lock.acquire(blocking=False):
        return self._error(409, 'Map storage is busy; retry when the current operation finishes')
    try:
        result = replace(self.server.map_directory, body)
        return self._json(200, result)
    except OSError:
        return self._error(503, 'Local reference directory storage unavailable')
    finally:
        self.server.map_lock.release()


def get_hazard(self, body, layer):
    from ..map_hazards import snapshot
    if urlparse(self.path).query:
        raise RequestValidationError('Map snapshot accepts no query')
    try:
        return self._json(200, snapshot(self.server.map_directory, layer))
    except (OSError, ValueError, KeyError, TypeError, RecursionError, OverflowError):
        return self._error(503, 'Local map snapshot unavailable; original file preserved')


def post_hazard(self, body, layer):
    from ..map_hazards import replace
    if urlparse(self.path).query:
        raise RequestValidationError('Map snapshot import accepts no query')
    if not self.server.map_lock.acquire(blocking=False):
        return self._error(409, 'Map storage is busy')
    try:
        return self._json(200, replace(self.server.map_directory, layer, body))
    except OSError:
        return self._error(503, 'Local map snapshot storage unavailable')
    finally:
        self.server.map_lock.release()


def get_intelligence_status(self, body):
    from ..map_intelligence_status import inventory
    if urlparse(self.path).query:
        raise RequestValidationError('Map inventory accepts no query')
    return self._json(200, inventory(self.server.map_directory))


ROUTES = (
    Route('GET', '/api/maps/intelligence/status', get_intelligence_status),
    Route('GET', '/api/maps/intelligence/elevation-points', partial(get_hazard, layer='elevation-points')),
    Route('POST', '/api/maps/intelligence/elevation-points/import', partial(post_hazard, layer='elevation-points'), requires_object=True),
    Route('GET', '/api/maps/intelligence/hiking-trails', partial(get_hazard, layer='hiking-trails')),
    Route('POST', '/api/maps/intelligence/hiking-trails/import', partial(post_hazard, layer='hiking-trails'), requires_object=True),
    Route('GET', '/api/maps/intelligence/emergency-shelters', partial(get_hazard, layer='emergency-shelters')),
    Route('POST', '/api/maps/intelligence/emergency-shelters/import', partial(post_hazard, layer='emergency-shelters'), requires_object=True),
    Route('GET', '/api/maps/intelligence/hospitals', partial(get_hazard, layer='hospitals')),
    Route('POST', '/api/maps/intelligence/hospitals/import', partial(post_hazard, layer='hospitals'), requires_object=True),
    Route('GET', '/api/maps/intelligence/road-closures', partial(get_hazard, layer='road-closures')),
    Route('POST', '/api/maps/intelligence/road-closures/import', partial(post_hazard, layer='road-closures'), requires_object=True),
    Route('GET', '/api/maps/intelligence/water-sources', partial(get_hazard, layer='water-sources')),
    Route('POST', '/api/maps/intelligence/water-sources/import', partial(post_hazard, layer='water-sources'), requires_object=True),
    Route('GET', '/api/maps/intelligence/public-lands', partial(get_hazard, layer='public-lands')),
    Route('POST', '/api/maps/intelligence/public-lands/import', partial(post_hazard, layer='public-lands'), requires_object=True),
    Route('GET', '/api/maps/intelligence/campgrounds', partial(get_hazard, layer='campgrounds')),
    Route('POST', '/api/maps/intelligence/campgrounds/import', partial(post_hazard, layer='campgrounds'), requires_object=True),
    Route('GET', '/api/maps/intelligence/earthquakes', partial(get_hazard, layer='earthquakes')),
    Route('POST', '/api/maps/intelligence/earthquakes/import', partial(post_hazard, layer='earthquakes'), requires_object=True),
    Route('GET', '/api/maps/intelligence/floods', partial(get_hazard, layer='floods')),
    Route('POST', '/api/maps/intelligence/floods/import', partial(post_hazard, layer='floods'), requires_object=True),
    Route('GET', '/api/maps/intelligence/wildfires', partial(get_hazard, layer='wildfires')),
    Route('POST', '/api/maps/intelligence/wildfires/import', partial(post_hazard, layer='wildfires'), requires_object=True),
    Route('GET', '/api/maps/intelligence/evacuation', partial(get_hazard, layer='evacuation')),
    Route('POST', '/api/maps/intelligence/evacuation/import', partial(post_hazard, layer='evacuation'), requires_object=True),

    Route('GET', '/api/maps/intelligence/repeaters', get_map_intelligence),
    Route('POST', '/api/maps/intelligence/repeaters/import', post_map_intelligence, requires_object=True),
    Route('GET', '/api/maps/areas', partial(get_maps_areas, path='/api/maps/areas')),
    Route('GET', '/api/maps/topographic/status', partial(get_maps_topographic_status, path='/api/maps/topographic/status')),
    Route('GET', '/api/maps/trips/status', partial(get_maps_trips_status, path='/api/maps/trips/status')),
    Route('POST', '/api/maps/areas', partial(post_maps_areas, path='/api/maps/areas'), requires_object=True),
    Route('POST', '/api/maps/topographic/start', partial(post_maps_topographic_start, path='/api/maps/topographic/start'), requires_object=True),
    Route('POST', '/api/maps/topographic/cancel', partial(post_maps_topographic_cancel, path='/api/maps/topographic/cancel'), requires_object=True),
    Route('POST', '/api/maps/trips/estimate', partial(post_maps_trips_estimate, path='/api/maps/trips/estimate'), requires_object=True),
    Route('POST', '/api/maps/trips/start', partial(post_maps_trips_start, path='/api/maps/trips/start'), requires_object=True),
    Route('POST', '/api/maps/trips/cancel', partial(post_maps_trips_cancel, path='/api/maps/trips/cancel'), requires_object=True),
    Route('GET', '/api/vector/streets', get_vector_streets),
    Route('GET', '/api/vector/status', get_vector_status),
    Route('GET', '/api/vector/styles/dark.json', get_vector_style),
    Route('GET', '/api/vector/styles/light.json', get_vector_style),
    Route('GET', '/api/vector/styles/satellite.json', get_vector_style),
    Route('GET', '/api/vector/styles/topographic.json', get_vector_style),
    Route('GET', '/api/vector/tiles/.*', get_vector_tile, pattern=True),
    Route('GET', '/api/vector/fonts/.*', get_vector_font, pattern=True),
    Route('GET', '/api/maps/areas/.*\\.geojson', get_area_geojson, pattern=True),
    Route('GET', '/api/maps/areas/.*\\.plan\\.json', get_area_plan, pattern=True),
    Route('GET', '/api/maps', get_maps_inventory),
    Route('GET', '/api/maps/catalog', get_maps_catalog),
    Route('GET', '/api/maps/area-manager', get_area_manager),
    Route('GET', '/api/maps/region-presets', get_area_region_presets),
    Route('GET', '/api/terrain/tiles', get_terrain_tiles),
    Route('GET', '/api/maps/(?:.*/)?tiles/.*', get_raster_tile, pattern=True),
    Route('POST', '/api/terrain/import', post_terrain_import, stage="early"),
    Route('POST', '/api/maps/areas/(?:.*/)?import-xyz', post_xyz_import, pattern=True, stage="early"),
    Route('POST', '/api/maps/import', post_map_import, stage="early"),
    Route('POST', '/api/maps/areas/(?:.*/)?build', post_area_build, pattern=True, requires_object=True),
)
