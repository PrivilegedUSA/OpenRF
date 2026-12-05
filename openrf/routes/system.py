"""Read-only service health and device readiness endpoints."""
from urllib.parse import urlparse
from .. import __version__
from ..device_survival import report, power_status, storage_status
from ..router import Route
from ..optional_features import service_running

def health(self, body):
    return self._json(200, {'status': 'ok', 'version': __version__})

def readiness(self, body):
    return self._json(200, report(self.server.repository.path))

def power(self, body):
    return self._json(200, power_status())

def storage(self, body):
    if urlparse(self.path).query:
        return self._error(400, 'Storage status accepts no query parameters')
    return self._json(200, storage_status(self.server.repository.path))


def get_meta(self, body):
    from .. import __version__
    return self._json(200, {'version': __version__, 'platform': 'Linux / Raspberry Pi', 'mode': 'local-only', 'scan_active': service_running(self.server.sdr_captures)})

def features(self, body):
    if urlparse(self.path).query:
        return self._error(400, 'Feature status accepts no query parameters')
    return self._json(200, {'features': self.server.optional_features.snapshot(),
                           'scope': 'startup initialization; not hardware readiness'})

ROUTES = (
    Route('GET', '/api/device/features', features),
    Route('GET', '/api/health', health),
    Route('GET', '/api/emergency/device-readiness', readiness),
    Route('GET', '/api/device/power', power),
    Route('GET', '/api/device/storage', storage),
    Route('GET', '/api/meta', get_meta),
)
