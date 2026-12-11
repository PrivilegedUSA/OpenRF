"""Authenticated local animal profiles and last-known position snapshots."""
from urllib.parse import urlparse
from ..animal_tracking import profiles, history, zones, gateway, direct_wifi, exchange
from ..request_errors import RequestValidationError
from ..router import Route


def check(handler):
    if handler.server.admin_token is None:
        raise RequestValidationError('Animal profiles require authenticated administration.')
    if urlparse(handler.path).query:
        raise RequestValidationError('Animal profiles accept no query parameters.')


def _with_receiver(handler, result):
    manager = handler.server.mesh_manager
    result['receiver'] = manager.animal_receiver() if manager is not None else None
    result['alerts'] = handler.server.animal_monitor.listing()
    return result


def get_profiles(self, body):
    check(self)
    return self._json(200, _with_receiver(self, profiles.listing(self.repo)))


def post_profiles(self, body):
    check(self)
    return self._json(200, _with_receiver(self, profiles.change(self.repo, body)))


def post_history(self, body):
    check(self)
    return self._json(200, history.operate(self.repo, body))


def post_zones(self, body):
    check(self)
    return self._json(200, zones.change(self.repo, body))


def post_alerts(self, body):
    check(self)
    return self._json(200, self.server.animal_monitor.change(body))


def post_configuration(self, body):
    check(self)
    manager = self.server.mesh_manager
    if manager is None:
        return self._error(503, 'Meshtastic manager unavailable')
    return self._json(200, manager.collar_configuration.operate(manager, self.repo, body))


def post_gateway(self, body):
    check(self)
    return self._json(200, gateway.operate(self.repo, body))


def post_direct_wifi(self, body):
    check(self)
    return self._json(200, direct_wifi.operate(self.repo, body))


def post_cellular_relay(self, body):
    check(self)
    return self._json(200, direct_wifi.operate(self.repo, body, scope=direct_wifi.RELAY_SCOPE))


def post_exchange(self, body):
    check(self)
    return self._json(200, exchange.operate(self.repo, body))


ROUTES = (
    Route('POST', '/api/animals/exchange', post_exchange, requires_object=True),
    Route('POST', '/api/animals/cellular-relay', post_cellular_relay, requires_object=True),
    Route('POST', '/api/animals/direct-wifi', post_direct_wifi, requires_object=True),
    Route('POST', '/api/animals/gateway', post_gateway, requires_object=True),
    Route('POST', '/api/animals/configuration', post_configuration, requires_object=True),
    Route('POST', '/api/animals/alerts', post_alerts, requires_object=True),
    Route('POST', '/api/animals/zones', post_zones, requires_object=True),
    Route('POST', '/api/animals/history', post_history, requires_object=True),
    Route('GET', '/api/animals/profiles', get_profiles),
    Route('POST', '/api/animals/profiles', post_profiles, requires_object=True),
)
