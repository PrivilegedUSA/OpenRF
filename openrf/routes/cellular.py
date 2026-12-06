"""Existing cellular HTTP handlers, extracted from the private API dispatcher."""
from ..request_errors import RequestValidationError, request_int
from functools import partial
from ..router import Route
from urllib.parse import parse_qs
import sqlite3
from urllib.parse import urlparse

def get_cellular_coverage_downloads_job(self, body, path):
    if self.server.coverage_transfers is None:
        return self._error(503, 'Cellular feature unavailable')
    return self._json(200, self.server.coverage_transfers.snapshot())


def get_cellular_coverage_downloads_status(self, body, path):
    if self.server.cellular_catalog is None:
        return self._error(503, 'Cellular feature unavailable')
    from ..coverage_downloads import inventory
    try: return self._json(200, inventory(self.server.cellular_catalog.path.parent/'fcc-coverage'))
    except (OSError, ValueError, sqlite3.Error): return self._error(503, 'Local coverage inventory unavailable')


def get_cellular_reference_status(self, body, path):
    if self.server.cellular_catalog is None:
        return self._error(503, 'Cellular feature unavailable')
    try: return self._json(200, self.server.cellular_catalog.status())
    except (OSError, sqlite3.Error): return self._error(503, 'Cellular reference cache unavailable')


def get_cellular_reference_view(self, body, path):
    if self.server.cellular_catalog is None:
        return self._error(503, 'Cellular feature unavailable')
    try:
        q = parse_qs(urlparse(self.path).query)
        bounds = q.get('bbox',[''])[0].split(',')
        if len(bounds)!=4: raise RequestValidationError('Four viewport bounds required')
        return self._json(200,self.server.cellular_catalog.view(bounds,q.get('kind',[]),q.get('carrier',[]),q.get('profile',[])))
    except RequestValidationError as exc: return self._error(400,str(exc))
    except (OSError, sqlite3.Error): return self._error(503,'Cellular reference cache unavailable')



def post_trip_plan(self, body):
    if self.server.cellular_catalog is None:
        return self._error(503, 'Cellular feature unavailable')
    import sqlite3
    from ..coverage_trip import trip_plan
    from ..coverage_downloads import inventory
    try:
        body = self._decode_body()
        if not isinstance(body, dict) or set(body) != {'points'}:
            raise RequestValidationError('Planned route points required')
        return self._json(200, trip_plan(body['points'], inventory(self.server.cellular_catalog.path.parent/'fcc-coverage')))
    except RequestValidationError as exc: return self._error(400, str(exc))
    except (OSError, sqlite3.Error): return self._error(503, 'Local coverage inventory unavailable')


def post_coverage_transfer(self, body):
    if self.server.coverage_transfers is None:
        return self._error(503, 'Cellular feature unavailable')
    import sqlite3
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    try:
        if self.headers.get('Content-Type','').split(';')[0].lower() != 'application/json':
            return self._error(415,'JSON required')
        body=self._decode_body()
        action=path.rsplit('/',1)[-1]
        start=action in ('start','update')
        if not isinstance(body,dict) or set(body)!=({'confirm','states'} if start else {'confirm','state'} if action=='remove' else {'confirm'}) or body['confirm'] is not True:
            raise RequestValidationError('Explicit confirmation required')
        manager=self.server.coverage_transfers
        if action=='remove': return self._json(200,manager.remove(body['state']))
        return self._json(202,manager.start(body['states'],update=action=='update') if start else manager.pause() if action=='pause' else manager.cancel() if action=='cancel' else manager.resume())
    except RequestValidationError as exc: return self._error(400,str(exc))
    except (OSError,sqlite3.Error): return self._error(503,'Coverage storage unavailable')


def post_coverage_import(self, body):
    if self.server.cellular_catalog is None:
        return self._error(503, 'Cellular feature unavailable')
    from pathlib import Path
    from urllib.parse import parse_qs
    import sqlite3
    import tempfile
    from urllib.parse import urlparse
    from ..cellular_catalog import MAX_FILE, CARRIERS
    from datetime import date
    self.close_connection = True
    if self.headers.get('Content-Type','').split(';')[0].lower() != 'application/octet-stream':
        return self._error(415,'Select a local WGS84 GeoJSON coverage file')
    try:
        length = request_int(self.headers.get('Content-Length','0'), 'Invalid upload length')
        if not 1 <= length <= MAX_FILE:
            return self._error(413,'Coverage file must be 1 byte–128 MiB; split large regional files')
        q = parse_qs(urlparse(self.path).query, keep_blank_values=True)
        limits = {'carrier':16,'pack':80,'date':10,'technology':60,'environment':80,'confirm':4}
        if set(q) != set(limits) or any(len(q[k]) != 1 or not q[k][0].strip() or len(q[k][0]) > v for k,v in limits.items()):
            raise RequestValidationError('Carrier, pack name, date, technology, environment and explicit confirmation required')
        meta = {k:v[0].strip() for k,v in q.items()}
        if meta['carrier'] not in CARRIERS or meta['confirm'] != 'true':
            raise RequestValidationError('Valid carrier and explicit confirmation required')
        try:
            valid_date = date.fromisoformat(meta['date']).isoformat() == meta['date']
        except ValueError:
            valid_date = False
        if not valid_date:
            raise RequestValidationError('Use an ISO coverage date YYYY-MM-DD')
        with tempfile.TemporaryDirectory(prefix='openrf-coverage-') as folder:
            f = Path(folder)/'coverage.geojson'
            with f.open('wb') as out:
                remaining = length
                while remaining:
                    chunk = self.rfile.read(min(remaining, 1024*1024))
                    if not chunk: raise RequestValidationError('Incomplete local file transfer')
                    out.write(chunk); remaining -= len(chunk)
            count = self.server.cellular_catalog.replace_coverage(meta['carrier'],meta['pack'],f,meta['date'],meta['technology'],meta['environment'])
        return self._json(201,{'count':count,'carrier':meta['carrier'],'pack':meta['pack']})
    except RequestValidationError as exc:
        return self._error(400,'Coverage import failed: '+str(exc))
    except (OSError,sqlite3.Error):
        return self._error(503,'Local coverage import or storage unavailable; previous pack retained')


def post_reference_refresh(self, body):
    if self.server.cellular_catalog is None:
        return self._error(503, 'Cellular feature unavailable')
    import sqlite3
    try:
        body = self._decode_body()
        if not isinstance(body,dict) or set(body)!={'confirm'} or body['confirm'] is not True: raise RequestValidationError('Explicit confirmation required')
        return self._json(202,self.server.cellular_catalog.refresh())
    except RequestValidationError as exc: return self._error(400,str(exc))
    except (OSError, sqlite3.Error): return self._error(503,'Cellular reference cache unavailable')

ROUTES = (
    Route('GET', '/api/cellular/coverage/downloads/job', partial(get_cellular_coverage_downloads_job, path='/api/cellular/coverage/downloads/job')),
    Route('GET', '/api/cellular/coverage/downloads/status', partial(get_cellular_coverage_downloads_status, path='/api/cellular/coverage/downloads/status')),
    Route('GET', '/api/cellular/reference/status', partial(get_cellular_reference_status, path='/api/cellular/reference/status')),
    Route('GET', '/api/cellular/reference/view', partial(get_cellular_reference_view, path='/api/cellular/reference/view')),
    Route('POST', '/api/cellular/coverage/downloads/trip-plan', post_trip_plan, stage="early"),
    Route('POST', '/api/cellular/coverage/downloads/start', post_coverage_transfer, stage="early"),
    Route('POST', '/api/cellular/coverage/downloads/pause', post_coverage_transfer, stage="early"),
    Route('POST', '/api/cellular/coverage/downloads/resume', post_coverage_transfer, stage="early"),
    Route('POST', '/api/cellular/coverage/downloads/update', post_coverage_transfer, stage="early"),
    Route('POST', '/api/cellular/coverage/downloads/remove', post_coverage_transfer, stage="early"),
    Route('POST', '/api/cellular/coverage/downloads/cancel', post_coverage_transfer, stage="early"),
    Route('POST', '/api/cellular/reference/coverage/import', post_coverage_import, stage="early"),
    Route('POST', '/api/cellular/reference/refresh', post_reference_refresh, stage="early"),
)
