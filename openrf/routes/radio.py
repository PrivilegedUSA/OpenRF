"""Existing radio HTTP handlers, extracted from the private API dispatcher."""
from ..request_errors import RequestValidationError
from functools import partial
from ..router import Route
from ..optional_features import service_running
from ..radio import RadioError
from .. import chirp_channels
from .. import ham_aprs_plan
from .. import ham_bluetooth
from .. import ham_cat
from .. import ham_operating, winlink_mail, ham_logbook
from urllib.parse import urlparse

def get_radio_cat_readiness(self, body, path):
    return self._json(200, ham_cat.readiness())


def get_radio_aprs_plan(self, body, path):
    return self._json(200, ham_aprs_plan.status(self.repo))


def get_radio_aprs_status(self, body, path):
    if self.server.ham_aprs is None:
        return self._error(503, 'Optional service unavailable: ham_aprs', 'feature_unavailable')
    return self._json(200, self.server.ham_aprs.status())


def get_radio_ham_scan_status(self, body, path):
    if self.server.ham_scan is None:
        return self._error(503, 'Optional service unavailable: ham_scan', 'feature_unavailable')
    return self._json(200, self.server.ham_scan.status())


def get_radio_operating(self, body, path):
    return self._json(200, ham_operating.status(self.repo))


def get_radio_profiles(self, body, path):
    return self._json(200,{'profiles':chirp_channels.profiles(self.repo),
        'mode':'IMPORT_ONLY','radio_write_enabled':False})


def get_radio_ham_live_status(self, body, path):
    if self.server.ham_live is None:
        return self._error(503, 'Optional service unavailable: ham_live', 'feature_unavailable')
    return self._json(200, self.server.ham_live.status())


def get_radio_ham_audio_status(self, body, path):
    if self.server.ham_audio is None:
        return self._error(503, 'Optional service unavailable: ham_audio', 'feature_unavailable')
    return self._json(200, self.server.ham_audio.status())


def get_radio_status(self, body, path):
    if self.server.radio_receiver is None:
        return self._error(503, 'Optional service unavailable: radio_receiver', 'feature_unavailable')
    return self._json(200, self.server.radio_receiver.status())


def post_radio_bluetooth_snapshot(self, body, path):
    if urlparse(self.path).query:
        raise RequestValidationError('Bluetooth snapshot accepts no query parameters')
    return self._json(200, ham_bluetooth.snapshot(body))


def post_radio_cat_snapshot(self, body, path):
    if urlparse(self.path).query:
        raise RequestValidationError('CAT snapshot accepts no query parameters')
    return self._json(200, ham_cat.snapshot(body))


def post_radio_aprs_plan(self, body, path):
    return self._json(200, ham_aprs_plan.save(self.repo, body))


def post_radio_aprs_plan_clear(self, body, path):
    return self._json(200, ham_aprs_plan.clear(self.repo, body))


def post_radio_operating_vfo(self, body, path):
    return self._json(200, ham_operating.save_vfo(self.repo, body))


def post_radio_operating_memories(self, body, path):
    return self._json(200, ham_operating.save_memory(self.repo, body))


def post_radio_profiles_import(self, body, path):
    if set(body) != {'name','model','csv'}:
        raise RequestValidationError('Import only a named CHIRP CSV radio profile.')
    return self._json(201,{'profile':chirp_channels.import_csv(self.repo,body['name'],body['model'],body['csv'])})


def post_radio_ham_live_start(self, body, path):
    if self.server.ham_live is None:
        return self._error(503, 'Optional service unavailable: ham_live', 'feature_unavailable')
    try:
        if path.endswith('/start'):
            with self.server.receiver_start_lock:
                if service_running(self.server.ham_audio):
                    raise RadioError('Stop the short receive test first.', 'ham_busy')
                return self._json(202, self.server.ham_live.start(body))
        if path.endswith('/poll'):
            return self._json(200, self.server.ham_live.poll(body))
        return self._json(200, self.server.ham_live.stop_live(body))
    except RadioError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_radio_ham_audio_start(self, body, path):
    if self.server.ham_audio is None:
        return self._error(503, 'Optional service unavailable: ham_audio', 'feature_unavailable')
    try:
        if path.endswith('/start'):
            with self.server.receiver_start_lock:
                if service_running(self.server.ham_live):
                    raise RadioError('Stop live reception first.', 'ham_busy')
                return self._json(202, {'radio': self.server.ham_audio.start(body)})
        if body:
            raise RequestValidationError('Use an empty JSON object.')
        if path.endswith('/stop'):
            return self._json(200, {'radio': self.server.ham_audio.stop()})
        self.server.ham_audio.discard()
        return self._json(200, {'discarded': True})
    except RadioError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_radio_ham_scan_start(self, body, path):
    if self.server.ham_scan is None:
        return self._error(503, 'Optional service unavailable: ham_scan', 'feature_unavailable')
    try:
        with self.server.receiver_start_lock:
            if service_running(self.server.sdr_captures) or service_running(self.server.weather_receiver):
                raise RadioError('Stop other SDR operations before scanning.', 'receiver_busy')
            result = self.server.ham_scan.start(self.repo, body)
        return self._json(202, result)
    except RadioError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_radio_ham_scan_stop(self, body, path):
    if self.server.ham_scan is None:
        return self._error(503, 'Optional service unavailable: ham_scan', 'feature_unavailable')
    if body:
        raise RequestValidationError('Stop accepts an empty JSON object only')
    return self._json(200, self.server.ham_scan.stop())


def post_radio_start(self, body, path):
    if self.server.radio_receiver is None:
        return self._error(503, 'Optional service unavailable: radio_receiver', 'feature_unavailable')
    if set(body) != {'frequency_mhz', 'mode', 'duration_seconds'}:
        raise RequestValidationError('Receive requests accept frequency_mhz, mode and duration_seconds only')
    try:
        with self.server.receiver_start_lock:
            if service_running(self.server.sdr_captures):
                raise RadioError('Stop the SDR spectrum sweep before starting radio reception.', 'receiver_busy')
            if service_running(self.server.weather_receiver):
                raise RadioError('Stop the rtl_433 weather listen before starting radio reception.', 'receiver_busy')
            if service_running(self.server.ham_scan):
                raise RadioError('Stop Ham Radio scanning first.', 'receiver_busy')
            record = self.server.radio_receiver.start(body)
        return self._json(202, {'radio': record})
    except RadioError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_radio_stop(self, body, path):
    if self.server.radio_receiver is None:
        return self._error(503, 'Optional service unavailable: radio_receiver', 'feature_unavailable')
    if body:
        raise RequestValidationError('Stop accepts an empty JSON object only')
    try:
        with self.server.receiver_start_lock:
            if service_running(self.server.ham_scan):
                raise RadioError('Stop the scan from Ham Radio.', 'receiver_busy')
            return self._json(200, {'radio': self.server.radio_receiver.stop()})
    except RadioError as exc:
        return self._error(exc.status, str(exc), exc.code)



def get_interfaces(self, body):
    from ..ham_transceiver import inspect_interfaces
    from ..ham_transceiver import receive_inputs
    report = inspect_interfaces()
    report['receive_inputs'] = receive_inputs(report)
    return self._json(200, report)


def get_ham_clip(self, body, route_match):
    if self.server.ham_audio is None:
        return self._error(503, 'Optional service unavailable: ham_audio', 'feature_unavailable')
    from ..radio import RadioError
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    ident = path[len('/api/radio/ham-audio/clip/'):-len('.wav')]
    try:
        return self._send(200, self.server.ham_audio.audio(ident), 'audio/wav', cache_control='no-store')
    except RadioError as exc:
        return self._error(exc.status, str(exc), exc.code)


def get_radio_audio(self, body, route_match):
    if self.server.radio_receiver is None:
        return self._error(503, 'Optional service unavailable: radio_receiver', 'feature_unavailable')
    from ..radio import RadioError
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    ident = path[len('/api/radio/audio/'):-len('.wav')]
    try:
        audio = self.server.radio_receiver.audio(ident)
        return self._send(200, audio, 'audio/wav', cache_control='no-store')
    except RadioError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_aprs_action(self, body, route_match):
    if self.server.ham_aprs is None:
        return self._error(503, 'Optional service unavailable: ham_aprs', 'feature_unavailable')
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    action = path.rsplit('/', 1)[-1]
    manager = self.server.ham_aprs
    if action == 'start': return self._json(202, manager.start(body))
    if action == 'import': return self._json(200, manager.import_text(body))
    if action in ('stop', 'clear') and not body:
        return self._json(200, manager.stop() if action == 'stop' else manager.clear())
    return self._error(400, 'Unsupported APRS operation')

def get_winlink_mail(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Winlink mailbox accepts no query parameters')
    return self._json(200, winlink_mail.listing(self.repo))


def post_winlink_mail(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Winlink mailbox accepts no query parameters')
    return self._json(200, winlink_mail.change(self.repo, body))


def get_ham_logbook(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Ham logbook accepts no query parameters')
    return self._json(200, ham_logbook.listing(self.repo))


def post_ham_logbook(self, body):
    if urlparse(self.path).query:
        raise RequestValidationError('Ham logbook accepts no query parameters')
    return self._json(200, ham_logbook.change(self.repo, body))


ROUTES = (
    Route('GET', '/api/radio/ham-logbook', get_ham_logbook),
    Route('POST', '/api/radio/ham-logbook', post_ham_logbook, requires_object=True),
    Route('GET', '/api/radio/winlink', get_winlink_mail),
    Route('POST', '/api/radio/winlink', post_winlink_mail, requires_object=True),
    Route('GET', '/api/radio/cat/readiness', partial(get_radio_cat_readiness, path='/api/radio/cat/readiness')),
    Route('GET', '/api/radio/aprs/plan', partial(get_radio_aprs_plan, path='/api/radio/aprs/plan')),
    Route('GET', '/api/radio/aprs/status', partial(get_radio_aprs_status, path='/api/radio/aprs/status')),
    Route('GET', '/api/radio/ham-scan/status', partial(get_radio_ham_scan_status, path='/api/radio/ham-scan/status')),
    Route('GET', '/api/radio/operating', partial(get_radio_operating, path='/api/radio/operating')),
    Route('GET', '/api/radio/profiles', partial(get_radio_profiles, path='/api/radio/profiles')),
    Route('GET', '/api/radio/ham-live/status', partial(get_radio_ham_live_status, path='/api/radio/ham-live/status')),
    Route('GET', '/api/radio/ham-audio/status', partial(get_radio_ham_audio_status, path='/api/radio/ham-audio/status')),
    Route('GET', '/api/radio/status', partial(get_radio_status, path='/api/radio/status')),
    Route('POST', '/api/radio/bluetooth/snapshot', partial(post_radio_bluetooth_snapshot, path='/api/radio/bluetooth/snapshot'), requires_object=True),
    Route('POST', '/api/radio/cat/snapshot', partial(post_radio_cat_snapshot, path='/api/radio/cat/snapshot'), requires_object=True),
    Route('POST', '/api/radio/aprs/plan', partial(post_radio_aprs_plan, path='/api/radio/aprs/plan'), requires_object=True),
    Route('POST', '/api/radio/aprs/plan-clear', partial(post_radio_aprs_plan_clear, path='/api/radio/aprs/plan-clear'), requires_object=True),
    Route('POST', '/api/radio/operating/vfo', partial(post_radio_operating_vfo, path='/api/radio/operating/vfo'), requires_object=True),
    Route('POST', '/api/radio/operating/memories', partial(post_radio_operating_memories, path='/api/radio/operating/memories'), requires_object=True),
    Route('POST', '/api/radio/profiles/import', partial(post_radio_profiles_import, path='/api/radio/profiles/import'), requires_object=True),
    Route('POST', '/api/radio/ham-live/start', partial(post_radio_ham_live_start, path='/api/radio/ham-live/start'), requires_object=True),
    Route('POST', '/api/radio/ham-live/poll', partial(post_radio_ham_live_start, path='/api/radio/ham-live/poll'), requires_object=True),
    Route('POST', '/api/radio/ham-live/stop', partial(post_radio_ham_live_start, path='/api/radio/ham-live/stop'), requires_object=True),
    Route('POST', '/api/radio/ham-audio/start', partial(post_radio_ham_audio_start, path='/api/radio/ham-audio/start'), requires_object=True),
    Route('POST', '/api/radio/ham-audio/stop', partial(post_radio_ham_audio_start, path='/api/radio/ham-audio/stop'), requires_object=True),
    Route('POST', '/api/radio/ham-audio/discard', partial(post_radio_ham_audio_start, path='/api/radio/ham-audio/discard'), requires_object=True),
    Route('POST', '/api/radio/ham-scan/start', partial(post_radio_ham_scan_start, path='/api/radio/ham-scan/start'), requires_object=True),
    Route('POST', '/api/radio/ham-scan/stop', partial(post_radio_ham_scan_stop, path='/api/radio/ham-scan/stop'), requires_object=True),
    Route('POST', '/api/radio/start', partial(post_radio_start, path='/api/radio/start'), requires_object=True),
    Route('POST', '/api/radio/stop', partial(post_radio_stop, path='/api/radio/stop'), requires_object=True),
    Route('GET', '/api/radio/interfaces', get_interfaces),
    Route('GET', '/api/radio/ham-audio/clip/.*\\.wav', get_ham_clip, pattern=True),
    Route('GET', '/api/radio/audio/.*\\.wav', get_radio_audio, pattern=True),
    Route('POST', '/api/radio/aprs/.*', post_aprs_action, pattern=True, requires_object=True),
)
