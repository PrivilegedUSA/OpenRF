"""Existing network HTTP handlers, extracted from the private API dispatcher."""
from ..request_errors import RequestValidationError
from functools import partial
from ..router import Route
from ..field_hotspot import HotspotError
from urllib.parse import urlparse

def get_network_hotspot_status(self, body, path):
    if urlparse(self.path).query:
        return self._error(400, 'Hotspot status accepts no query parameters')
    try:
        return self._json(200, self.server.hotspot_manager.status())
    except HotspotError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_network_hotspot_start(self, body, path):
    if urlparse(self.path).query:
        raise RequestValidationError('Hotspot actions accept no query parameters')
    try:
        action = self.server.hotspot_manager.start if path.endswith('/start') else self.server.hotspot_manager.stop
        return self._json(200, action(body))
    except HotspotError as exc:
        return self._error(exc.status, str(exc), exc.code)


ROUTES = (
    Route('GET', '/api/network/hotspot/status', partial(get_network_hotspot_status, path='/api/network/hotspot/status')),
    Route('POST', '/api/network/hotspot/start', partial(post_network_hotspot_start, path='/api/network/hotspot/start'), requires_object=True),
    Route('POST', '/api/network/hotspot/stop', partial(post_network_hotspot_start, path='/api/network/hotspot/stop'), requires_object=True),
)
