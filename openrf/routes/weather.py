"""Weather HTTP endpoints, extracted without changing manager behavior."""
from ..request_errors import RequestValidationError, request_int
from functools import partial
from urllib.parse import parse_qs, urlparse
from ..router import Route
from ..optional_features import service_running
from ..weather import WeatherError
from .. import weather_same, tide_tables
from ..radio import RadioError
from ..weather_recording import WeatherRecordingError
from ..weather_rtl433 import WeatherReceiverError

def get_status(self, body, path):
    weather_status = self.server.weather_store.status()
    recorder = self.server.weather_recorder.status()
    weather_status['automatic_collection'] = recorder['running']
    weather_status['recording'] = recorder
    return self._json(200, weather_status)


def get_stations(self, body, path):
    return self._json(200, {'stations': self.server.weather_store.stations()})


def get_alerts(self, body, path):
    params = parse_qs(urlparse(self.path).query, keep_blank_values=True)
    if set(params) != {'station_id'} or len(params['station_id']) != 1:
        return self._error(400, 'Choose exactly one saved weather station for local alerts.')
    try:
        return self._json(200, {'settings': self.server.weather_store.alert_settings(
            request_int(params['station_id'][0], 'Invalid station ID'))})
    except (RequestValidationError, WeatherError) as exc:
        return self._error(400, str(exc))


def get_recording_status(self, body, path):
    return self._json(200, self.server.weather_recorder.status())


def get_recording_sessions(self, body, path):
    return self._json(200, {'sessions': self.server.weather_recorder.sessions()})


def get_recording_export_csv(self, body, path):
    params = parse_qs(urlparse(self.path).query, keep_blank_values=True)
    if set(params) != {'session_id'} or len(params['session_id']) != 1:
        return self._error(400, 'Select exactly one saved weather recording session.')
    try:
        session_id = request_int(params['session_id'][0], 'Invalid session ID')
        raw = self.server.weather_store.export_recording_csv(session_id)
        return self._send(200, raw, 'text/csv; charset=utf-8',
                          {'Content-Disposition': f'attachment; filename="openrf-weather-session-{session_id}.csv"'})
    except (RequestValidationError, WeatherError) as exc:
        return self._error(400, str(exc))


def get_compare(self, body, path):
    params = parse_qs(urlparse(self.path).query, keep_blank_values=True)
    if (set(params) != {'station_id', 'days', 'metric'} or
            any(len(values) != 1 for values in params.values())):
        return self._error(400, 'Choose exactly one station, period and weather metric.')
    try:
        return self._json(200, self.server.weather_store.compare_periods(
            request_int(params['station_id'][0], 'Invalid station ID'), request_int(params['days'][0], 'Invalid period'), params['metric'][0]))
    except (RequestValidationError, WeatherError) as exc:
        return self._error(400, str(exc))


def get_rtl433_status(self, body, path):
    if self.server.weather_receiver is None:
        return self._error(503, 'Optional service unavailable: weather_receiver', 'feature_unavailable')
    if urlparse(self.path).query:
        return self._error(400, 'Weather receiver status takes no query parameters.')
    return self._json(200, self.server.weather_receiver.status())


def get_readings(self, body, path):
    params = parse_qs(urlparse(self.path).query, keep_blank_values=True)
    allowed = {'station_id', 'days', 'limit'} if path.endswith('/readings') else {'station_id'}
    if set(params) - allowed or any(len(values) != 1 for values in params.values()) or 'station_id' not in params:
        return self._error(400, 'Select one station and valid history options.')
    try:
        station_id = request_int(params['station_id'][0], 'Invalid station ID')
        if path.endswith('/export.csv'):
            raw = self.server.weather_store.export_csv(station_id)
            return self._send(200, raw, 'text/csv; charset=utf-8',
                              {'Content-Disposition': 'attachment; filename="openrf-weather-history.csv"'})
        days = request_int(params.get('days', ['7'])[0], 'Invalid period')
        limit = request_int(params.get('limit', ['500'])[0], 'Invalid reading limit')
        return self._json(200, {'station_id': station_id, 'days': days,
                                'readings': self.server.weather_store.readings(station_id, days, limit),
                                'units': 'SI', 'data_origin': 'SOURCE_TAGGED_LOCAL_WEATHER_ARCHIVE'})
    except (RequestValidationError, WeatherError) as exc:
        return self._error(400, str(exc))


def post_stations(self, body, path):
    return self._json(201, {'station': self.server.weather_store.create_station(body)})


def post_alerts(self, body, path):
    return self._json(200, {'settings': self.server.weather_store.save_alert_settings(body)})


def post_readings_manual(self, body, path):
    return self._json(201, {'reading': self.server.weather_store.add_manual(body)})


def post_import_csv(self, body, path):
    return self._json(201, self.server.weather_store.import_csv(body))


def post_import_weewx(self, body, path):
    return self._json(201, self.server.weather_store.import_weewx_csv(body))


def post_ecowitt_read(self, body, path):
    receipt = self.server.weather_store.read_ecowitt(body)
    return self._json(201 if receipt['saved'] else 200, {'reading': receipt})


def post_recording_start(self, body, path):
    try:
        return self._json(202, self.server.weather_recorder.start(body))
    except WeatherRecordingError as exc:
        return self._error(409 if 'already running' in str(exc) else 400, str(exc))


def post_recording_stop(self, body, path):
    if body:
        raise RequestValidationError('Recording stop request accepts an empty object only.')
    return self._json(200, self.server.weather_recorder.stop())


def post_rtl433_start(self, body, path):
    if self.server.weather_receiver is None:
        return self._error(503, 'Optional service unavailable: weather_receiver', 'feature_unavailable')
    try:
        with self.server.receiver_start_lock:
            if service_running(self.server.ham_scan) or service_running(self.server.radio_receiver) or service_running(self.server.sdr_captures):
                raise WeatherReceiverError('Stop radio reception and SDR spectrum sweeps before listening for weather sensors.', 'receiver_busy')
            report = self.server.weather_receiver.start(body)
        return self._json(202, {'run': report})
    except WeatherReceiverError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_rtl433_stop(self, body, path):
    if self.server.weather_receiver is None:
        return self._error(503, 'Optional service unavailable: weather_receiver', 'feature_unavailable')
    if body:
        raise RequestValidationError('Weather stop request accepts an empty object only.')
    try:
        return self._json(200, {'run': self.server.weather_receiver.stop()})
    except WeatherReceiverError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_rtl433_save(self, body, path):
    if self.server.weather_receiver is None:
        return self._error(503, 'Optional service unavailable: weather_receiver', 'feature_unavailable')
    try:
        reading = self.server.weather_receiver.save(body, self.server.weather_store)
        return self._json(201, {'reading': reading})
    except WeatherReceiverError as exc:
        return self._error(exc.status, str(exc), exc.code)


def post_same_analyze(self, body, path):
    if self.server.radio_receiver is None:
        return self._error(503, 'Optional service unavailable: radio_receiver', 'feature_unavailable')
    if urlparse(self.path).query:
        raise RequestValidationError('SAME analysis takes no query parameters.')
    try:
        return self._json(200, weather_same.analyze(self.repo, self.server.radio_receiver, body))
    except RadioError as exc:
        return self._error(exc.status, str(exc), exc.code)
    except ValueError as exc:
        return self._error(400, str(exc))


def get_tide_packs(self, body, path):
    if urlparse(self.path).query:
        raise RequestValidationError('Tide pack list takes no query parameters')
    return self._json(200, {'packs': tide_tables.listing(self.repo)})


def get_tide_day(self, body, path):
    params = parse_qs(urlparse(self.path).query, keep_blank_values=True)
    if set(params) != {'station','year','date'} or any(len(v) != 1 for v in params.values()):
        raise RequestValidationError('Choose one station, year and date')
    return self._json(200, tide_tables.day(self.repo, params['station'][0], request_int(params['year'][0], 'Invalid year'), params['date'][0]))


def post_tide_packs(self, body, path):
    if urlparse(self.path).query:
        raise RequestValidationError('Tide pack operation takes no query parameters')
    return self._json(200, tide_tables.change(self.repo, body))


ROUTES = (
    Route('GET', '/api/weather/tides/packs', get_tide_packs),
    Route('GET', '/api/weather/tides/day', get_tide_day),
    Route('POST', '/api/weather/tides/packs', post_tide_packs),
    Route('POST', '/api/weather/same/analyze', partial(post_same_analyze, path='/api/weather/same/analyze')),
    Route('GET', '/api/weather/status', partial(get_status, path='/api/weather/status')),
    Route('GET', '/api/weather/stations', partial(get_stations, path='/api/weather/stations')),
    Route('GET', '/api/weather/alerts', partial(get_alerts, path='/api/weather/alerts')),
    Route('GET', '/api/weather/recording/status', partial(get_recording_status, path='/api/weather/recording/status')),
    Route('GET', '/api/weather/recording/sessions', partial(get_recording_sessions, path='/api/weather/recording/sessions')),
    Route('GET', '/api/weather/recording/export.csv', partial(get_recording_export_csv, path='/api/weather/recording/export.csv')),
    Route('GET', '/api/weather/compare', partial(get_compare, path='/api/weather/compare')),
    Route('GET', '/api/weather/rtl433/status', partial(get_rtl433_status, path='/api/weather/rtl433/status')),
    Route('GET', '/api/weather/readings', partial(get_readings, path='/api/weather/readings')),
    Route('GET', '/api/weather/export.csv', partial(get_readings, path='/api/weather/export.csv')),
    Route('POST', '/api/weather/stations', partial(post_stations, path='/api/weather/stations')),
    Route('POST', '/api/weather/alerts', partial(post_alerts, path='/api/weather/alerts')),
    Route('POST', '/api/weather/readings/manual', partial(post_readings_manual, path='/api/weather/readings/manual')),
    Route('POST', '/api/weather/import/csv', partial(post_import_csv, path='/api/weather/import/csv')),
    Route('POST', '/api/weather/import/weewx', partial(post_import_weewx, path='/api/weather/import/weewx')),
    Route('POST', '/api/weather/ecowitt/read', partial(post_ecowitt_read, path='/api/weather/ecowitt/read')),
    Route('POST', '/api/weather/recording/start', partial(post_recording_start, path='/api/weather/recording/start')),
    Route('POST', '/api/weather/recording/stop', partial(post_recording_stop, path='/api/weather/recording/stop')),
    Route('POST', '/api/weather/rtl433/start', partial(post_rtl433_start, path='/api/weather/rtl433/start')),
    Route('POST', '/api/weather/rtl433/stop', partial(post_rtl433_stop, path='/api/weather/rtl433/stop')),
    Route('POST', '/api/weather/rtl433/save', partial(post_rtl433_save, path='/api/weather/rtl433/save')),
)
