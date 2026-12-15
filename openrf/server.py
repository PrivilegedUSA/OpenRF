"""Loopback-only OpenRF API and local web interface; no third-party Python packages."""
from __future__ import annotations

import argparse
import json
import logging
import secrets
import signal
import socket
import sqlite3
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from . import __version__, medical_id, browser_password, browser_sessions, browser_policy, browser_users, browser_bootstrap
from .router import Router
from .static_resources import STATIC_RESOURCES, read_resource
from .request_errors import RequestValidationError
from .optional_features import OptionalFeatures, disabled_features
from .response_security import response_policy, send_security_headers
from .local_auth import REALM, authorized, new_token, private_get, credential_path, publish_token, remove_token
from .routes import surveillance as surveillance_routes, hardware as hardware_routes, deletions as deletion_routes
from .routes import weather as weather_routes, system as system_routes
from .routes import emergency as emergency_routes
from .routes import navigation as navigation_routes
from .routes import cameras as cameras_routes
from .routes import radio as radio_routes
from .routes import maps as maps_routes
from .routes import survey as survey_routes
from .routes import cellular as cellular_routes
from .routes import mesh as mesh_routes
from .routes import bluetooth as bluetooth_routes
from .routes import sdr as sdr_routes
from .routes import network as network_routes
from .routes import library as library_routes
from .routes import journal as journal_routes
from .routes import animals as animal_routes
from .routes import automation as automation_routes
from .routes import vault as vault_routes
from .vault_records import strict_json as strict_vault_json
from .serial_access import safe_weather_serial_query
from .offline_maps import MapExists, MapBusy
from .map_areas import AreaError
from .topographic_download import TopographicJobs
from .trip_maps import TripMapJobs
from .hardware import enumerate_serial_ports
from .sdr_capture import SdrCaptureManager
from .radio import RadioReceiver
from .ham_scan import HamScan
from .ham_aprs import AprsReceiver
from .ham_audio import HamAudioReceiver
from .ham_live import HamLiveReceiver
from .mesh import MeshManager
from .animal_tracking.positions import ingest as ingest_animal_position
from .animal_tracking.telemetry import ingest as ingest_animal_telemetry
from .meshcore_radio import MeshCoreManager
from .reticulum_lan import ReticulumManager
from .bluetooth_files import BluetoothFileManager
from .field_hotspot import HotspotManager
from . import camera_jobs, national_alpr, national_traffic
from .storage import Repository
from .weather import WeatherStore, WeatherError
from .weather_rtl433 import WeatherRtl433Manager
from .weather_serial import WeatherSerialReceipts
from .weather_recording import WeatherRecorder
from .emergency import EmergencyStore
from .survival_library import Library as SurvivalLibrary
from .survival_sharing import Sharing as SurvivalSharing
from . import survival_education
from .survival_migration import Migration as SurvivalMigration
from .survival_kiwix import KiwixReader
from .survival_catalog import Catalog as SurvivalCatalog
from .survival_downloads import Downloads as SurvivalDownloads
from .restore import exclusive_lock as restore_exclusive_lock
from .breadcrumbs import BreadcrumbStore
from .offline_trails import TrailStore
from .sensor_connections import ScanReceiptStore, BleScanReceiptStore

from .surveillance import SurveillanceStore, PreviewSlots
from .surveillance_recording import RecordingManager
from .surveillance_motion import MotionHistory
from .surveillance_live_motion import LiveMotionService
from .surveillance_schedules import SurveillanceSchedules

STATIC_DIR = Path(__file__).resolve().parent / 'static'
DEFAULT_DB = Path.home() / '.local' / 'share' / 'openrf' / 'openrf.sqlite3'
ROUTER = Router((*weather_routes.ROUTES, *system_routes.ROUTES,
    *emergency_routes.ROUTES, *navigation_routes.ROUTES, *cameras_routes.ROUTES, *radio_routes.ROUTES, *maps_routes.ROUTES, *survey_routes.ROUTES, *cellular_routes.ROUTES, *mesh_routes.ROUTES, *bluetooth_routes.ROUTES, *sdr_routes.ROUTES, *network_routes.ROUTES, *surveillance_routes.ROUTES, *hardware_routes.ROUTES, *deletion_routes.ROUTES, *library_routes.ROUTES, *journal_routes.ROUTES, *animal_routes.ROUTES, *automation_routes.ROUTES, *vault_routes.ROUTES))


# Log only registered API domain names, never arbitrary user-controlled path segments.
_LOG_API_DOMAINS = frozenset(route.path.split('/')[2] for route in (
    *ROUTER.routes.values(), *(route for route, _ in ROUTER.patterns)))


# Retain incomplete shutdowns even if the caller drops its server reference.
# The OS releases the advisory lock when the owning process exits.
_incomplete_shutdowns = set()
_incomplete_shutdowns_guard = threading.Lock()


class OpenRFHTTPServer(ThreadingHTTPServer):
    request_drain_timeout = 4.0

    def __init__(self, *args, **kwargs):
        # BaseServer may call server_close itself after a bind failure.
        self._close_lock = threading.Lock()
        self._closed = False
        self._pending_cleanup = []
        self._request_condition = threading.Condition()
        self._accepting_requests = True
        self._active_requests = 0
        self.request_stop = threading.Event()
        self._live_streams = set()
        super().__init__(*args, **kwargs)

    def process_request(self, request, client_address):
        # Reserve a slot before launching the thread, including requests that
        # have been accepted but whose handler has not started yet.
        with self._request_condition:
            if self._accepting_requests:
                self._active_requests += 1
                try:
                    super().process_request(request, client_address)
                except BaseException:
                    self._active_requests -= 1
                    self._request_condition.notify_all()
                    raise
                return
        self.shutdown_request(request)

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            with self._request_condition:
                self._live_streams.discard(request)
                self._active_requests -= 1
                self._request_condition.notify_all()

    def register_live_stream(self, request):
        """Register a deliberately long-lived preview transport for shutdown."""
        with self._request_condition:
            if not self._accepting_requests:
                return False
            self._live_streams.add(request)
            return True

    def _drain_requests(self):
        with self._request_condition:
            self._accepting_requests = False
            self.request_stop.set()
            streams = tuple(self._live_streams)
        # Live previews are not finite downloads. Interrupt their transports
        # to unblock a stalled write, while other admitted requests may finish.
        for stream in streams:
            try:
                stream.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass  # the handler may already have closed its socket
        # ThreadingHTTPServer uses daemon request threads. Closing the listener
        # does not close their connected sockets or stop an active handler.
        super().server_close()
        with self._request_condition:
            return self._request_condition.wait_for(
                lambda: self._active_requests == 0, timeout=self.request_drain_timeout)

    def _retain_incomplete_shutdown(self):
        if getattr(self, 'recovery_lock', None) is not None:
            with _incomplete_shutdowns_guard:
                _incomplete_shutdowns.add(self)

    @staticmethod
    def _cleanup(name, action):
        try:
            if action() is False:
                logging.warning('OpenRF %s worker still active after shutdown wait', name)
                return False
            return True
        except Exception as exc:
            # Exception messages and tracebacks can contain private paths or credentials.
            logging.warning('OpenRF %s cleanup failed (%s); manual retry may be needed', name, type(exc).__name__)
            return False

    def handle_error(self, request, client_address):
        # Avoid BaseServer's default traceback and peer address logging.
        exc = sys.exc_info()[1]
        logging.warning('OpenRF HTTP handler failed (%s)', type(exc).__name__)

    def server_close(self):
        with self._close_lock:
            # Do not close dependencies while a handler may still use them or
            # start a new managed job. A subsequent close can retry the drain.
            if not self._drain_requests():
                self._retain_incomplete_shutdown()
                logging.warning('OpenRF HTTP requests still active; service cleanup deferred; retry close or stop the process')
                return False
            if not self._closed:
                self._closed = True
                # Stop producers before dependencies in the established order.
                for name in ('personal_vault', 'animal_monitor', 'trip_monitor', 'field_schedule_monitor', 'automation_scheduler', 'survival_education', 'survival_migration', 'survival_sharing',
                             'survival_downloads', 'survival_catalog', 'survival_reader', 'coverage_transfers',
                             'cellular_catalog',
                             'mesh_monitor', 'surveillance_schedules', 'surveillance_previews',
                             'surveillance_live_motion', 'surveillance_recordings', 'weather_recorder'):
                    manager = getattr(self, name, None)
                    if manager is not None:
                        self._pending_cleanup.append((name, manager.close))
                hotspot = getattr(self, 'hotspot_manager', None)
                if hotspot is not None:
                    def stop_hotspot():
                        if hotspot.state_file.exists():
                            hotspot.stop({}, internal=True)
                    self._pending_cleanup.append(('hotspot_manager', stop_hotspot))
                for name in ('camera_import_manager', 'topo_jobs', 'trip_map_jobs',
                             'national_traffic_manager', 'national_alpr_manager',
                             'ham_live', 'ham_audio', 'ham_aprs', 'ham_scan', 'radio_receiver',
                             'mesh_manager', 'meshcore_manager', 'reticulum_manager',
                             'bluetooth_file_manager', 'sdr_captures', 'weather_receiver'):
                    manager = getattr(self, name, None)
                    if manager is not None:
                        self._pending_cleanup.append((name, manager.close))
            try:
                # Retry only unsuccessful cleanup actions on a subsequent close.
                # A still-running surveillance producer can use the recorder.
                # Keep that dependency open until both producers have stopped.
                pending = []
                for name, action in self._pending_cleanup:
                    blocked = (name == 'surveillance_recordings' and any(
                        producer in ('surveillance_schedules', 'surveillance_live_motion')
                        for producer, _ in pending))
                    blocked = blocked or (name == 'radio_receiver' and any(
                        producer == 'ham_scan' for producer, _ in pending))
                    blocked = blocked or (name in ('mesh_manager', 'meshcore_manager', 'reticulum_manager') and any(
                        producer == 'mesh_monitor' for producer, _ in pending))
                    if blocked or not self._cleanup(name, action):
                        pending.append((name, action))
                self._pending_cleanup = pending
                lock = getattr(self, 'recovery_lock', None)
                if lock is not None and self._pending_cleanup:
                    self._retain_incomplete_shutdown()
                    logging.warning('OpenRF database recovery lock retained: cleanup incomplete; retry close or stop the process')
                elif lock is not None:
                    del self.recovery_lock
                    def release_lock():
                        lock.__exit__(None, None, None)
                    self._cleanup('database recovery lock', release_lock)
                    with _incomplete_shutdowns_guard:
                        _incomplete_shutdowns.discard(self)
            finally:
                super().server_close()
            return not self._pending_cleanup


class Handler(BaseHTTPRequestHandler):
    server_version = 'OpenRF/' + __version__

    @property
    def repo(self):
        return self.server.repository

    def _send(self, status, raw: bytes, mime: str, extra_headers: dict | None = None, cache_control='no-store'):
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(raw)))
        self.send_header('Cache-Control', cache_control)
        # Only successful HTML documents need path-dependent permissions.
        path = urlparse(self.path).path if status == 200 and mime.split(';', 1)[0].strip().lower() == 'text/html' else ''
        send_security_headers(self, response_policy(path, mime, status))
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        try:
            self.end_headers()
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # A client closed the connection (e.g. tab reload). The response
            # cannot be delivered; do not turn this into a second HTTP error.
            self.close_connection = True

    def log_request(self, code='-', size='-'):
        # Do not expose private identifiers, search queries, attachment tokens or GPS in logs.
        try:
            path = urlparse(getattr(self, 'path', '')).path
        except ValueError:
            path = ''
        if path.startswith('/api/'):
            domain = path.split('/')[2]
            category = '/api/' + domain if domain in _LOG_API_DOMAINS else '/api/unknown'
        else:
            category = '/static' if path.startswith('/static/') else '/'
        method = getattr(self, 'command', None)
        if method not in ('GET', 'POST', 'DELETE', 'HEAD', 'OPTIONS', 'PUT', 'PATCH'):
            method = 'OTHER'
        self.log_message('%s %s %s %s', method, category, str(code), str(size))

    def log_error(self, format, *args):
        # BaseHTTPRequestHandler includes raw malformed request lines and
        # unsupported method names in error messages. Keep the numeric status
        # in log_request, but never echo the parser's raw text into diagnostics.
        self.log_message('HTTP request rejected or interrupted')

    def _json(self, status: int, obj):
        raw = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        self._send(status, raw, 'application/json; charset=utf-8')

    def _error(self, status, message, error_code=None):
        self._json(status, {'error': message, **({'error_code': error_code} if error_code else {})})

    def _allowed_host(self):
        # Prevent DNS-rebinding attacks; only loopback access is intended.
        hosts = self.headers.get_all('Host', [])
        if len(hosts) != 1:
            return False
        host = hosts[0].lower()
        return host in {f'localhost:{self.server.server_port}', f'127.0.0.1:{self.server.server_port}', f'[::1]:{self.server.server_port}'}

    def _allowed_origin(self):
        origins = self.headers.get_all('Origin', [])
        return not origins or (len(origins) == 1 and origins[0].lower() == 'http://' + self.headers.get('Host', '').lower())

    def _same_origin_request(self):
        sites = self.headers.get_all('Sec-Fetch-Site', [])
        return self._allowed_origin() and (not sites or (len(sites) == 1 and sites[0] in ('same-origin', 'none')))

    def _external_owner_navigation(self):
        # Only a real top-level GET navigation to the owner shell/login, never
        # fetch, an embedded document, a form POST or Open-mode auto sign-in.
        return (self.command == 'GET' and self.server.browser_sessions is not None
                and self.server.browser_mode in ('personal', 'shared')
                and self.headers.get_all('Sec-Fetch-Site', []) in (['cross-site'], ['same-site'])
                and self.headers.get_all('Sec-Fetch-Mode', []) == ['navigate']
                and self.headers.get_all('Sec-Fetch-Dest', []) == ['document']
                and self._allowed_origin())

    def _require_local_auth(self):
        token = self.server.admin_token
        if token is None or authorized(self.headers, token):
            return True
        sessions = self.server.browser_sessions
        if sessions is not None:
            principal = sessions.principal(self.headers)
            if principal is not None:
                if principal[1] != 'administrator':
                    if self.command == 'GET' and self._request_path() in ('/', '/index.html'):
                        self._send(303, b'', 'text/plain', {'Location': '/profile'})
                    else:
                        self._error(403, 'Restricted account cannot access owner services')
                    return False
                if self.command == 'GET' or self._browser_form_origin():
                    return True
                self._error(403, 'Same-origin session request required')
                return False
            self.close_connection = True
            if self.command == 'GET' and self._request_path() in ('/', '/index.html'):
                self._send(303, b'', 'text/plain', {'Location': '/login'})
            else:
                self._error(401, 'OpenRF owner sign-in required')
            return False
        self.close_connection = True
        # Basic challenge supports normal navigation, images, media and downloads;
        # command-line clients can send a Bearer header instead.
        self._send(401, b'OpenRF local authentication required.', 'text/plain; charset=utf-8',
                   {'WWW-Authenticate': f'Basic realm="{REALM}", charset="UTF-8"'})
        return False

    def _browser_form_origin(self):
        origins = self.headers.get_all('Origin', [])
        sites = self.headers.get_all('Sec-Fetch-Site', [])
        return (not sites or sites == ['same-origin']) and (
            origins == ['http://' + self.headers.get('Host', '').lower()]
            or (sites == ['same-origin'] and origins in ([], ['null'])))

    def _browser_session_post(self, path):
        sessions = self.server.browser_sessions
        if sessions is None:
            return self._error(404, 'Native owner login not configured')
        if not self._browser_form_origin() or self.path != path:
            return self._error(403, 'Same-origin owner form required')
        lengths = self.headers.get_all('Content-Length', [])
        if (len(lengths) != 1 or not lengths[0].isascii() or not lengths[0].isdigit()
                or len(lengths[0]) > 4 or not 1 <= int(lengths[0]) <= 4096
                or self.headers.get_all('Transfer-Encoding', [])
                or self.headers.get_all('Content-Type', []) != ['application/x-www-form-urlencoded']):
            return self._error(400, 'Invalid owner form')
        self.connection.settimeout(5)
        raw = self.rfile.read(int(lengths[0]))
        if len(raw) != int(lengths[0]):
            return self._error(400, 'Incomplete owner form')
        if path == '/account':
            return self._account_change(sessions, raw)
        if path == '/users':
            return self._users_change(sessions, raw)
        if path == '/profile':
            return self._profile_change(sessions, raw)
        if path == '/login' and self.server.browser_setup is not None:
            return self._setup_owner(sessions, raw)
        username = 'owner'
        if path == '/login' and self.server.browser_mode == 'shared':
            form = sessions.shared_form(raw, ('username', 'password'))
            username = form['username'] if form else ''
            value = form['password'] if form else None
        else:
            value = sessions.form(raw, login=path == '/login')
        if value is None:
            if (path == '/login' and self.server.browser_mode != 'open'
                    and sessions.expired_login_form(raw, shared=self.server.browser_mode == 'shared')):
                return self._send(303, b'', 'text/plain', {'Location': '/login?expired=1'})
            return self._error(403, 'Invalid owner form token')
        if path in ('/logout', '/lock'):
            if path == '/lock' and self.server.browser_mode == 'open':
                return self._error(403, 'Locking requires Personal mode')
            cookie = sessions.revoke(self.headers)
            return self._send(303, b'', 'text/plain', {'Location': '/login?locked=1' if path == '/lock' else '/login', 'Set-Cookie': cookie})
        if path == '/session-activity':
            if not sessions.activity(self.headers):
                return self._error(401, 'Owner session expired')
            return self._send(200, b'', 'text/plain')
        if self.server.browser_mode == 'open':
            return self._error(403, 'Open mode does not accept credential forms')
        with self.server.browser_credential_lock:
            # Recheck mode under the same lock used by credential changes.
            if self.server.browser_mode == 'open':
                return self._error(403, 'Open mode does not accept credential forms')
            if username == 'owner':
                verifier = self.server.browser_pin if browser_policy.is_pin(value) else self.server.browser_password
                lane = 'pin' if browser_policy.is_pin(value) else 'password'
                role = 'administrator' if self._credential_attempt(lane, lambda: verifier is not None and verifier.verify_password(value)) else None
            elif self.server.browser_mode == 'shared' and self.server.browser_users is not None:
                role = self._credential_attempt('restricted', lambda: self.server.browser_users.authenticate(username, value))
            else:
                role = None
            if role is None:
                return self._send(303, b'', 'text/plain', {'Location': '/login?failed=1'})
            cookie = sessions.issue(self.headers, (username, role))
        return self._send(303, b'', 'text/plain', {'Location': '/' if role == 'administrator' else '/profile', 'Set-Cookie': cookie})

    def _credential_attempt(self, lane, verify):
        throttle = self.server.browser_throttle
        return throttle.run(lane, verify) if throttle is not None else verify()

    def _setup_owner(self, sessions, raw):
        with self.server.browser_credential_lock:
            grant = self.server.browser_setup
            if grant is None or self.server.browser_password is not None:
                return self._error(403, 'Owner setup already completed')
            data = sessions.shared_form(raw, ('code', 'name', 'password', 'confirm'))
            if data is None:
                return self._error(403, 'Invalid setup form')
            def failure(message):
                return self._send(200, sessions.setup_page(message), 'text/html; charset=utf-8')
            if not grant.permits(data['code']):
                return failure('Setup code not accepted. If expired or blocked, restart the explicit setup command.')
            if data['password'] != data['confirm']:
                return failure('Passwords do not match.')
            path = self.server.browser_password_file
            try:
                name = browser_policy.validate_device_name(data['name'])
                browser_password.validate_password(data['password'])
                browser_policy.save_device_name(path.with_suffix('.name'), name)
                self.server.browser_password = browser_password.provision(path, data['password'])
            except (ValueError, UnicodeError):
                return failure('Choose a valid device name and password of at least 12 characters.')
            grant.consume()
            self.server.browser_setup = None
            self.server.browser_device_name = name
            sessions.revoke_all()
            sessions.form_token = secrets.token_urlsafe(32)
            return self._send(303, b'', 'text/plain', {'Location': '/login'})

    def _account_change(self, sessions, raw):
        data = sessions.account_form(raw)
        with self.server.browser_credential_lock:
            if sessions.principal(self.headers) != ('owner', 'administrator'):
                return self._error(403, 'Owner session required') if sessions.valid(self.headers) else self._error(401, 'Owner session expired')
            path = self.server.browser_password_file
            if path is None or self.server.browser_password is None:
                return self._error(403, 'Owner credential management unavailable')
            if data is None:
                return self._error(403, 'Invalid owner account form')
            def failure(message):
                return self._send(200, sessions.account_page(self.server.browser_pin is not None,
                    self.server.browser_mode == 'open', message, shared_mode=self.server.browser_mode == 'shared'), 'text/html; charset=utf-8')
            if not self._credential_attempt('password', lambda: self.server.browser_password.verify_password(data['current'])):
                return failure('Owner password not accepted. Check it or wait before retrying.')
            pin_path, _ = browser_policy.paths(path)
            try:
                if data['action'] == 'remove-pin':
                    browser_policy.clear_pin(pin_path)
                    self.server.browser_pin = None
                elif data['new'] != data['confirm']:
                    return failure('New credentials do not match. Try again.')
                elif data['action'] == 'pin':
                    self.server.browser_pin = browser_policy.provision_pin(pin_path, data['new'])
                else:
                    self.server.browser_password = browser_password.provision(path, data['new'])
            except (ValueError, UnicodeError):
                return failure('Invalid new credential. Use a 4–10 digit non-obvious PIN or a password of at least 12 characters.')
            sessions.revoke_all()
            cookie = sessions.revoke(self.headers)
            return self._send(303, b'', 'text/plain', {'Location': '/login', 'Set-Cookie': cookie})

    def _users_change(self, sessions, raw):
        with self.server.browser_credential_lock:
            if sessions.principal(self.headers) != ('owner', 'administrator'):
                return self._error(403, 'Owner session required')
            users = self.server.browser_users
            path = self.server.browser_password_file
            if users is None or path is None or self.server.browser_password is None:
                return self._error(403, 'Local account management unavailable')
            # Exact field sets, no extra role or identity parameters accepted.
            variants = {
                'mode': ('mode',), 'open': ('confirmation',), 'name': ('name',), 'idle': ('minutes',), 'dim': ('minutes',), 'create': ('username', 'role', 'new', 'confirm'),
                'reset': ('username', 'new', 'confirm'), 'role': ('username', 'role'),
                'delete': ('username',),
            }
            data = None
            for action, fields in variants.items():
                candidate = sessions.shared_form(raw, ('action', 'current', *fields))
                if candidate and candidate['action'] == action:
                    data = candidate
                    break
            if data is None:
                return self._error(403, 'Invalid local account form')
            def failure(message):
                return self._send(200, sessions.users_page(users.listing(), self.server.browser_mode, message, **self._device_security_settings()), 'text/html; charset=utf-8')
            if not self._credential_attempt('password', lambda: self.server.browser_password.verify_password(data['current'])):
                return failure('Owner password not accepted. Check it or wait before retrying.')
            try:
                if data['action'] == 'name':
                    browser_policy.save_device_name(path.with_suffix('.name'), data['name'])
                    self.server.browser_device_name = data['name']
                    return self._send(303, b'', 'text/plain', {'Location': '/users'})
                if data['action'] in ('idle', 'dim'):
                    raw_minutes = data['minutes']
                    if not raw_minutes.isascii() or not raw_minutes.isdigit() or len(raw_minutes) > 3 or not 0 <= int(raw_minutes) <= 120:
                        return failure('Choose whole minutes from 0 to 120.')
                    minutes = int(raw_minutes)
                    if data['action'] == 'dim':
                        browser_policy.save_idle_minutes(path.with_suffix('.dim'), minutes)
                        self.server.browser_dim_minutes = minutes
                        return self._send(303, b'', 'text/plain', {'Location': '/users'})
                    browser_policy.save_idle_minutes(path.with_suffix('.idle'), minutes)
                    self.server.browser_idle_minutes = minutes
                    sessions.configure_idle(0 if self.server.browser_mode == 'open' else minutes * 60)
                    return self._send(303, b'', 'text/plain', {'Location': '/login', 'Set-Cookie': sessions.revoke(self.headers)})
                if data['action'] in ('mode', 'open'):
                    if data['action'] == 'open' and data['confirmation'] != 'OPEN':
                        return failure('Type OPEN to confirm password-free local access.')
                    mode = 'open' if data['action'] == 'open' else data['mode']
                    if mode not in ('personal', 'shared') and not (mode == 'open' and data['action'] == 'open'):
                        return failure('Choose Personal or Shared, or use the separate Open mode confirmation.')
                    idle = browser_policy.load_idle_minutes(path.with_suffix('.idle'))
                    browser_policy.save_mode(browser_policy.paths(path)[1], mode)
                    self.server.browser_mode = mode
                    self.server.browser_idle_minutes = idle
                    sessions.configure_idle(0 if mode == 'open' else idle * 60)
                    return self._send(303, b'', 'text/plain', {'Location': '/login', 'Set-Cookie': sessions.revoke(self.headers)})
                if data.get('new') != data.get('confirm'):
                    return failure('Passwords do not match.')
                users.change(data['action'], data['username'], data.get('role', ''), data.get('new', ''))
                sessions.revoke_user(data['username'])
            except (ValueError, UnicodeError) as exc:
                return failure(str(exc))
            return self._send(303, b'', 'text/plain', {'Location': '/users'})

    def _device_security_settings(self):
        return dict(device_name=self.server.browser_device_name, idle_minutes=self.server.browser_idle_minutes, dim_minutes=self.server.browser_dim_minutes)

    def _profile_change(self, sessions, raw):
        with self.server.browser_credential_lock:
            principal = sessions.principal(self.headers)
            users = self.server.browser_users
            if not principal or principal[1] != 'standard' or users is None or self.server.browser_mode != 'shared':
                return self._error(403, 'Standard user session required')
            data = sessions.shared_form(raw, ('current', 'new', 'confirm'))
            if data is None:
                return self._error(403, 'Invalid profile form')
            def failure(message):
                return self._send(200, sessions.profile_page(principal, message), 'text/html; charset=utf-8')
            if self._credential_attempt('restricted', lambda: users.authenticate(principal[0], data['current'])) != 'standard':
                return failure('Current password not accepted. Check it or wait before retrying.')
            if data['new'] != data['confirm']:
                return failure('Passwords do not match.')
            try:
                users.change('reset', principal[0], password=data['new'])
            except (ValueError, UnicodeError) as exc:
                return failure(str(exc))
            sessions.revoke_user(principal[0])
            return self._send(303, b'', 'text/plain', {'Location': '/login', 'Set-Cookie': sessions.revoke(self.headers)})

    def send_response(self, code, message=None):
        # Streaming routes also call this directly. Once a response has begun,
        # a second status line would corrupt the transport.
        self._response_started = True
        return super().send_response(code, message)

    def _request_boundary(self, action):
        self._response_started = False
        try:
            action()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            self.close_connection = True
        except (RequestValidationError, AreaError, WeatherError) as exc:
            self._boundary_error(400, str(exc))
        except (MapBusy, MapExists) as exc:
            self._boundary_error(409, str(exc))
        except Exception as exc:
            # Never print exception text, a traceback, request data or peer details.
            logging.warning('OpenRF request failed (%s)', type(exc).__name__)
            self._boundary_error(500, 'Internal server error')

    def _boundary_error(self, status, message):
        self.close_connection = True
        if not self._response_started:
            self._error(status, message)

    def _request_path(self):
        try:
            return urlparse(self.path).path
        except ValueError as exc:
            raise RequestValidationError('Invalid request target') from exc

    def _decode_body(self):
        if self.headers.get('Content-Type', '').split(';',1)[0].strip().lower() != 'application/json':
            raise RequestValidationError('Content-Type must be application/json')
        try:
            length = int(self.headers.get('Content-Length', '0'))
        except ValueError as exc:
            raise RequestValidationError('Invalid Content-Length') from exc
        request_path = self._request_path()
        max_size = ROUTER.json_limit(request_path)
        if length < 1 or length > max_size:
            raise RequestValidationError(f'JSON request must be 1–{max_size} bytes')
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise RequestValidationError('Incomplete JSON request')
        try:
            return strict_vault_json(raw) if request_path == '/api/vault' else json.loads(raw)
        except (UnicodeDecodeError, ValueError, RecursionError) as exc:
            raise RequestValidationError('Malformed JSON') from exc

    def do_GET(self):
        return self._request_boundary(self._handle_get)

    def _handle_get(self):
        if not self._allowed_host():
            return self._error(HTTPStatus.FORBIDDEN, 'Loopback-only service')
        path = self._request_path()
        if path == '/session-status':
            if self.path != path or not self._same_origin_request():
                return self._error(403, 'Session status request not allowed')
            sessions = self.server.browser_sessions
            if sessions is None or not sessions.valid(self.headers):
                return self._error(401, 'Owner session expired')
            return self._send(200, b'', 'text/plain')
        if path in ('/users', '/profile'):
            sessions = self.server.browser_sessions
            if self.path != path or not self._same_origin_request() or any(v in ('iframe', 'frame', 'object', 'embed') for v in self.headers.get_all('Sec-Fetch-Dest', [])):
                return self._error(403, 'Local account request not allowed')
            with self.server.browser_credential_lock:
                principal = sessions.principal(self.headers) if sessions else None
                if principal is None:
                    return self._send(303, b'', 'text/plain', {'Location': '/login'})
                if path == '/profile':
                    if principal[1] not in ('standard', 'guest') or self.server.browser_mode != 'shared':
                        return self._error(403, 'Restricted account required')
                    return self._send(200, sessions.profile_page(principal), 'text/html; charset=utf-8')
                if principal != ('owner', 'administrator') or self.server.browser_users is None:
                    return self._error(403, 'Owner session required')
                return self._send(200, sessions.users_page(self.server.browser_users.listing(), self.server.browser_mode, **self._device_security_settings()), 'text/html; charset=utf-8')
        if path == '/account':
            sessions = self.server.browser_sessions
            if self.path != path or not self._same_origin_request() or any(v in ('iframe', 'frame', 'object', 'embed') for v in self.headers.get_all('Sec-Fetch-Dest', [])):
                return self._error(403, 'Owner account request not allowed')
            if sessions is None or not sessions.valid(self.headers):
                return self._send(303, b'', 'text/plain', {'Location': '/login'})
            if sessions.principal(self.headers) != ('owner', 'administrator') or self.server.browser_password_file is None:
                return self._error(403, 'Owner credential management unavailable')
            return self._send(200, sessions.account_page(self.server.browser_pin is not None, self.server.browser_mode == 'open', shared_mode=self.server.browser_mode == 'shared'), 'text/html; charset=utf-8')
        if path == '/login':
            sessions = self.server.browser_sessions
            if sessions is None:
                return self._error(404, 'Native owner login not configured')
            if (self.path not in ('/login', '/login?failed=1', '/login?locked=1', '/login?expired=1') or not (self._same_origin_request() or self._external_owner_navigation())
                    or any(v in ('iframe', 'frame', 'object', 'embed') for v in self.headers.get_all('Sec-Fetch-Dest', []))):
                return self._error(403, 'Owner login request not allowed')
            with self.server.browser_credential_lock:
                if self.server.browser_setup is not None:
                    return self._send(200, sessions.setup_page(), 'text/html; charset=utf-8')
            principal = sessions.principal(self.headers)
            signed_in = principal is not None
            if signed_in and principal[1] != 'administrator':
                return self._send(303, b'', 'text/plain', {'Location': '/profile'})
            if self.server.browser_mode == 'open' and not signed_in:
                if self.path != '/login' or self.headers.get_all('Sec-Fetch-Dest', []) not in ([], ['document']):
                    return self._error(403, 'Open mode requires local browser navigation')
                with self.server.browser_credential_lock:
                    if self.server.browser_mode != 'open':
                        return self._send(303, b'', 'text/plain', {'Location': '/login'})
                    return self._send(303, b'', 'text/plain', {'Location': '/', 'Set-Cookie': sessions.issue(self.headers)})
            medical_enabled = False
            if not signed_in:
                try:
                    medical_enabled = medical_id.listing(self.repo)['enabled']
                except (ValueError, OSError, sqlite3.Error):
                    pass
            return self._send(200, sessions.page(signed_in, self.path.endswith('?failed=1'), pin_enabled=self.server.browser_pin is not None, open_mode=self.server.browser_mode == 'open', locked=self.path.endswith('?locked=1'), medical_enabled=medical_enabled, shared_mode=self.server.browser_mode == 'shared', device_name=self.server.browser_device_name, dim_minutes=self.server.browser_dim_minutes, expired=self.path.endswith('?expired=1')), 'text/html; charset=utf-8')
        # A single inert, explicitly enabled, loopback-only emergency document.
        if path == medical_id.PUBLIC_PATH:
            if self.path != medical_id.PUBLIC_PATH or not self._same_origin_request():
                return self._error(403, 'Medical ID request not allowed')
            if any(value in ('iframe', 'frame', 'object', 'embed')
                   for value in self.headers.get_all('Sec-Fetch-Dest', [])):
                return self._error(403, 'Medical ID cannot be embedded')
            raw = medical_id.document(self.repo, public=True)
            if raw is None:
                return self._error(404, 'Medical ID not available')
            return self._send(200, raw, 'text/html; charset=utf-8')
        if not self._same_origin_request() and (path.startswith('/api/') or (path in ('/', '/index.html') and not self._external_owner_navigation())):
            return self._error(403, 'Cross-origin API requests are not allowed')
        # A privileged document must never be loaded as an embedded reader.
        if path in ('/', '/index.html') and any(
                value in ('iframe', 'frame', 'object', 'embed')
                for value in self.headers.get_all('Sec-Fetch-Dest', [])):
            return self._error(403, 'OpenRF administration cannot be embedded')
        if private_get(path) and not self._require_local_auth():
            return
        if ROUTER.dispatch('GET', path, self):
            return
        resource = STATIC_RESOURCES.get(path)
        if resource is None:
            return self._error(404, 'Not found')
        try:
            if resource.override:
                try:
                    raw = read_resource(self.server.map_asset_directory, resource.override)
                except OSError:
                    raw = read_resource(STATIC_DIR, resource.file)
            else:
                raw = read_resource(STATIC_DIR, resource.file)
        except OSError:
            if resource.override:
                return self._error(503, 'Local MapLibre runtime missing')
            return self._error(500, 'Static resource missing or unreadable')
        if path in ('/', '/index.html') and self.server.browser_sessions is not None and self.server.browser_sessions.valid(self.headers):
            csrf = self.server.browser_sessions.form_token.encode('ascii')
            controls = (b'<details class="header-account-menu"><summary aria-label="My Account" title="My Account"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><circle cx="12" cy="6" r="5"/><path d="M2.5 23v-2.8a9.5 9.5 0 0 1 19 0V23z"/></svg></summary><div class="header-account-panel"><strong>My Account</strong>')
            if self.server.browser_password_file is not None:
                controls += b'<a class="btn outline" href="/account">Password &amp; PIN settings</a>'
            if self.server.browser_users is not None:
                controls += b'<a class="btn outline" href="/users">Security &amp; users</a>'
            if self.server.browser_mode in ('personal', 'shared'):
                controls += (b'<form id="owner-lock-form" method="post" action="/lock"><input type="hidden" name="csrf" value="' + csrf + b'"><button class="btn outline" type="submit">Lock device</button></form>'
                             b'<form method="post" action="/logout"><input type="hidden" name="csrf" value="' + csrf + b'"><button class="btn outline" type="submit">Sign out</button></form>'
                             b'<script src="/static/owner-lock.js" defer></script>')
            else:
                controls += (b'<p>Open mode: no sign-in required.</p><form id="owner-lock-form" data-session-mode="open" hidden><input type="hidden" name="csrf" value="' + csrf + b'"></form>')
            controls += b'</div></details>'
            if self.server.browser_mode == 'open':
                controls += b'<script src="/static/owner-lock.js" defer></script>'
            raw = raw.replace(b'<!-- OWNER_SESSION_LINK -->', controls)
        return self._send(200, raw, resource.mime, cache_control=resource.cache_control)

    def do_POST(self):
        return self._request_boundary(self._handle_post)

    def _handle_post(self):
        if self._allowed_host() and self._request_path() in ('/login', '/logout', '/lock', '/session-activity', '/account', '/users', '/profile'):
            return self._browser_session_post(self._request_path())
        if not self._allowed_host() or not self._same_origin_request():
            return self._error(HTTPStatus.FORBIDDEN, 'Cross-origin requests are not allowed')
        path = self._request_path()
        if not self._require_local_auth():
            return
        if ROUTER.dispatch('POST', path, self, stage='early'):
            return
        body = self._decode_body()
        if ROUTER.dispatch('POST', path, self, body):
            return
        if not isinstance(body, dict):
            raise RequestValidationError('Expected a JSON object')
        self._error(404, 'Not found')

    def do_DELETE(self):
        return self._request_boundary(self._handle_delete)

    def _handle_delete(self):
        if not self._allowed_host() or not self._same_origin_request():
            return self._error(HTTPStatus.FORBIDDEN, 'Cross-origin requests are not allowed')
        path = self._request_path()
        if not self._require_local_auth():
            return
        if not ROUTER.dispatch('DELETE', path, self):
            return self._error(404, 'Not found')




def create_server(repository: Repository | Path, port: int = 8765, *, require_auth: bool = True) -> ThreadingHTTPServer:
    server = OpenRFHTTPServer(('127.0.0.1', port), Handler)
    try:
        server.admin_token = new_token() if require_auth else None
        server.browser_password = None
        server.browser_setup = None
        server.browser_throttle = None
        server.browser_sessions = None
        server.browser_credential_lock = threading.Lock()
        server.browser_password_file = None
        server.browser_pin = None
        server.browser_users = None
        server.browser_mode = 'personal'
        server.browser_device_name = 'OpenRF'
        server.browser_idle_minutes = 10
        server.browser_dim_minutes = 0
        server.journal_capture_key = secrets.token_bytes(32)
        # For the normal launcher, acquire before Repository initializes or writes.
        database = repository.path if isinstance(repository, Repository) else Path(repository).expanduser()
        lock = restore_exclusive_lock(database)
        lock.__enter__()
        server.recovery_lock = lock
        if not isinstance(repository, Repository):
            repository = Repository(database)
        _initialize_server(server, repository)
    except BaseException:
        server.server_close()
        raise
    return server


def _initialize_server(server, repository):
    server.repository = repository
    from .automation_scheduler import StorageScheduler
    server.automation_scheduler = StorageScheduler(repository)
    from .trip_planning import TripMonitor
    server.trip_monitor = TripMonitor(repository)
    from .field_schedule import ScheduleMonitor
    server.field_schedule_monitor = ScheduleMonitor(repository)
    from .animal_tracking.alerts import AnimalMonitor
    server.animal_monitor = AnimalMonitor(repository)
    from .personal_vault import PersonalVault
    server.personal_vault = PersonalVault(repository.path)
    server.optional_features = features = OptionalFeatures(server, disabled_features())
    def open_mesh_history():
        from .mesh_history import MeshHistory
        return MeshHistory.separate(repository.path)
    features.initialize('mesh_history', open_mesh_history)
    features.initialize('surveillance_store', lambda: SurveillanceStore(repository.path))
    features.initialize('surveillance_previews', PreviewSlots, dependencies=('surveillance_store',))
    def open_recordings():
        manager = RecordingManager(repository.path)
        manager.preview_stopper = server.surveillance_previews.stop_camera
        return manager
    features.initialize('surveillance_recordings', open_recordings,
                        dependencies=('surveillance_store', 'surveillance_previews'))
    features.initialize('surveillance_motion', lambda: MotionHistory(server.surveillance_recordings),
                        dependencies=('surveillance_recordings',))
    features.initialize('surveillance_live_motion', lambda: LiveMotionService(repository.path, server.surveillance_recordings),
                        dependencies=('surveillance_recordings',))
    features.initialize('surveillance_schedules', lambda: SurveillanceSchedules(repository.path, server.surveillance_store, server.surveillance_recordings),
                        dependencies=('surveillance_recordings', 'surveillance_motion', 'surveillance_live_motion'))
    server.surveillance_probe_lock = threading.BoundedSemaphore(1)
    server.weather_store = WeatherStore(repository.path)
    server.emergency_store = EmergencyStore(repository.path)
    def open_library():
        library = SurvivalLibrary(repository.path.parent / 'survival-library.sqlite3')
        return library, KiwixReader(library)
    features.initialize('survival_library', open_library,
                        attributes=('survival_library', 'survival_reader'))
    features.initialize('survival_education', survival_education.Education)
    # Sharing is integral to changing library storage safely. A programming
    # or unexpected initialization failure must not be silently ignored.
    server.survival_sharing = SurvivalSharing(server.survival_library) if server.survival_library is not None else None
    features.initialize('survival_migration', lambda: SurvivalMigration(server.survival_library),
                        dependencies=('survival_library',))
    features.initialize('survival_catalog', lambda: SurvivalCatalog(server.survival_library),
                        dependencies=('survival_library',))
    features.initialize('survival_downloads', lambda: SurvivalDownloads(server.survival_library),
                        dependencies=('survival_library', 'survival_catalog'))
    server.breadcrumb_store = BreadcrumbStore(repository.path)
    server.trail_store = TrailStore(repository.path.parent / 'imported-trails.sqlite3')
    server.map_directory = repository.path.parent / 'maps'
    server.map_lock = threading.Lock()
    server.terrain_directory = server.map_directory / 'terrain-hgt'
    server.terrain_lock = threading.Lock()
    features.initialize('topo_jobs', lambda: TopographicJobs(server.map_directory, server.map_lock))
    features.initialize('trip_map_jobs', lambda: TripMapJobs(server.map_directory, server.map_lock))
    server.elevation_lock = threading.Lock()
    server.map_asset_directory = repository.path.parent / 'assets'
    server.wifi_scan_lock = threading.Lock()
    server.wifi_connection_lock = threading.Lock()
    server.scan_receipts = ScanReceiptStore()
    server.ble_scan_lock = threading.Lock()
    server.ble_receipts = BleScanReceiptStore()
    server.ble_scan_last = float('-inf')
    server.wifi_scan_last = float("-inf")
    server.serial_lock = threading.Lock()
    server.serial_last_probe = None
    server.receiver_start_lock = threading.Lock()
    features.initialize('sdr_captures', lambda: SdrCaptureManager(repository.path.parent / 'sdr-captures'))
    features.initialize('weather_receiver', WeatherRtl433Manager)
    server.weather_serial_receipts = WeatherSerialReceipts()
    features.initialize('radio_receiver', RadioReceiver)
    features.initialize('ham_scan', lambda: HamScan(server.radio_receiver), dependencies=('radio_receiver',))
    features.initialize('ham_aprs', AprsReceiver)
    features.initialize('ham_audio', HamAudioReceiver)
    features.initialize('ham_live', HamLiveReceiver)
    server.messaging_port_lock = threading.RLock()
    features.initialize('mesh_manager', lambda: MeshManager(history_path=repository.path.parent / 'mesh-history.sqlite3',
        position_sink=(lambda scope, packet: (ingest_animal_telemetry if packet['decoded'].get('portnum') in ('TELEMETRY_APP', 67) else ingest_animal_position)(repository, scope, packet)) if server.admin_token else None))
    features.initialize('meshcore_manager', MeshCoreManager)
    features.initialize('reticulum_manager', lambda: ReticulumManager(repository.path.parent / 'reticulum'))
    server.weather_recorder = WeatherRecorder(server.weather_store, ports=enumerate_serial_ports,
        serial_snapshot=lambda port: safe_weather_serial_query(server, port, snapshot=True))
    features.initialize('bluetooth_file_manager', BluetoothFileManager)
    server.hotspot_manager = HotspotManager(repository.path.parent / 'field-network')
    features.initialize('camera_import_manager', lambda: camera_jobs.ImportManager(repository))
    features.initialize('national_alpr_manager', lambda: national_alpr.UpdateManager(repository))
    features.initialize('national_traffic_manager', lambda: national_traffic.UpdateManager(repository))
    from .mesh_monitor import MeshMonitor, SnapshotCoordinator
    from .mesh_dashboard import dashboard
    def open_public_reticulum():
        from .public_mesh import PublicMeshDirectory, fetch_reticulum, normalize_reticulum
        return PublicMeshDirectory(repository.path.parent / 'public-reticulum.json', fetch_reticulum, normalizer=normalize_reticulum, provider='REPMAP', max_cache_age=7*86400)
    def open_public_meshtastic():
        from .public_mesh import PublicMeshDirectory, fetch_meshtastic, normalize_meshtastic
        return PublicMeshDirectory(repository.path.parent / 'public-meshtastic.json', fetch_meshtastic, normalizer=normalize_meshtastic, provider='MeshMap.net', max_cache_age=7*86400)
    def open_public_mesh():
        from .public_mesh import PublicMeshDirectory
        return PublicMeshDirectory(repository.path.parent / 'public-meshcore.json')
    def open_cellular_catalog():
        from .cellular_catalog import Catalog
        return Catalog(repository.path.parent / 'cellular-reference.sqlite3')
    def open_coverage_transfers():
        from .coverage_transfer import Manager as CoverageTransferManager
        return CoverageTransferManager(repository.path.parent / 'fcc-coverage')
    features.initialize('public_reticulum', open_public_reticulum)
    features.initialize('public_meshtastic', open_public_meshtastic)
    features.initialize('cellular_catalog', open_cellular_catalog)
    features.initialize('coverage_transfers', open_coverage_transfers,
                        dependencies=('cellular_catalog',))
    features.initialize('public_mesh', open_public_mesh)
    server.mesh_snapshot = SnapshotCoordinator(lambda: dashboard(server.mesh_manager, server.meshcore_manager, server.reticulum_manager))
    features.initialize('mesh_monitor', lambda: MeshMonitor(server.mesh_history, server.mesh_snapshot),
                        dependencies=('mesh_history',))
    features.seal()


def main():
    parser = argparse.ArgumentParser(description='OpenRF Linux Edition — local investigation dashboard')
    parser.add_argument('--port', type=int, default=8765, help='Local HTTP port (default 8765)')
    parser.add_argument('--db', type=Path, default=DEFAULT_DB, help='Local SQLite database path')
    parser.add_argument('--setup-browser-web', action='store_true', help='Explicit first-run browser setup with a one-time terminal code')
    parser.add_argument('--setup-browser-password', action='store_true', help='Choose a reusable local browser password if not configured')
    parser.add_argument('--reset-browser-password', action='store_true', help='Replace browser password as the local Linux owner')
    pin_options = parser.add_mutually_exclusive_group()
    pin_options.add_argument('--set-browser-pin', action='store_true', help='Set optional local PIN interactively')
    pin_options.add_argument('--clear-browser-pin', action='store_true', help='Remove optional local PIN')
    parser.add_argument('--browser-mode', choices=('personal', 'open', 'shared'), help='Persist local browser security mode')
    parser.add_argument('--browser-idle-minutes', type=int, help='Persist Personal browser idle timeout in minutes (0 disables; default 10)')
    args = parser.parse_args()
    if args.browser_idle_minutes is not None and not 0 <= args.browser_idle_minutes <= 120:
        parser.error('--browser-idle-minutes must be between 0 and 120')
    if args.setup_browser_web and (args.setup_browser_password or args.reset_browser_password or args.set_browser_pin or args.clear_browser_pin or args.browser_mode or args.browser_idle_minutes is not None):
        parser.error('Use --setup-browser-web alone on an unconfigured device')
    if args.reset_browser_password and (args.set_browser_pin or args.browser_mode is not None):
        parser.error('Reset restores Personal mode and removes PIN; configure other options separately')
    if not 1 <= args.port <= 65535:
        parser.error('--port must be between 1 and 65535')
    server = create_server(args.db, port=args.port)
    repo = server.repository
    token_path = credential_path(server.server_port)
    previous_sigterm = signal.getsignal(signal.SIGTERM)
    published = False
    try:
        password_file = browser_password.password_path(token_path)
        server.browser_password_file = password_file
        server.browser_setup = None
        interactive = sys.stdin.isatty() and sys.stderr.isatty()
        if (args.setup_browser_web or args.setup_browser_password or args.reset_browser_password or args.set_browser_pin or args.clear_browser_pin or args.browser_mode or args.browser_idle_minutes is not None) and not interactive:
            parser.error('Browser password setup/reset requires an interactive terminal')
        pin_file, mode_file = browser_policy.paths(password_file)
        idle_file = password_file.with_suffix('.idle')
        if args.reset_browser_password:
            browser_policy.save_idle_minutes(idle_file, 10)
        if args.browser_idle_minutes is not None:
            browser_policy.save_idle_minutes(idle_file, args.browser_idle_minutes)
        idle_minutes = browser_policy.load_idle_minutes(idle_file)
        server.browser_idle_minutes = idle_minutes
        server.browser_device_name = browser_policy.load_device_name(password_file.with_suffix('.name'))
        server.browser_dim_minutes = browser_policy.load_dim_minutes(password_file.with_suffix('.dim'))
        # Explicit OS-owner reset is also recovery from an unreadable verifier.
        if not args.reset_browser_password:
            server.browser_password = browser_password.load(password_file)
            server.browser_mode = browser_policy.load_mode(mode_file)
            if not args.clear_browser_pin:
                server.browser_pin = browser_policy.load_pin(pin_file)
            if server.browser_password is None and (server.browser_pin is not None or server.browser_mode in ('open', 'shared')):
                raise ValueError('Owner password missing; explicit reset required')
        throttle_file = password_file.with_suffix('.attempts.json')
        if args.reset_browser_password:
            # Force the safer mode before replacing any secret; interrupted recovery cannot enable Open mode.
            browser_policy.save_mode(mode_file, 'personal')
            browser_policy.clear_pin(pin_file)
            server.browser_password = browser_password.prompt_retry(password_file)
            server.browser_throttle = browser_bootstrap.LoginThrottle.recover(throttle_file)
        else:
            try:
                server.browser_throttle = browser_bootstrap.LoginThrottle(throttle_file)
            except (OSError, ValueError, TypeError, OverflowError):
                parser.error('Cannot read private login protection record. Stop OpenRF and use --reset-browser-password as the local OS owner.')
            if args.setup_browser_web:
                if server.browser_password is not None:
                    parser.error('Owner already configured; use My Account or explicit password recovery')
                server.browser_setup = browser_bootstrap.SetupGrant()
            elif server.browser_password is None and interactive:
                server.browser_password = browser_password.prompt_retry(password_file)
        if args.clear_browser_pin:
            browser_policy.clear_pin(pin_file)
        if args.set_browser_pin:
            server.browser_pin = browser_policy.prompt_pin(pin_file)
        if args.browser_mode:
            if args.browser_mode == 'open' and input('Open mode allows anyone on this local OS/browser to use the owner console. Type OPEN to confirm: ') != 'OPEN':
                raise ValueError('Open mode not confirmed')
            browser_policy.save_mode(mode_file, args.browser_mode)
            server.browser_mode = args.browser_mode
        if server.browser_password is not None or server.browser_setup is not None:
            server.browser_users = browser_users.BrowserUsers(password_file.with_suffix('.users.json'))
            server.browser_sessions = browser_sessions.BrowserSessions(server.server_port, 0 if server.browser_mode == 'open' else idle_minutes * 60)
        publish_token(token_path, server.admin_token)
        published = True
        # The Electron child launcher stops only the backend process it owns.
        # HTTPServer.shutdown must run on another thread than serve_forever.
        def stop_on_sigterm(_signum, _frame):
            threading.Thread(target=server.shutdown, daemon=True).start()
        signal.signal(signal.SIGTERM, stop_on_sigterm)
        from .valhalla_startup import ensure_existing_valhalla
        print('Valhalla: '+ensure_existing_valhalla(), flush=True)
        print(f'OpenRF v{__version__} — http://localhost:{args.port}')
        print(f'Private database: {repo.path}')
        if server.browser_setup is not None:
            print('One-time browser setup code (expires in 15 minutes): ' + server.browser_setup.code, flush=True)
            print(f'Open http://localhost:{args.port}/login to configure the owner.', flush=True)
        elif server.browser_password is not None:
            print('OpenRF browser mode: ' + server.browser_mode + (' (PIN enabled)' if server.browser_pin is not None else ''), flush=True)
        else:
            print(f'Non-interactive launch without browser password; developer credential file: {token_path}', flush=True)
            print('For normal browser testing, start interactively once to choose a reusable password.', flush=True)
        print('Loopback only; press Ctrl+C to stop. On-demand Linux Wi-Fi scans require a visible compatible adapter; RTL-SDR scans are user-triggered, bounded and require compatible Linux-visible hardware.', flush=True)
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        print('\nShutting down OpenRF...')
    finally:
        try:
            # Remove before releasing the listener so a replacement process
            # cannot publish on this port during our credential cleanup.
            if published:
                remove_token(token_path, server.admin_token)
        finally:
            try:
                server.server_close()
            finally:
                signal.signal(signal.SIGTERM, previous_sigterm)

if __name__ == '__main__':
    main()
