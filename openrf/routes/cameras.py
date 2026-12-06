"""Existing cameras HTTP handlers, extracted from the private API dispatcher."""
from ..request_errors import RequestValidationError
from functools import partial
from ..router import Route
from .. import camera_catalog
from ..camera_jobs import CameraJobError
import json
import logging
from .. import national_alpr
from urllib.parse import parse_qs
from urllib.parse import urlparse

def get_cameras_import_status(self, body, path):
    if self.server.camera_import_manager is None:
        return self._error(503, 'Optional service unavailable: camera_import_manager', 'feature_unavailable')
    return self._json(200, self.server.camera_import_manager.status())


def get_cameras_traffic_snapshot(self, body, path):
    if self.server.national_traffic_manager is None:
        return self._error(503, 'Optional service unavailable: national_traffic_manager', 'feature_unavailable')
    return self._json(200, self.server.national_traffic_manager.status())


def get_cameras_snapshot(self, body, path):
    if self.server.national_alpr_manager is None:
        return self._error(503, 'Optional service unavailable: national_alpr_manager', 'feature_unavailable')
    return self._json(200, self.server.national_alpr_manager.status())


def get_cameras(self, body, path):
    params = parse_qs(urlparse(self.path).query)
    if set(params)-{'bounds','types'} or len(params.get('bounds',[]))!=1 or len(params.get('types',[]))>1:
        return self._error(400,'Provide map bounds [west,south,east,north].')
    try:
        bounds=json.loads(params['bounds'][0])
    except (json.JSONDecodeError, RecursionError):
        return self._error(400, 'Invalid map bounds JSON')
    types=params['types'][0].split(',') if 'types' in params else None
    return self._json(200,camera_catalog.list_sites(self.repo,bounds,types=types))


def post_cameras_nationwide_update(self, body, path):
    if self.server.national_alpr_manager is None:
        return self._error(503, 'Optional service unavailable: national_alpr_manager', 'feature_unavailable')
    if self.server.national_traffic_manager is None:
        return self._error(503, 'Optional service unavailable: national_traffic_manager', 'feature_unavailable')
    if body: raise RequestValidationError('Nationwide download accepts an empty JSON object only.')
    results={}
    for name,manager in [('alpr',self.server.national_alpr_manager),('traffic',self.server.national_traffic_manager)]:
        try: results[name]=manager.start()
        except national_alpr.SnapshotError:
            results[name]=manager.status()  # Existing job continues.
        except Exception as exc:
            logging.warning('OpenRF nationwide camera job failed (%s)', type(exc).__name__)
            results[name]={'error':'Camera update could not start','phase':'failed','running':False}
    return self._json(202,results)


def post_cameras_traffic_snapshot_update(self, body, path):
    if self.server.national_traffic_manager is None:
        return self._error(503, 'Optional service unavailable: national_traffic_manager', 'feature_unavailable')
    if body: raise RequestValidationError('Nationwide download accepts an empty JSON object only.')
    try: return self._json(202,self.server.national_traffic_manager.start())
    except national_alpr.SnapshotError as exc: return self._error(409,str(exc))


def post_cameras_snapshot_update(self, body, path):
    if self.server.national_alpr_manager is None:
        return self._error(503, 'Optional service unavailable: national_alpr_manager', 'feature_unavailable')
    if body:
        raise RequestValidationError('Nationwide download accepts an empty JSON object only.')
    try:
        return self._json(202,self.server.national_alpr_manager.start())
    except national_alpr.SnapshotError as exc:
        return self._error(409,str(exc))


def post_cameras(self, body, path):
    return self._json(201,{'camera':camera_catalog.add_manual(self.repo,body)})


def post_cameras_import_osm(self, body, path):
    if self.server.camera_import_manager is None:
        return self._error(503, 'Optional service unavailable: camera_import_manager', 'feature_unavailable')
    if set(body) not in ({'bounds'}, {'bounds', 'types'}):
        raise RequestValidationError('Import requires map bounds and optional camera categories.')
    if 'types' in body and body['types'] is None:
        raise RequestValidationError('Invalid camera import categories')
    try:
        return self._json(202, self.server.camera_import_manager.start(body['bounds'], body.get('types')))
    except CameraJobError as exc:
        return self._error(409, str(exc))



def post_snapshot_upload(self, body):
    if self.server.national_alpr_manager is None:
        return self._error(503, 'Optional service unavailable: national_alpr_manager', 'feature_unavailable')
    from pathlib import Path
    from .. import national_alpr
    import tempfile
    # Explicit operator-selected local GeoJSON(.gz) backup; never accept
    # filesystem paths or arbitrary URLs supplied by the browser.
    if self.headers.get('Content-Type','').split(';')[0].lower()!='application/octet-stream':
        return self._error(415,'Select a local GeoJSON or GeoJSON.gz file')
    try:declared=int(self.headers.get('Content-Length','0'))
    except ValueError:return self._error(400,'Invalid uploaded file length')
    if not 100<=declared<=national_alpr.MAX_DOWNLOAD_BYTES:
        self.close_connection=True
        return self._error(413,'Snapshot file must be 100 bytes to 128 MiB')
    if self.server.national_alpr_manager.status()['running']:
        self.close_connection=True
        return self._error(409,'An ALPR import is already running')
    temp_path=None
    try:
        with tempfile.NamedTemporaryFile(prefix='.alpr-upload-',suffix='.geojson',
                dir=self.repo.path.parent,delete=False) as dest:
            temp_path=Path(dest.name)
            remaining=declared
            while remaining:
                chunk=self.rfile.read(min(65536,remaining))
                if not chunk:raise RequestValidationError('Incomplete file upload')
                dest.write(chunk);remaining-=len(chunk)
        result=self.server.national_alpr_manager.start_uploaded(temp_path)
        temp_path=None
        return self._json(202,result)
    except (RequestValidationError,national_alpr.SnapshotError) as exc:
        self.close_connection=True
        return self._error(400,str(exc))
    except OSError:
        self.close_connection=True
        return self._error(503,'Local snapshot upload or storage unavailable')
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)

ROUTES = (
    Route('GET', '/api/cameras/import-status', partial(get_cameras_import_status, path='/api/cameras/import-status')),
    Route('GET', '/api/cameras/traffic-snapshot', partial(get_cameras_traffic_snapshot, path='/api/cameras/traffic-snapshot')),
    Route('GET', '/api/cameras/snapshot', partial(get_cameras_snapshot, path='/api/cameras/snapshot')),
    Route('GET', '/api/cameras', partial(get_cameras, path='/api/cameras')),
    Route('POST', '/api/cameras/nationwide/update', partial(post_cameras_nationwide_update, path='/api/cameras/nationwide/update'), requires_object=True),
    Route('POST', '/api/cameras/traffic-snapshot/update', partial(post_cameras_traffic_snapshot_update, path='/api/cameras/traffic-snapshot/update'), requires_object=True),
    Route('POST', '/api/cameras/snapshot/update', partial(post_cameras_snapshot_update, path='/api/cameras/snapshot/update'), requires_object=True),
    Route('POST', '/api/cameras', partial(post_cameras, path='/api/cameras'), requires_object=True),
    Route('POST', '/api/cameras/import-osm', partial(post_cameras_import_osm, path='/api/cameras/import-osm'), requires_object=True),
    Route('POST', '/api/cameras/import-start', partial(post_cameras_import_osm, path='/api/cameras/import-start'), requires_object=True),
    Route('POST', '/api/cameras/snapshot/upload', post_snapshot_upload, stage="early"),
)
