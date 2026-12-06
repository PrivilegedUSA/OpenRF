"""Existing survey HTTP handlers, extracted from the private API dispatcher."""
from ..request_errors import RequestValidationError
from functools import partial
from ..router import Route
import json
from urllib.parse import parse_qs
from urllib.parse import urlparse
from ..survey_waypoints import waypoints_geojson

def get_survey_waypoints(self, body, path):
    return self._json(200, self.repo.list_waypoints())


def get_survey_waypoints_geojson(self, body, path):
    query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
    if set(query) != {'session_id'} or len(query['session_id']) != 1:
        return self._error(400, 'Specify one investigation ID to export waypoints')
    ident = query['session_id'][0]
    if not ident.isascii() or not ident.isdecimal() or not 1 <= len(ident) <= 10:
        return self._error(400, 'Invalid investigation ID')
    session_id = int(ident)
    if not any(row['id'] == session_id for row in self.repo.sessions()):
        return self._error(404, 'Investigation not found')
    result = self.repo.list_waypoints(session_id=session_id, limit=100000)
    if len(result['waypoints']) > 100000 or result['truncated']:
        return self._error(409, 'Too many waypoints for this export')
    raw = json.dumps(waypoints_geojson(result['waypoints'], session_id), ensure_ascii=False, indent=2).encode('utf-8')
    return self._send(200, raw, 'application/geo+json; charset=utf-8',
        {'Content-Disposition': f'attachment; filename="openrf-survey-waypoints-{session_id}.geojson"'})


def get_observations(self, body, path):
    return self._json(200, {'observations': self.repo.list_observations()})


def get_sessions(self, body, path):
    return self._json(200, {'sessions': self.repo.sessions()})


def get_captures(self, body, path):
    return self._json(200, {'captures': self.repo.captures()})


def get_stats(self, body, path):
    return self._json(200, self.repo.stats())


def post_survey_waypoints(self, body, path):
    return self._json(201, {'waypoint': self.repo.record_waypoint(body)})


def post_observations(self, body, path):
    # Do not let a manual browser entry falsely claim a measured hardware source.
    body['source'] = 'MANUAL'
    body['source_device'] = 'Manual browser entry'
    return self._json(201, self.repo.add_observation(body))


def post_sessions(self, body, path):
    if set(body) - {'name', 'receiver_plan', 'site_label', 'objective', 'field_notes'}:
        raise RequestValidationError('Unknown investigation creation field')
    plan = {k: v for k, v in body.items() if k != 'name'}
    return self._json(201, self.repo.begin_session(body.get('name'), **plan))


def post_demo_load(self, body, path):
    return self._json(200, {'created': self.repo.load_demo()})


def post_demo_clear(self, body, path):
    return self._json(200, {'removed': self.repo.clear_demo()})



def get_session_report(self, body, route_match):
    from ..reports import investigation_report
    import json
    from urllib.parse import parse_qs
    from ..reports import report_html
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    # Only read-only session reports; no arbitrary path lookup or stored
    # report file in the app/project tree. GET does not mutate a session.
    suffix = path[len('/api/reports/sessions/'):]
    ident, dot, kind = suffix.partition('.')
    if not dot or kind not in ('json', 'html') or not ident.isascii() or not ident.isdecimal() or len(ident) > 12:
        return self._error(404, 'Unknown report format')
    try:
        session_id = int(ident)
        if not 1 <= session_id <= 2_147_483_647:
            raise RequestValidationError('Invalid report selection')
        query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
        if set(query) - {'include_demo', 'include_coordinates', 'download'} or any(
            len(v) != 1 or v[0] not in ('0', '1') for v in query.values()):
            return self._error(400, 'Unsupported report options')
        if kind == 'json' and query.get('download', ['0'])[0] == '0':
            pass  # JSON always downloads, no behavior difference.
        snapshot = self.repo.session_report_snapshot(
            session_id,
            include_demo=query.get('include_demo', ['0'])[0] == '1',
            include_coordinates=query.get('include_coordinates', ['0'])[0] == '1')
        if snapshot is None:
            return self._error(404, 'Investigation not found')
        result = investigation_report(snapshot)
        name = f'openrf-investigation-{session_id}.{kind}'
        disposition = 'attachment' if kind == 'json' or query.get('download', ['0'])[0] == '1' else 'inline'
        raw = (json.dumps(result, ensure_ascii=False, indent=2).encode('utf-8')
               if kind == 'json' else report_html(result))
        mime = 'application/json; charset=utf-8' if kind == 'json' else 'text/html; charset=utf-8'
        return self._send(200, raw, mime, {'Content-Disposition': f'{disposition}; filename="{name}"'})
    except RequestValidationError:
        return self._error(400, 'Invalid report selection')


def get_export_geojson(self, body):
    import json
    from ..storage import to_geojson
    raw = json.dumps(to_geojson(self.repo.list_observations()), ensure_ascii=False, indent=2).encode('utf-8')
    return self._send(200, raw, 'application/geo+json; charset=utf-8', {'Content-Disposition': 'attachment; filename="openrf-observations.geojson"'})


def get_export_csv(self, body):
    from ..storage import to_csv
    raw = ('\ufeff' + to_csv(self.repo.list_observations())).encode('utf-8')
    return self._send(200, raw, 'text/csv; charset=utf-8', {'Content-Disposition': 'attachment; filename="openrf-observations.csv"'})


def post_session_plan(self, body, route_match):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    ident = path[len('/api/sessions/'):-len('/plan')]
    if not ident.isascii() or not ident.isdecimal() or not 1 <= len(ident) <= 10:
        raise RequestValidationError('Invalid investigation ID')
    return self._json(200, {'session': self.repo.update_session_plan(int(ident), body)})


def post_session_stop(self, body, route_match):
    from urllib.parse import urlparse
    path = urlparse(self.path).path
    ident = path.split('/')[3]
    if not ident.isascii() or not ident.isdecimal() or len(ident) > 10:
        raise RequestValidationError('Invalid investigation ID')
    session_id = int(ident)
    return self._json(200, {'stopped': self.repo.stop_session(session_id)})

ROUTES = (
    Route('GET', '/api/survey/waypoints', partial(get_survey_waypoints, path='/api/survey/waypoints')),
    Route('GET', '/api/survey/waypoints.geojson', partial(get_survey_waypoints_geojson, path='/api/survey/waypoints.geojson')),
    Route('GET', '/api/observations', partial(get_observations, path='/api/observations')),
    Route('GET', '/api/sessions', partial(get_sessions, path='/api/sessions')),
    Route('GET', '/api/captures', partial(get_captures, path='/api/captures')),
    Route('GET', '/api/stats', partial(get_stats, path='/api/stats')),
    Route('POST', '/api/survey/waypoints', partial(post_survey_waypoints, path='/api/survey/waypoints'), requires_object=True),
    Route('POST', '/api/observations', partial(post_observations, path='/api/observations'), requires_object=True),
    Route('POST', '/api/sessions', partial(post_sessions, path='/api/sessions'), requires_object=True),
    Route('POST', '/api/demo/load', partial(post_demo_load, path='/api/demo/load'), requires_object=True),
    Route('POST', '/api/demo/clear', partial(post_demo_clear, path='/api/demo/clear'), requires_object=True),
    Route('GET', '/api/reports/sessions/.*', get_session_report, pattern=True),
    Route('GET', '/api/export.geojson', get_export_geojson),
    Route('GET', '/api/export.csv', get_export_csv),
    Route('POST', '/api/sessions/(?:.*/)?plan', post_session_plan, pattern=True, requires_object=True),
    Route('POST', '/api/sessions/(?:.*/)?stop', post_session_stop, pattern=True, requires_object=True),
)
