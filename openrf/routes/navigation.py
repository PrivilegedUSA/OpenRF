"""Existing navigation HTTP handlers, extracted from the private API dispatcher."""
from ..request_errors import RequestValidationError
from functools import partial
from ..router import Route
from ..route_elevation import ElevationError
from ..geocoding import configuration_status as geocoder_status
from ..geocoding import GeocoderError, save_maptiler_key
from ..route_elevation import profile as terrain_profile

def get_navigation_trails(self, body, path):
    return self._json(200,{'trails':self.server.trail_store.list(),
        'note':'User-imported offline GPX geometry only; never verified, live or safe to travel.'})


def get_navigation_breadcrumbs(self, body, path):
    return self._json(200,{'sessions':self.server.breadcrumb_store.sessions(),
        'note':'Opt-in browser position history; not live tracking or verified trail mapping.'})


def get_navigation_geocoding_status(self, body, path):
    return self._json(200, geocoder_status())


def get_navigation_destinations(self, body, path):
    return self._json(200, {'destinations': self.repo.list_destinations(),
                             'routing_status': 'local_valhalla_opt_in',
                             'location_tracking': False})


def post_navigation_trails_import(self, body, path):
    return self._json(201,{'trail':self.server.trail_store.import_gpx(body),
        'note':'Sanitized user-supplied GPX coordinates stored separately and locally. Not a safe route.'})


def post_navigation_breadcrumbs(self, body, path):
    if set(body) not in ({'label'},{'label','travel_mode'}):
        raise RequestValidationError('Track start requires label and optional travel_mode only')
    return self._json(201,{'session':self.server.breadcrumb_store.start(body['label'],body.get('travel_mode','pedestrian')),
        'recording':'BROWSER_GEOLOCATION_ONLY','automatic_start':False})


def post_navigation_geocoding_config(self, body, path):
    if set(body) != {'maptiler_key'}:
        raise RequestValidationError('Only maptiler_key may be configured.')
    try:
        return self._json(200, save_maptiler_key(body['maptiler_key']))
    except GeocoderError as exc:
        return self._error(400, str(exc))


def post_navigation_elevation_profile(self, body, path):
    if set(body) != {'points', 'allow_online'}:
        raise RequestValidationError('Terrain profile requires only sampled route points and explicit online permission')
    try:
        data = terrain_profile(self.server.map_directory, body['points'],
                               body['allow_online'], self.server.elevation_lock,
                               terrain_folder=self.server.terrain_directory)
        return self._json(200, {'profile': data})
    except ElevationError as exc:
        return self._error(422, str(exc), 'terrain_elevation_unavailable')


def post_navigation_destinations(self, body, path):
    return self._json(201, {'destination': self.repo.add_destination(body)})



def get_trail(self, body, route_match):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    parts=path.split('/')
    if len(parts) not in (5,6) or not parts[4].isascii() or not parts[4].isdecimal() or len(parts[4])>10:
        return self._error(400,'Invalid offline trail ID')
    try:
        ident=int(parts[4])
        if len(parts)==5:
            return self._json(200,self.server.trail_store.get(ident))
        if len(parts)==6 and parts[5]=='geojson':
            return self._json(200,self.server.trail_store.geojson(ident))
    except RequestValidationError as exc:
        return self._error(404,str(exc))
    return self._error(404,'Unknown offline trail resource')


def get_breadcrumb(self, body, route_match):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    parts=path.split('/')
    if len(parts) not in (5,6) or not parts[4].isascii() or not parts[4].isdecimal() or len(parts[4])>10:
        return self._error(400,'Invalid track ID')
    try:
        ident=int(parts[4])
        if len(parts)==6 and parts[5]=='geojson':
            return self._json(200,self.server.breadcrumb_store.geojson(ident))
        if len(parts)==6 and parts[5]=='gpx':
            raw=self.server.breadcrumb_store.gpx(ident).encode('utf-8')
            return self._send(200,raw,'application/gpx+xml; charset=utf-8',
                {'Content-Disposition':f'attachment; filename="openrf-breadcrumb-{ident}.gpx"'})
        if len(parts)==5:
            return self._json(200,self.server.breadcrumb_store.geometry(ident))
    except RequestValidationError as exc:
        return self._error(404,str(exc))
    return self._error(404,'Unknown track resource')


def get_gnss(self, body):
    from ..gnss import read_local_gpsd
    from urllib.parse import urlparse
    # Read only during active navigation following OR an explicit
    # operator map-recenter, Field Toolkit or Field Journal tap. Never a background location service.
    # Consent and loopback-origin checks prevent casual prefetch reads.
    if self.headers.get('X-OpenRF-GNSS-Consent') not in ('navigation-follow', 'map-recenter', 'field-toolkit', 'field-journal') or not self._allowed_origin():
        return self._error(403, 'Local GNSS requires explicit location consent.')
    if urlparse(self.path).query:
        return self._error(400, 'GNSS polling does not accept query parameters.')
    report = read_local_gpsd()
    if self.headers.get('X-OpenRF-GNSS-Consent') == 'field-journal':
        from ..field_journal import gps_capture
        report = {**report, 'journal_capture': gps_capture(report, self.server.journal_capture_key)}
    return self._json(200, report)


def post_field_terrain(self, body):
    from math import isfinite
    from ..terrain_hgt import sample_point, tile_name
    if set(body) != {'latitude', 'longitude'}:
        raise RequestValidationError('Provide latitude and longitude only.')
    lat, lon = body['latitude'], body['longitude']
    if (type(lat) not in (int, float) or type(lon) not in (int, float)
            or not -90 <= lat <= 90 or not -180 <= lon <= 180
            or not isfinite(lat) or not isfinite(lon)):
        raise RequestValidationError('Coordinates must be finite decimal degrees within geographic bounds.')
    if not self.server.terrain_lock.acquire(blocking=False):
        return self._error(409, 'Another local terrain operation is in progress.')
    try:
        height = sample_point(self.server.terrain_directory, lon, lat)
    finally:
        self.server.terrain_lock.release()
    return self._json(200, {
        'status': 'local_terrain' if height is not None else 'unavailable',
        'elevation_m': height, 'tile': tile_name(lon, lat),
        'source': 'Operator-imported SRTM-compatible HGT terrain',
        'source_verified': False, 'saved': False, 'online': False,
    })


def post_radio_terrain_profile(self, body):
    from ..radio_propagation import (profile_request, terrain_profile, add_line_of_sight,
                                     coverage_request, coverage_report)
    coverage = coverage_request(body) if 'coverage' in body else None
    if coverage is None:
        distance, points, model = profile_request(body)
    if not self.server.terrain_lock.acquire(blocking=False):
        return self._error(409, 'Another local terrain operation is in progress.')
    try:
        if coverage is not None:
            return self._json(200, coverage_report(self.server.terrain_directory, *coverage))
        profile = terrain_profile(self.server.terrain_directory, distance, points)
        if model is not None:
            add_line_of_sight(profile, distance, model)
        return self._json(200, profile)
    finally:
        self.server.terrain_lock.release()


def get_routing_status(self, body):
    from ..routing import local_status
    return self._json(200, local_status())


def get_offline_readiness(self, body):
    from ..offline_maps import available_maps
    from ..routing import local_status
    from ..offline_navigation_readiness import readiness_report as offline_navigation_readiness_report
    from urllib.parse import urlparse
    from .. import vector_maps
    if urlparse(self.path).query:
        return self._error(400, 'Offline navigation preflight accepts no query parameters')
    return self._json(200, offline_navigation_readiness_report(
        route_status=local_status(), vector_status=vector_maps.status(),
        raster_maps=available_maps(self.server.map_directory)))


def get_geocode(self, body):
    from ..geocoding import GeocoderError
    from ..geocoding import GeocoderUnavailable
    from ..geocoding import search as address_search
    from urllib.parse import parse_qs
    from urllib.parse import urlparse
    params = parse_qs(urlparse(self.path).query)
    if set(params) - {'q', 'online', 'mode'} or len(params.get('q', [])) != 1 or \
       (('online' in params) and params.get('online') != ['1']) or \
       (('mode' in params) and (len(params['mode']) != 1 or params['mode'][0] not in ('final', 'auto'))) :
        return self._error(400, 'Provide one address search query.')
    if params.get('online') == ['1'] and self.headers.get('X-OpenRF-Address-Consent') != 'yes':
        return self._error(403, 'Online address search requires an explicit in-app opt-in request.')
    try:
        return self._json(200, address_search(params['q'][0], online_allowed=params.get('online') == ['1'],
                                             final=params.get('mode') == ['final'],
                                             autocomplete=params.get('mode') == ['auto']))
    except GeocoderUnavailable as exc:
        return self._error(503, str(exc), 'geocoder_unavailable')
    except GeocoderError as exc:
        return self._error(400, str(exc), 'geocoder_error')


def post_breadcrumb_action(self, body, route_match):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    parts=path.split('/')
    if len(parts)!=6 or not parts[4].isascii() or not parts[4].isdecimal() or len(parts[4])>10:
        raise RequestValidationError('Invalid track action')
    ident=int(parts[4])
    if parts[5]=='points':
        return self._json(201,self.server.breadcrumb_store.append(ident,body))
    if parts[5]=='stop':
        if body:
            raise RequestValidationError('Stop requires an empty object')
        return self._json(200,{'stopped':self.server.breadcrumb_store.stop(ident)})
    return self._error(404,'Unknown track action')


def post_route_coverage(self, body):
    from ..offline_maps import available_maps
    from ..routing import local_status
    from ..offline_navigation_readiness import route_coverage_report
    from ..offline_maps import tile_bytes
    from urllib.parse import urlparse
    from .. import vector_maps
    if urlparse(self.path).query:
        raise RequestValidationError('Offline route coverage accepts no query parameters')
    if set(body) != {'points'}:
        raise RequestValidationError('Only sampled route coordinates are accepted for offline coverage')
    return self._json(200, route_coverage_report(
        points=body['points'], route_status=local_status(),
        vector_status=vector_maps.status(),
        raster_maps=available_maps(self.server.map_directory),
        vector_probe=vector_maps.tile,
        raster_probe=lambda map_id, z, x, y: tile_bytes(
            self.server.map_directory, map_id, z, x, y)))


def post_route(self, body):
    from ..routing import RouteError
    from ..routing import RouteUnavailable
    from .. import camera_routes
    from ..routing import local_route
    if set(body) not in ({'locations'}, {'locations', 'options'}):
        raise RequestValidationError('Only route locations and optional routing preferences are allowed.')
    try:
        result = local_route(body['locations'], **({'options':body['options']} if 'options' in body else {}))
        return self._json(200, {'route': result, 'camera_report': camera_routes.route_cameras(self.repo, result)
                                if result.get('travel_mode')!='pedestrian' else None})
    except RouteUnavailable as exc:
        return self._error(503, str(exc), 'routing_unavailable')
    except RouteError as exc:
        return self._error(422, str(exc), 'routing_error')


def post_camera_comparison(self, body):
    from ..routing import RouteError
    from ..routing import RouteUnavailable
    from .. import camera_routes
    if not {'locations','types'} <= set(body) or set(body)-{'locations','types','options','mode'}:
        raise RequestValidationError('Only route locations, camera categories, priority mode and optional preferences are accepted.')
    try:
        extra={key:body[key] for key in ('options','mode') if key in body}
        data = camera_routes.compare(self.repo, body['locations'], body['types'], **extra)
        return self._json(200, data)
    except RouteUnavailable as exc:
        return self._error(503, str(exc), 'routing_unavailable')
    except RouteError as exc:
        return self._error(422, str(exc), 'routing_error')

ROUTES = (
    Route('GET', '/api/navigation/trails', partial(get_navigation_trails, path='/api/navigation/trails')),
    Route('GET', '/api/navigation/breadcrumbs', partial(get_navigation_breadcrumbs, path='/api/navigation/breadcrumbs')),
    Route('GET', '/api/navigation/geocoding/status', partial(get_navigation_geocoding_status, path='/api/navigation/geocoding/status')),
    Route('GET', '/api/navigation/destinations', partial(get_navigation_destinations, path='/api/navigation/destinations')),
    Route('POST', '/api/navigation/trails/import', partial(post_navigation_trails_import, path='/api/navigation/trails/import'), requires_object=True),
    Route('POST', '/api/navigation/breadcrumbs', partial(post_navigation_breadcrumbs, path='/api/navigation/breadcrumbs'), requires_object=True),
    Route('POST', '/api/navigation/geocoding/config', partial(post_navigation_geocoding_config, path='/api/navigation/geocoding/config'), requires_object=True),
    Route('POST', '/api/navigation/elevation-profile', partial(post_navigation_elevation_profile, path='/api/navigation/elevation-profile'), requires_object=True),
    Route('POST', '/api/navigation/destinations', partial(post_navigation_destinations, path='/api/navigation/destinations'), requires_object=True),
    Route('GET', '/api/navigation/trails/.*', get_trail, pattern=True),
    Route('GET', '/api/navigation/breadcrumbs/.*', get_breadcrumb, pattern=True),
    Route('GET', '/api/navigation/gnss', get_gnss),
    Route('POST', '/api/field-toolkit/terrain', post_field_terrain, requires_object=True),
    Route('POST', '/api/field-toolkit/radio-terrain-profile', post_radio_terrain_profile, requires_object=True),
    Route('GET', '/api/navigation/routing/status', get_routing_status),
    Route('GET', '/api/navigation/offline-readiness', get_offline_readiness),
    Route('GET', '/api/navigation/geocode', get_geocode),
    Route('POST', '/api/navigation/breadcrumbs/.*', post_breadcrumb_action, pattern=True, requires_object=True),
    Route('POST', '/api/navigation/route-coverage', post_route_coverage, requires_object=True),
    Route('POST', '/api/navigation/route', post_route, requires_object=True),
    Route('POST', '/api/navigation/camera-comparison', post_camera_comparison, requires_object=True),
)
