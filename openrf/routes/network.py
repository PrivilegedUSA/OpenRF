"""Existing network HTTP handlers, extracted from the private API dispatcher."""
from ..request_errors import RequestValidationError
from functools import partial
from ..router import Route
from ..field_hotspot import HotspotError
from urllib.parse import urlparse, parse_qs
from .. import network_history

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


def get_network_inventory(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Network inventory accepts no query parameters')
    from ..network_inventory import snapshot
    return self._json(200, snapshot())


def post_network_diagnostic(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError("Network diagnostics accept no query parameters")
    from ..network_diagnostics import diagnose
    save, body = network_history.consent(body)
    report = diagnose(body)
    if save and report["status"] != "busy":
        report = network_history.save(self.repo, body["kind"], report)
    return self._json(409 if report["status"] == "busy" else 200, report)


def post_wireless_channels(self, body):
    import time
    from ..wireless_channels import report, validate
    if urlparse(self.path).query:
        raise RequestValidationError('Wireless channel analysis accepts no query parameters')
    save, body = network_history.consent(body)
    validate(body)
    if not self.server.wifi_scan_lock.acquire(blocking=False):
        return self._error(409, 'A Wi-Fi operation is already running.')
    try:
        if body['mode'] == 'scan':
            now = time.monotonic()
            if now - self.server.wifi_scan_last < 15:
                return self._error(429, 'Wait at least 15 seconds before another scan.')
            self.server.wifi_scan_last = now
        result = report(body)
        if save:
            result = network_history.save(self.repo, body["mode"], result)
        return self._json(200, result)
    finally:
        self.server.wifi_scan_lock.release()


def post_network_inventory(self, body):
    if urlparse(self.path).query or set(body) != {'save_history'} or body['save_history'] is not True:
        raise RequestValidationError('Explicit inventory history consent required')
    from ..network_inventory import snapshot
    return self._json(200, network_history.save(self.repo, 'inventory', snapshot()))


def get_network_history(self, body):
    query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
    if set(query) - {'kind', 'q', 'sort', 'page'} or any(len(v) != 1 for v in query.values()):
        raise RequestValidationError('Invalid history query')
    page = query.get('page', ['1'])[0]
    if not page.isascii() or not page.isdecimal() or len(page) > 2:
        raise RequestValidationError('Invalid history page')
    return self._json(200, network_history.listing(self.repo, query.get('kind', [''])[0],
                      query.get('q', [''])[0], query.get('sort', ['newest'])[0], int(page)))


def post_network_history_remove(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('History deletion accepts no query parameters')
    return self._json(200, network_history.remove(self.repo, body))


ROUTES = (
    Route('POST', '/api/network/inventory', post_network_inventory, requires_object=True),
    Route('GET', '/api/network/history', get_network_history),
    Route('POST', '/api/network/history/remove', post_network_history_remove, requires_object=True),
    Route('POST', '/api/network/wireless-channels', post_wireless_channels, requires_object=True),
    Route("POST", "/api/network/diagnostic", post_network_diagnostic, requires_object=True),
    Route('GET', '/api/network/inventory', get_network_inventory),
    Route('GET', '/api/network/hotspot/status', partial(get_network_hotspot_status, path='/api/network/hotspot/status')),
    Route('POST', '/api/network/hotspot/start', partial(post_network_hotspot_start, path='/api/network/hotspot/start'), requires_object=True),
    Route('POST', '/api/network/hotspot/stop', partial(post_network_hotspot_start, path='/api/network/hotspot/stop'), requires_object=True),
)
