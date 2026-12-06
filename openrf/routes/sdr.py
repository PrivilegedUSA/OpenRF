"""Existing sdr HTTP handlers, extracted from the private API dispatcher."""
from ..request_errors import RequestValidationError
from functools import partial
from ..router import Route
from ..optional_features import service_running
from ..sdr_capture import CaptureError
from ..sdr_survey import capture_sites_geojson
import json
from urllib.parse import parse_qs
from ..sdr import capability_report as sdr_capability_report
from urllib.parse import urlparse

def get_sdr_status(self, body, path):
    if self.server.sdr_captures is None:
        return self._error(503, 'Optional service unavailable: sdr_captures', 'feature_unavailable')
    report = sdr_capability_report()
    report['capture'] = self.server.sdr_captures.status()
    return self._json(200, report)


def get_sdr_capture(self, body, path):
    if self.server.sdr_captures is None:
        return self._error(503, 'Optional service unavailable: sdr_captures', 'feature_unavailable')
    return self._json(200, self.server.sdr_captures.status())


def get_sdr_survey_sites(self, body, path):
    if self.server.sdr_captures is None:
        return self._error(503, 'Optional service unavailable: sdr_captures', 'feature_unavailable')
    params = parse_qs(urlparse(self.path).query)
    if set(params) - {'session_id'} or ('session_id' in params and len(params['session_id']) != 1):
        return self._error(400, 'Optional single investigation ID only')
    session_id = None
    if 'session_id' in params:
        text = params['session_id'][0]
        if not text.isascii() or not text.isdecimal() or not 1 <= int(text) <= 2_147_483_647:
            return self._error(400, 'Invalid investigation ID')
        session_id = int(text)
    try:
        sites = self.server.sdr_captures.list_sites(session_id)
    except CaptureError as exc:
        return self._error(exc.status, str(exc), exc.code)
    if path.endswith('.geojson'):
        raw = json.dumps(capture_sites_geojson(sites, session_id), ensure_ascii=False, indent=2).encode('utf-8')
        return self._send(200, raw, 'application/geo+json; charset=utf-8',
            {'Content-Disposition': 'attachment; filename="openrf-sdr-observer-sites.geojson"'})
    return self._json(200, {'sites': sites, 'count': len(sites),
        'meaning': 'EXPLICIT_BROWSER_OPERATOR_POSITIONS_OF_COMPLETED_SDR_SWEEPS_NOT_TRANSMITTER_LOCATIONS'})


def get_sdr_captures(self, body, path):
    if self.server.sdr_captures is None:
        return self._error(503, 'Optional service unavailable: sdr_captures', 'feature_unavailable')
    return self._json(200, {'captures': self.server.sdr_captures.list_saved(),
                            'storage': 'private_local_server_only'})


def post_sdr_capture_start(self, body, path):
    if self.server.sdr_captures is None:
        return self._error(503, 'Optional service unavailable: sdr_captures', 'feature_unavailable')
    if set(body) - {'start_mhz', 'stop_mhz', 'step_khz', 'duration_seconds', 'survey_location', 'session_id'}:
        raise RequestValidationError('Unexpected SDR capture fields; no browser-supplied RF readings accepted')
    settings = {key: value for key, value in body.items() if key not in ('survey_location', 'session_id')}
    session_id = body.get('session_id')
    if session_id is not None:
        if type(session_id) is not int or session_id < 1:
            raise RequestValidationError('Invalid investigation ID')
        if not any(row['id'] == session_id and row['status'] == 'ACTIVE' for row in self.repo.sessions()):
            raise RequestValidationError('Investigation must exist and be active at sweep start')
    try:
        with self.server.receiver_start_lock:
            if service_running(self.server.ham_scan) or service_running(self.server.radio_receiver):
                raise CaptureError('Stop radio reception before starting an SDR spectrum sweep.', 'receiver_busy')
            if service_running(self.server.weather_receiver):
                raise CaptureError('Stop the rtl_433 weather listen before starting an SDR sweep.', 'receiver_busy')
            record = self.server.sdr_captures.start(settings, survey_location=body.get('survey_location'), session_id=session_id)
        return self._json(202, {'capture': record})
    except CaptureError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_sdr_capture_stop(self, body, path):
    if self.server.sdr_captures is None:
        return self._error(503, 'Optional service unavailable: sdr_captures', 'feature_unavailable')
    if body:
        raise RequestValidationError('Stop request takes no measurement data')
    try:
        return self._json(200, {'capture': self.server.sdr_captures.stop()})
    except CaptureError as exc:
        return self._error(exc.status, str(exc), exc.code)



def get_capture_csv(self, body, route_match):
    if self.server.sdr_captures is None:
        return self._error(503, 'Optional service unavailable: sdr_captures', 'feature_unavailable')
    from ..sdr_capture import CaptureError
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    capture_id = path[len('/api/sdr/captures/'):-4]
    try:
        raw = self.server.sdr_captures.csv(capture_id)
    except CaptureError as exc:
        return self._error(exc.status, str(exc), exc.code)
    return self._send(200, raw, 'text/csv; charset=utf-8',
                      {'Content-Disposition': f'attachment; filename="openrf-rtl-power-{capture_id}.csv"'})

ROUTES = (
    Route('GET', '/api/sdr/status', partial(get_sdr_status, path='/api/sdr/status')),
    Route('GET', '/api/sdr/capture', partial(get_sdr_capture, path='/api/sdr/capture')),
    Route('GET', '/api/sdr/survey/sites', partial(get_sdr_survey_sites, path='/api/sdr/survey/sites')),
    Route('GET', '/api/sdr/survey/sites.geojson', partial(get_sdr_survey_sites, path='/api/sdr/survey/sites.geojson')),
    Route('GET', '/api/sdr/captures', partial(get_sdr_captures, path='/api/sdr/captures')),
    Route('POST', '/api/sdr/capture/start', partial(post_sdr_capture_start, path='/api/sdr/capture/start'), requires_object=True),
    Route('POST', '/api/sdr/capture/stop', partial(post_sdr_capture_stop, path='/api/sdr/capture/stop'), requires_object=True),
    Route('GET', '/api/sdr/captures/.*\\.csv', get_capture_csv, pattern=True),
)
