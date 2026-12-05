"""Existing bluetooth HTTP handlers, extracted from the private API dispatcher."""
from functools import partial
from ..router import Route
from urllib.parse import urlparse

def get_bluetooth_status(self, body, path):
    if self.server.bluetooth_file_manager is None:
        return self._error(503, 'Optional service unavailable: bluetooth_file_manager', 'feature_unavailable')
    if urlparse(self.path).query:
        return self._error(400, 'Bluetooth status accepts no query options')
    return self._json(200, self.server.bluetooth_file_manager.status())



def get_bluetooth_file(self, body, route_match):
    if self.server.bluetooth_file_manager is None:
        return self._error(503, 'Optional service unavailable: bluetooth_file_manager', 'feature_unavailable')
    from ..bluetooth_files import BluetoothFileError
    from urllib.parse import quote
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    token = path[len('/api/bluetooth/download/'):]
    if urlparse(self.path).query:
        return self._error(400, 'Bluetooth download accepts no query options')
    try:
        file = self.server.bluetooth_file_manager.download(token)
        return self._send(200, file['data'], 'application/octet-stream', {
            'Content-Disposition': f"attachment; filename=\"openrf-bluetooth-file\"; filename*=UTF-8''{quote(file['filename'], safe='')}"})
    except BluetoothFileError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_bluetooth_action(self, body, route_match):
    if self.server.bluetooth_file_manager is None:
        return self._error(503, 'Optional service unavailable: bluetooth_file_manager', 'feature_unavailable')
    from ..bluetooth_files import BluetoothFileError
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    action = path[len('/api/bluetooth/'):]
    if action not in ('arm', 'send', 'cancel', 'discard'):
        return self._error(404, 'Unknown Bluetooth file action')
    if urlparse(self.path).query or self.headers.get('X-OpenRF-Bluetooth-Consent') != action:
        return self._error(403, 'Bluetooth file actions require an explicit local UI confirmation')
    manager = self.server.bluetooth_file_manager
    try:
        result = {'arm': manager.arm, 'send': manager.send,
                  'cancel': manager.cancel, 'discard': manager.forget}[action](body)
        return self._json(202 if action == 'send' else 200, result)
    except BluetoothFileError as exc:
        return self._error(exc.status, str(exc), exc.code)

ROUTES = (
    Route('GET', '/api/bluetooth/status', partial(get_bluetooth_status, path='/api/bluetooth/status')),
    Route('GET', '/api/bluetooth/download/.*', get_bluetooth_file, pattern=True),
    Route('POST', '/api/bluetooth/.*', post_bluetooth_action, pattern=True, requires_object=True),
)
