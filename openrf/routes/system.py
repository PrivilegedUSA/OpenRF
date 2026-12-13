"""Local device profile and read-only service readiness endpoints."""
from urllib.parse import urlparse
from .. import __version__
from ..device_survival import report, power_status, storage_status
from ..router import Route
from .. import device_profile, device_peers, device_messages, device_sync, device_sensors, device_diagnostics
from ..request_errors import RequestValidationError
from ..optional_features import service_running

def post_record_search(self, body):
    from ..record_search import search
    if urlparse(self.path).query:
        raise RequestValidationError('Search accepts no URL query')
    return self._json(200, search(self.repo, body))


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


def get_field_readiness(self, body):
    from ..field_readiness import snapshot
    if urlparse(self.path).query:
        raise RequestValidationError("Field readiness accepts no query parameters")
    return self._json(200, snapshot(self.server))


def get_storage_inventory(self, body):
    from ..storage_inventory import inventory
    if urlparse(self.path).query:
        raise RequestValidationError("Storage inventory accepts no query parameters")
    return self._json(200, inventory(self.server))


def post_storage_cleanup(self, body):
    from ..storage_inventory import cleanup
    if urlparse(self.path).query:
        raise RequestValidationError("Storage cleanup accepts no query parameters")
    return self._json(200, cleanup(self.server, body))


def get_meta(self, body):
    from .. import __version__
    return self._json(200, {'version': __version__, 'platform': 'Linux / Raspberry Pi', 'mode': 'local-only', 'scan_active': service_running(self.server.sdr_captures)})

def features(self, body):
    if urlparse(self.path).query:
        return self._error(400, 'Feature status accepts no query parameters')
    return self._json(200, {'features': self.server.optional_features.snapshot(),
                           'scope': 'startup initialization; not hardware readiness'})

def get_profile(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Device profile accepts no query parameters')
    return self._json(200, device_profile.listing(self.repo))


def post_profile(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Device profile accepts no query parameters')
    return self._json(200, device_profile.change(self.repo, body))


def get_peers(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Peer registry accepts no query parameters')
    return self._json(200, device_peers.listing(self.repo))


def post_peers(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Peer registry accepts no query parameters')
    return self._json(200, device_peers.change(self.repo, body))


def post_peer_text(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError("Peer text accepts no query parameters")
    return self._json(200, device_messages.operate(self.repo, body))


def post_peer_journal(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError("Peer journal accepts no query parameters")
    return self._json(200, device_sync.operate(self.repo, body))


def post_peer_sensor(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError("Peer sensor accepts no query parameters")
    return self._json(200, device_sensors.operate(self.repo, body))


def get_ecosystem_diagnostics(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Ecosystem diagnostics accepts no query parameters')
    return self._json(200, device_diagnostics.snapshot(self.repo))


def get_offline_speech(self, body):
    from ..offline_speech import status
    if urlparse(self.path).query:
        raise RequestValidationError('Speech status accepts no query parameters')
    return self._json(200, status())


def post_offline_speech(self, body):
    from ..offline_speech import transcribe
    if urlparse(self.path).query:
        raise RequestValidationError('Speech transcription accepts no query parameters')
    code, result = transcribe(body)
    return self._json(code, result)


def get_offline_translation(self, body):
    from ..offline_translation import status
    if urlparse(self.path).query:
        raise RequestValidationError('Translation status accepts no query parameters')
    return self._json(200, status())


def post_offline_translation(self, body):
    from ..offline_translation import translate
    if urlparse(self.path).query:
        raise RequestValidationError('Translation accepts no query parameters')
    code, result = translate(body)
    return self._json(code, result)


ROUTES = (
    Route('GET', '/api/device/offline-translation', get_offline_translation),
    Route('POST', '/api/device/offline-translation', post_offline_translation, requires_object=True),
    Route('GET', '/api/device/offline-speech', get_offline_speech),
    Route('POST', '/api/device/offline-speech', post_offline_speech, requires_object=True),
    Route('POST', '/api/device/record-search', post_record_search, requires_object=True),
    Route('GET', '/api/device/ecosystem-diagnostics', get_ecosystem_diagnostics),
    Route('POST', '/api/device/peer-sensor', post_peer_sensor, requires_object=True),
    Route('POST', '/api/device/peer-journal', post_peer_journal, requires_object=True),
    Route('POST', '/api/device/peer-text', post_peer_text, requires_object=True),
    Route('GET', '/api/device/peers', get_peers),
    Route('POST', '/api/device/peers', post_peers, requires_object=True),
    Route('GET', '/api/device/profile', get_profile),
    Route('POST', '/api/device/profile', post_profile, requires_object=True),
    Route('GET', '/api/device/features', features),
    Route('GET', '/api/health', health),
    Route('GET', '/api/emergency/device-readiness', readiness),
    Route('GET', '/api/device/power', power),
    Route('GET', '/api/device/storage', storage),
    Route('GET', '/api/device/field-readiness', get_field_readiness),
    Route('GET', '/api/device/storage-inventory', get_storage_inventory),
    Route('POST', '/api/device/storage-cleanup', post_storage_cleanup, requires_object=True),
    Route('GET', '/api/meta', get_meta),
)
