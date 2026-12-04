"""Read-only service health and device readiness endpoints."""
from urllib.parse import urlparse
from .. import __version__
from ..device_survival import report, power_status, storage_status
from ..router import Route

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
    return self._json(200, {'version': __version__, 'platform': 'Linux / Raspberry Pi', 'mode': 'local-only', 'scan_active': self.server.sdr_captures.status()['running']})

ROUTES = (
    Route('GET', '/api/health', health),
    Route('GET', '/api/emergency/device-readiness', readiness),
    Route('GET', '/api/device/power', power),
    Route('GET', '/api/device/storage', storage),
    Route('GET', '/api/meta', get_meta),
)
