"""Private API domain routes. Dependencies are imported from their owning modules.
Only the HTTP entrypoints dispatch these handlers after request security gates.
"""
from ..router import Route

def terrain(self, body, route_match):
    from urllib.parse import urlparse
    from ..terrain_hgt import TerrainError
    from ..terrain_hgt import remove as remove_terrain_hgt
    path = urlparse(self.path).path
    try:return self._json(200,remove_terrain_hgt(self.server.terrain_directory,
                            path.rsplit('/',1)[-1],self.server.terrain_lock))
    except TerrainError as exc:return self._error(404,str(exc))


def outbox(self, body, route_match):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    ident=path.rsplit('/',1)[-1]
    if not ident.isascii() or not ident.isdecimal() or len(ident)>10:
        return self._error(400,'Invalid outbox ID')
    removed=self.server.emergency_store.delete_queued(int(ident))
    return self._json(200 if removed else 409,{'deleted':removed})


def teams(self, body, route_match):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    ident=path.rsplit('/',1)[-1]
    if not ident.isascii() or not ident.isdecimal() or len(ident)>10:
        return self._error(400,'Invalid team member ID')
    return self._json(200,{'deleted':self.server.emergency_store.delete_team_member(int(ident))})


def checkins(self, body, route_match):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    ident=path.rsplit('/',1)[-1]
    if not ident.isascii() or not ident.isdecimal() or len(ident)>10:
        return self._error(400,'Invalid check-in ID')
    return self._json(200,{'deleted':self.server.emergency_store.delete_checkin(int(ident))})


def library(self, body, route_match):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    ident = path.rsplit('/',1)[-1]
    if not ident.isascii() or not ident.isdecimal() or len(ident) > 10:
        return self._error(400,'Invalid reference ID')
    return self._json(200,{'deleted':self.server.emergency_store.delete_reference(int(ident))})


def records(self, body, route_match):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    ident = path.rsplit('/', 1)[-1]
    if not ident.isascii() or not ident.isdecimal() or len(ident) > 10:
        return self._error(400, 'Invalid emergency record ID')
    return self._json(200, {'deleted': self.server.emergency_store.delete(int(ident))})


def camera_catalog(self, body, route_match):
    from urllib.parse import urlparse
    from .. import camera_catalog
    path = urlparse(self.path).path
    ident=path.rsplit('/',1)[1]
    if not ident.isascii() or not ident.isdecimal() or len(ident)>10:
        return self._error(400,'Invalid camera ID')
    return self._json(200,{'deleted':camera_catalog.remove(self.repo,int(ident))})


def radio_memories(self, body, route_match):
    from urllib.parse import urlparse
    from .. import ham_operating
    path = urlparse(self.path).path
    ident = path.rsplit('/',1)[1]
    if not ident.isascii() or not ident.isdecimal() or len(ident)>9 or int(ident)<1:
        return self._error(400,'Invalid memory ID')
    return self._json(200, {'deleted': ham_operating.delete(self.repo,int(ident))})


def radio_profiles(self, body, route_match):
    from urllib.parse import urlparse
    from .. import chirp_channels
    path = urlparse(self.path).path
    ident=path.rsplit('/',1)[1]
    if not ident.isascii() or not ident.isdecimal() or len(ident)>10:
        return self._error(400,'Invalid radio profile ID')
    return self._json(200,{'deleted':chirp_channels.delete(self.repo,int(ident))})


def sdr_capture(self, body, route_match):
    if self.server.sdr_captures is None:
        return self._error(503, 'Optional service unavailable: sdr_captures', 'feature_unavailable')
    from urllib.parse import urlparse
    from ..sdr_capture import CaptureError
    path = urlparse(self.path).path
    try:
        self.server.sdr_captures.delete(path.rsplit('/', 1)[1])
        return self._json(200, {'deleted': True})
    except CaptureError as exc:
        return self._error(exc.status, str(exc), exc.code)


def map_area(self, body, route_match):
    from urllib.parse import urlparse
    from ..map_areas import AreaError
    from ..offline_maps import MapBusy
    from ..map_areas import remove_area
    path = urlparse(self.path).path
    try:
        area_id = path.rsplit('/', 1)[1]
        remove_area(self.server.map_directory, area_id, self.server.map_lock)
        return self._json(200, {'removed': True})
    except MapBusy as exc:
        return self._error(409, str(exc))
    except AreaError as exc:
        return self._error(404, str(exc))


def map_file(self, body, route_match):
    from urllib.parse import urlparse
    from ..offline_maps import MapBusy
    from ..offline_maps import MapNotFound
    from ..offline_maps import remove_map
    path = urlparse(self.path).path
    try:
        remove_map(self.server.map_directory, path.split('/')[3], self.server.map_lock)
        return self._json(200, {'removed': True})
    except MapBusy as exc:
        return self._error(409, str(exc))
    except MapNotFound:
        return self._error(404, 'Offline map not available')
    except OSError:
        return self._error(500, 'Could not remove local map file')


def destination(self, body, route_match):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    segment = path.rsplit('/', 1)[1]
    if not segment.isascii() or not segment.isdecimal() or len(segment) > 10:
        return self._error(400, 'Invalid destination ID')
    return self._json(200, {'deleted': self.repo.delete_destination(int(segment))})


def trail(self, body, route_match):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    ident=path.rsplit('/',1)[-1]
    if not ident.isascii() or not ident.isdecimal() or len(ident)>10:
        return self._error(400,'Invalid offline trail ID')
    return self._json(200,{'deleted':self.server.trail_store.delete(int(ident))})


def breadcrumb(self, body, route_match):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    ident=path.rsplit('/',1)[-1]
    if not ident.isascii() or not ident.isdecimal() or len(ident)>10:
        return self._error(400,'Invalid track ID')
    return self._json(200,{'deleted':self.server.breadcrumb_store.delete(int(ident))})


def waypoint(self, body, route_match):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    segment = path.rsplit('/', 1)[1]
    if not segment.isascii() or not segment.isdecimal() or len(segment) > 10:
        return self._error(400, 'Invalid waypoint ID')
    return self._json(200, {'deleted': self.repo.delete_waypoint(int(segment))})


def observation(self, body, route_match):
    path = route_match.string
    try:
        record_id = int(path.rsplit('/', 1)[1])
        return self._json(200, {'deleted': self.repo.delete_observation(record_id)})
    except ValueError:
        return self._error(400, 'Invalid observation ID')


ROUTES = (
    Route('DELETE', '/api/terrain/tiles/[^/]*', terrain, pattern=True),
    Route('DELETE', '/api/emergency/outbox/.*', outbox, pattern=True),
    Route('DELETE', '/api/emergency/teams/.*', teams, pattern=True),
    Route('DELETE', '/api/emergency/checkins/.*', checkins, pattern=True),
    Route('DELETE', '/api/emergency/library/.*', library, pattern=True),
    Route('DELETE', '/api/emergency/records/.*', records, pattern=True),
    Route('DELETE', '/api/cameras/[^/]*', camera_catalog, pattern=True),
    Route('DELETE', '/api/radio/operating/memories/[^/]*', radio_memories, pattern=True),
    Route('DELETE', '/api/radio/profiles/[^/]*', radio_profiles, pattern=True),
    Route('DELETE', '/api/sdr/captures/[^/]*', sdr_capture, pattern=True),
    Route('DELETE', '/api/maps/areas/[^/]*', map_area, pattern=True),
    Route('DELETE', '/api/maps/[^/]*', map_file, pattern=True),
    Route('DELETE', '/api/navigation/destinations/[^/]*', destination, pattern=True),
    Route('DELETE', '/api/navigation/trails/[^/]*', trail, pattern=True),
    Route('DELETE', '/api/navigation/breadcrumbs/[^/]*', breadcrumb, pattern=True),
    Route('DELETE', '/api/survey/waypoints/[^/]*', waypoint, pattern=True),
    Route('DELETE', '/api/observations/.*', observation, pattern=True),
)
