"""Loopback-only OpenRF API and local web interface; no third-party Python packages."""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import signal
import tempfile
import sqlite3
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, unquote, quote, parse_qs

from . import __version__
from .offline_maps import (available_maps, tile_bytes, import_map, remove_map,
                           MapNotFound, MapExists, MapBusy, TileMissing, MAX_IMPORT_BYTES)
from .map_areas import (list_areas, get_area, save_area, remove_area, area_geojson, area_tile_manifest, build_subset, AreaError)
from .tile_archive import import_xyz_zip, TileArchiveError, MAX_ZIP_BYTES
from .topographic_download import TopographicJobs, TopoError
from .trip_maps import TripMapJobs, TripMapError, estimate_trip
from .route_elevation import profile as terrain_profile, ElevationError
from .terrain_hgt import (list_tiles as list_terrain_tiles, install as import_terrain_hgt,
                          remove as remove_terrain_hgt, TerrainError, SIZES as HGT_SIZES)
from . import vector_maps
from .hardware import status_report, enumerate_serial_ports, serial_port_diagnostics
from .readiness import readiness_report
from .hardware_manager import manager_report
from .sdr import capability_report as sdr_capability_report
from .sdr_capture import SdrCaptureManager, CaptureError
from .radio import RadioReceiver, RadioError
from .ham_transceiver import inspect_interfaces, receive_inputs
from . import ham_operating, ham_aprs_plan, ham_cat, ham_bluetooth
from .ham_scan import HamScan
from .ham_aprs import AprsReceiver
from .ham_audio import HamAudioReceiver
from .ham_live import HamLiveReceiver
from .mesh import MeshManager, MeshError
from .mesh import validate_send as validate_mesh_send
from .meshcore_radio import MeshCoreManager, MeshCoreError
from .reticulum_lan import ReticulumManager, ReticulumError, rnode_readiness
from .reticulum_lan import validate_message as validate_lxmf_message
from .bluetooth_files import BluetoothFileManager, BluetoothFileError
from .mesh_connections import connection_report
from .wifi_halow import status_report as halow_status_report
from .halow_diagnostics import diagnostic_report as halow_diagnostic_report, HaLowDiagnosticError
from .field_network import readiness_report as field_network_readiness_report
from .field_hotspot import HotspotManager, HotspotError
from .offline_navigation_readiness import (readiness_report as offline_navigation_readiness_report,
                                           route_coverage_report)
from . import camera_jobs, camera_catalog, chirp_channels, national_alpr, national_traffic, camera_routes
from .sdr_survey import capture_sites_geojson
from .routing import local_route, local_status, RouteUnavailable, RouteError
from .gnss import read_local_gpsd
from .geocoding import (search as address_search, provider as geocoder_provider,
                       configuration_status as geocoder_status, save_maptiler_key,
                       GeocoderUnavailable, GeocoderError)
from .drivers.wifi_nmcli import scan_once, WifiScanUnavailable
from .wifi_connect import wifi_status, list_wifi, connect_wifi, WifiConnectionError
from .drivers.ble_bluez import scan_once as ble_scan_once, BleScanUnavailable
from .drivers.serial_openrf import query_port, SerialSensorError
from .storage import Repository, to_csv, to_geojson
from .weather import WeatherStore, WeatherError
from .weather_rtl433 import WeatherRtl433Manager, WeatherReceiverError
from .weather_serial import WeatherSerialReceipts, WeatherSerialError, query_weather_port
from .weather_recording import WeatherRecorder, WeatherRecordingError
from .emergency import EmergencyStore
from .survival_library import Library as SurvivalLibrary
from .survival_sharing import Sharing as SurvivalSharing
from . import survival_portable, survival_ai, survival_models, survival_education, survival_ai_history
from .survival_migration import Migration as SurvivalMigration
from . import survival_documents as documents
from .survival_kiwix import KiwixReader
from .survival_catalog import Catalog as SurvivalCatalog
from .survival_downloads import Downloads as SurvivalDownloads
from .emergency_packs import STARTER_PACK
from .emergency_sos import compose_draft
from .emergency_protocol import compose as compose_checkin_frame, compose_ack, parse as parse_checkin_frame
from .emergency_dashboard import build_dashboard
from .device_survival import (report as device_survival_report, power_status as device_power_status,
                              storage_status as device_storage_status)
from .emergency_backup import create as make_emergency_backup, inspect as inspect_emergency_backup, available as backup_crypto_available
from .restore import exclusive_lock as restore_exclusive_lock
from .breadcrumbs import BreadcrumbStore
from .offline_trails import TrailStore
from .reports import investigation_report, report_html
from .survey_waypoints import waypoints_geojson
from .sensor_connections import (connections, ScanReceiptStore, BleScanReceiptStore,
    verified_wifi_observation, verified_ble_observation, browser_location_details)

from .surveillance import SurveillanceStore, SurveillanceError, PreviewSlots, capability_report, probe_camera, validate_usb_device, usb_candidates, usb_audio_candidates, usb_ptz_controls, set_usb_ptz
from .surveillance_recording import RecordingManager
from .surveillance_motion import MotionHistory
from .surveillance_live_motion import LiveMotionService
from .surveillance_schedules import SurveillanceSchedules

STATIC_DIR = Path(__file__).resolve().parent / 'static'
DEFAULT_DB = Path.home() / '.local' / 'share' / 'openrf' / 'openrf.sqlite3'


class OpenRFHTTPServer(ThreadingHTTPServer):
    def server_close(self):
        if getattr(self, "survival_education", None) is not None:
            self.survival_education.close()
        if getattr(self, "survival_migration", None) is not None:
            self.survival_migration.close()
        if getattr(self, "survival_sharing", None) is not None:
            self.survival_sharing.close()
        if getattr(self, "survival_downloads", None) is not None:
            self.survival_downloads.close()
        if getattr(self, "survival_reader", None) is not None:
            self.survival_reader.close()
        if hasattr(self, "coverage_transfers"):
            self.coverage_transfers.close()
        if hasattr(self, "mesh_monitor"):
            self.mesh_monitor.close()
        if hasattr(self, "surveillance_schedules"):
            self.surveillance_schedules.close()
        if hasattr(self, "surveillance_previews"):
            self.surveillance_previews.close()
        if hasattr(self, "surveillance_live_motion"):
            self.surveillance_live_motion.close()
        if hasattr(self, "surveillance_recordings"):
            self.surveillance_recordings.close()
        if hasattr(self, 'weather_recorder'):
            self.weather_recorder.close()
        if hasattr(self, 'hotspot_manager') and self.hotspot_manager.state_file.exists():
            try:
                self.hotspot_manager.stop({}, internal=True)
            except (HotspotError, OSError) as exc:
                logging.warning('OpenRF-owned hotspot cleanup needs manual retry: %s', type(exc).__name__)
        if hasattr(self, 'national_traffic_manager'):
            self.national_traffic_manager.close()
        if hasattr(self, 'national_alpr_manager'):
            self.national_alpr_manager.close()
        if hasattr(self, 'ham_live'):
            self.ham_live.close()
        if hasattr(self, 'ham_audio'):
            self.ham_audio.close()
        if hasattr(self, 'ham_aprs'):
            self.ham_aprs.close()
        if hasattr(self, 'ham_scan'):
            self.ham_scan.close()
        if hasattr(self, 'radio_receiver'):
            self.radio_receiver.close()
        if hasattr(self, 'mesh_manager'):
            self.mesh_manager.close()
        if hasattr(self, 'meshcore_manager'):
            self.meshcore_manager.close()
        if hasattr(self, 'reticulum_manager'):
            self.reticulum_manager.close()
        if hasattr(self, 'bluetooth_file_manager'):
            self.bluetooth_file_manager.close()
        if hasattr(self, 'sdr_captures'):
            self.sdr_captures.close()
        if hasattr(self, 'weather_receiver'):
            self.weather_receiver.close()
        if hasattr(self,'recovery_lock'):
            self.recovery_lock.__exit__(None,None,None)
            del self.recovery_lock
        super().server_close()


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
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self' https://unpkg.com; style-src 'self' https://unpkg.com 'unsafe-inline'; connect-src 'self' https://tiles.openfreemap.org https://unpkg.com https://*.openfreemap.org https://basemap.nationalmap.gov; img-src 'self' data: blob: https://*.openfreemap.org https://basemap.nationalmap.gov; font-src 'self' data: https://*.openfreemap.org; frame-src https: http://127.0.0.1:*; worker-src 'self' blob:")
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
        path = urlparse(self.path).path
        category = '/api/' + path.split('/')[2] if path.startswith('/api/') else '/static' if path.startswith('/static/') else '/'
        self.log_message('%s %s %s %s', self.command, category, str(code), str(size))

    def _json(self, status: int, obj):
        raw = json.dumps(obj, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
        self._send(status, raw, 'application/json; charset=utf-8')

    def _error(self, status, message, error_code=None):
        self._json(status, {'error': message, **({'error_code': error_code} if error_code else {})})

    def _allowed_host(self):
        # Prevent DNS-rebinding attacks; only loopback access is intended.
        host = self.headers.get('Host', '').lower()
        return host in {f'localhost:{self.server.server_port}', f'127.0.0.1:{self.server.server_port}', f'[::1]:{self.server.server_port}'}

    def _allowed_origin(self):
        origin = self.headers.get('Origin')
        return not origin or origin.lower() in {f'http://localhost:{self.server.server_port}', f'http://127.0.0.1:{self.server.server_port}'}

    def _decode_body(self):
        if self.headers.get('Content-Type', '').split(';',1)[0].strip().lower() != 'application/json':
            raise ValueError('Content-Type must be application/json')
        length = int(self.headers.get('Content-Length', '0'))
        request_path = urlparse(self.path).path
        max_size = 25*1024*1024 if request_path == '/api/emergency/backup/inspect' else (300000 if request_path == '/api/radio/profiles/import' else (200000 if request_path == '/api/emergency/packs/install' else (24576 if request_path == '/api/emergency/library' else 16384)))
        if request_path == '/api/radio/aprs/import':
            max_size = 200000  # Bounded 32 KiB TNC2 text plus JSON escaping.
        if request_path == '/api/reticulum/send':
            max_size = 180000  # One Base64-encoded 128 KiB LXMF attachment.
        if request_path == '/api/reticulum/files/send':
            max_size = 2850000  # Explicit Base64-encoded 2 MiB Resource transfer.
        if request_path in ('/api/weather/import/csv', '/api/weather/import/weewx'):
            max_size = 190000  # At most 160 kB UTF-8 text plus JSON escaping.
        if request_path == '/api/bluetooth/send':
            max_size = 2850000  # Explicit Base64-encoded 2 MiB Classic RFCOMM file.
        if request_path == '/api/cellular/coverage/downloads/trip-plan':
            max_size = 1500000  # Bounded full planned route, never uploaded externally.
        if request_path == '/api/navigation/trails/import':
            max_size = 750000  # One explicitly chosen GPX file, capped again during parsing.
        if request_path in ('/api/emergency/survival-library/sharing/start','/api/emergency/survival-library/portable/export','/api/emergency/survival-library/portable/restore','/api/emergency/survival-library/migration/preview','/api/emergency/survival-library/migration/start'):
            max_size = 512*1024
        if request_path == '/api/emergency/survival-library/ai/history/save':
            max_size = 512*1024
        if length < 1 or length > max_size:
            raise ValueError(f'JSON request must be 1–{max_size} bytes')
        raw = self.rfile.read(length)
        try:
            return json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError('Malformed JSON') from exc

    def do_GET(self):
        if not self._allowed_host():
            return self._error(HTTPStatus.FORBIDDEN, 'Loopback-only service')
        path = urlparse(self.path).path
        if path.startswith('/api/') and (not self._allowed_origin() or self.headers.get('Sec-Fetch-Site') == 'cross-site'):
            return self._error(403, 'Cross-origin API requests are not allowed')
        if path == '/api/surveillance/audio-devices':
            return self._json(200, usb_audio_candidates())
        if path == '/api/surveillance/usb-devices':
            return self._json(200, {'devices': usb_candidates(), 'note': 'Local Linux device enumeration only; no camera streams opened.'})
        if path == '/api/surveillance':
            return self._json(200, {'schedules': self.server.surveillance_schedules.status(),
                                    'cameras': self.server.surveillance_store.list(),
                                    'capabilities': capability_report(),
                                    'recordings': self.server.surveillance_recordings.list(),
                                    'storage': self.server.surveillance_recordings.storage(),
                                    'motion': self.server.surveillance_motion.history(),
                                    'live_motion': {'status': self.server.surveillance_live_motion.status(),
                                                    'events': self.server.surveillance_live_motion.history()}})
        ptz_query = re.fullmatch(r'/api/surveillance/cameras/([1-9][0-9]{0,9})/ptz', path)
        if ptz_query:
            if urlparse(self.path).query:
                return self._error(400, 'Camera controls do not accept query parameters')
            try:
                source = self.server.surveillance_store.get_source(int(ptz_query.group(1)))
                if source['source'] != 'USB':
                    return self._json(200, {'supported': False, 'controls': {}, 'detail': 'ONVIF / network PTZ is not integrated yet.'})
                return self._json(200, usb_ptz_controls(source['location']))
            except SurveillanceError as exc:
                return self._error(404, str(exc))
        recording_thumb = re.fullmatch(r'/api/surveillance/recordings/([1-9][0-9]{0,9})/thumbnail', path)
        if recording_thumb:
            if (self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin', 'none')
                    or urlparse(self.path).query):
                return self._error(403, 'Thumbnail requires same-origin access')
            try:
                thumbnail = self.server.surveillance_recordings.thumbnail(int(recording_thumb.group(1)))
                content = thumbnail.read_bytes()  # bounded by FFmpeg's 192 px image transform
            except (SurveillanceError, OSError):
                return self._error(404, 'Thumbnail unavailable')
            self.send_response(200)
            self.send_header('Content-Type', 'image/jpeg')
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', 'private, max-age=300')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            self.wfile.write(content)
            return
        recording_file = re.fullmatch(r'/api/surveillance/recordings/([1-9][0-9]{0,9})/file', path)
        if recording_file:
            if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin', 'none') or urlparse(self.path).query not in ('', 'download'):
                return self._error(403, 'Recorded media requires same-origin access')
            try:
                file, mime = self.server.surveillance_recordings.file(int(recording_file.group(1)))
                size = file.stat().st_size
            except (SurveillanceError, OSError):
                return self._error(404, 'Recording unavailable')
            # Support standard browser seeking without ever reading the entire file into RAM.
            byte_range = self.headers.get('Range')
            start, end = 0, size - 1
            if byte_range:
                found = re.fullmatch(r'bytes=([0-9]*)-([0-9]*)', byte_range)
                if not found or not size or (not found.group(1) and not found.group(2)):
                    return self._error(416, 'Invalid media byte range')
                if not found.group(1):
                    suffix = int(found.group(2))
                    if suffix <= 0:
                        return self._error(416, 'Invalid media byte range')
                    start = max(size - suffix, 0)
                else:
                    start = int(found.group(1))
                    end = min(int(found.group(2)), size - 1) if found.group(2) else size - 1
                if start >= size or end < start:
                    return self._error(416, 'Media byte range is unavailable')
            self.send_response(206 if byte_range else 200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(max(end - start + 1, 0)))
            self.send_header('Accept-Ranges', 'bytes')
            if byte_range:
                self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Content-Disposition', f'attachment; filename="{file.name}"' if urlparse(self.path).query == 'download' else f'inline; filename="{file.name}"')
            self.end_headers()
            try:
                with file.open('rb') as stream:
                    stream.seek(start)
                    remaining = end - start + 1
                    while remaining > 0:
                        chunk = stream.read(min(65536, remaining))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            return
        match = re.fullmatch(r'/api/surveillance/cameras/([1-9][0-9]{0,9})/live', path)
        if match:
            if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin', 'none'):
                return self._error(403, 'Camera streams require same-origin navigation')
            if urlparse(self.path).query:
                return self._error(400, 'Live view does not accept query parameters')
            try:
                camera = self.server.surveillance_store.get_source(int(match.group(1)))
            except SurveillanceError as exc:
                return self._error(404, str(exc))
            if not capability_report()['rtsp_mjpeg_preview']:
                return self._error(503, 'FFmpeg is missing')
            shared_usb = None
            if camera['source'] == 'USB':
                shared_usb = self.server.surveillance_recordings.shared_preview(camera['id'])
                if shared_usb is None:
                    with self.server.surveillance_recordings.lock:
                        if camera['id'] in self.server.surveillance_recordings.active:
                            return self._error(409, 'USB recording preview is unavailable; recording is still in progress')
            if not self.server.surveillance_previews.semaphore.acquire(blocking=False):
                return self._error(429, 'Maximum two live previews; close another view first')
            self.send_response(200)
            self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=openrf')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            self.end_headers()
            self.close_connection = True
            try:
                if shared_usb is not None:
                    shared_usb.stream_to(self.wfile)  # same camera capture as USB recording
                else:
                    self.server.surveillance_previews.run(camera['location'], self.wfile, reserved=True, source=camera['source'], camera_id=camera['id'])
            except SurveillanceError:
                pass
            finally:
                if shared_usb is not None:
                    self.server.surveillance_previews.semaphore.release()
            return
        if path.startswith('/api/emergency/attempts/'):
            ident=path.rsplit('/',1)[-1]
            if not ident.isascii() or not ident.isdecimal() or len(ident)>10:
                return self._error(400,'Invalid emergency draft ID')
            try:
                mesh_history=self.server.mesh_manager.messages()
                self.server.emergency_store.refresh_mesh_receipts(mesh_history.get('messages',[]))
            except (MeshError, OSError, sqlite3.Error):
                logging.warning('Could not reconcile emergency Meshtastic routing receipts')
            return self._json(200,{'attempts':self.server.emergency_store.send_attempts(int(ident)),
                                   'note':'Meshtastic routing ACK is NOT recipient reading confirmation. Reticulum remains queue/route status only.'})
        if path == '/api/emergency/outbox':
            return self._json(200,{'entries':self.server.emergency_store.outbox(),
                'note':'Local queue only; entries are NEVER sent automatically.'})
        if path == '/api/navigation/trails':
            return self._json(200,{'trails':self.server.trail_store.list(),
                'note':'User-imported offline GPX geometry only; never verified, live or safe to travel.'})
        if path.startswith('/api/navigation/trails/'):
            parts=path.split('/')
            if len(parts) not in (5,6) or not parts[4].isascii() or not parts[4].isdecimal() or len(parts[4])>10:
                return self._error(400,'Invalid offline trail ID')
            try:
                ident=int(parts[4])
                if len(parts)==5:
                    return self._json(200,self.server.trail_store.get(ident))
                if len(parts)==6 and parts[5]=='geojson':
                    return self._json(200,self.server.trail_store.geojson(ident))
            except ValueError as exc:
                return self._error(404,str(exc))
            return self._error(404,'Unknown offline trail resource')
        if path == '/api/navigation/breadcrumbs':
            return self._json(200,{'sessions':self.server.breadcrumb_store.sessions(),
                'note':'Opt-in browser position history; not live tracking or verified trail mapping.'})
        if path.startswith('/api/navigation/breadcrumbs/'):
            parts=path.split('/')
            if len(parts) not in (5,6) or not parts[4].isascii() or not parts[4].isdecimal() or len(parts[4])>10:
                return self._error(400,'Invalid track ID')
            try:
                ident=int(parts[4])
                if len(parts)==6 and parts[5]=='geojson':
                    return self._json(200,self.server.breadcrumb_store.geojson(ident))
                if len(parts)==6 and parts[5]=='gpx':
                    raw=self.server.breadcrumb_store.gpx(ident).encode('utf-8')
                    return self._send(200,raw,'application/gpx+xml; charset=utf-8',
                        {'Content-Disposition':f'attachment; filename="openrf-breadcrumb-{ident}.gpx"'})
                if len(parts)==5:
                    return self._json(200,self.server.breadcrumb_store.geometry(ident))
            except ValueError as exc:
                return self._error(404,str(exc))
            return self._error(404,'Unknown track resource')
        if path == '/api/emergency/teams':
            return self._json(200,{'members':self.server.emergency_store.team_members(),
                'note':'Saved locally; no location or message is automatically shared with a group.'})
        if path == '/api/emergency/checkins':
            return self._json(200,{'checkins':self.server.emergency_store.checkins(),
                'note':'Locally saved self or secondhand reports, not authenticated live device positions.'})
        if path == '/api/emergency/dashboard':
            store=self.server.emergency_store
            return self._json(200,build_dashboard(store.checkins(),store.inbox_candidates(),
                store.outbox(),store.team_members(),self.server.mesh_manager.status(),
                self.server.reticulum_manager.status()))
        if path == '/api/emergency/device-readiness':
            return self._json(200,device_survival_report(self.server.repository.path))
        if path == '/api/device/power':
            return self._json(200,device_power_status())
        if path == '/api/device/storage':
            if urlparse(self.path).query:
                return self._error(400,'Storage status accepts no query parameters')
            return self._json(200,device_storage_status(self.server.repository.path))
        if path == '/api/emergency/backup/status':
            return self._json(200,{'available':backup_crypto_available(),
                'max_database_bytes':16*1024*1024,'restore_available':False,
                'offline_restore_cli_available':True,
                'restore_preview_command':'python3 -m openrf.restore --preview --backup /path/to/backup.orfbak',
                'restore_command':'python3 -m openrf.restore --backup /path/to/backup.orfbak',
                'scope':'OpenRF primary SQLite database only; not map caches, external radio histories or local files',
                'note':'Mesh node history is stored separately and not included. Encryption requires optional cryptography library. Stop OpenRF fully before CLI restore; a safety copy is retained. Passphrase is never saved.'})
        if path == '/api/emergency/preflight':
            return self._json(200,{'checks':self.server.emergency_store.preflight(),
                'note':'Manual confirmations are local and historical; not proof of live hardware readiness.'})
        if path == '/api/emergency/inbox':
            candidates=self.server.emergency_store.inbox_candidates()
            for candidate in candidates:
                candidate['protocol']=parse_checkin_frame(candidate['body'])
            return self._json(200,{'candidates':candidates,
                'note':'Radio messages require review; no verified person or position.'})
        if path == '/api/emergency/checkins.geojson':
            features=[]
            for row in self.server.emergency_store.checkins():
                if row['latitude'] is None or row['longitude'] is None:
                    continue
                features.append({'type':'Feature','geometry':{'type':'Point',
                    'coordinates':[row['longitude'],row['latitude']]},'properties':{
                    'person':row['person'],'status':row['status'],'source':row['source'],
                    'recorded_utc':row['recorded_utc'],'accuracy_m':row['accuracy_m'],
                    'warning':'Stored reported position; NOT live or independently verified'}})
            return self._json(200,{'type':'FeatureCollection','features':features})
        if path == '/api/emergency/transport-readiness':
            mesh=self.server.mesh_manager.status()
            reticulum=self.server.reticulum_manager.status()
            return self._json(200,{
                'meshtastic':{'ready_for_operator_send':mesh['connected'] and mesh['mode']=='normal',
                              'connected':mesh['connected'],'mode':mesh['mode'],
                              'note':'USB connection is not proof of RF reachability.'},
                'reticulum':{'ready_for_operator_send':reticulum['enabled'],
                             'enabled':reticulum['enabled'],
                             'note':'An enabled Reticulum process is not proof of path or recipient delivery.'},
                'outbox_mode':'MANUAL_SEND_ONLY','automatic_retry':False})
        if path == '/api/emergency/packs/starter':
            raw = json.dumps(STARTER_PACK,ensure_ascii=False,indent=2).encode('utf-8')
            return self._send(200,raw,'application/json; charset=utf-8',
                              {'Content-Disposition':'attachment; filename="openrf-field-readiness-starter.json"'})
        if path in ('/api/emergency/survival-library/document', '/api/emergency/survival-library/document/media'):
            if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin','none'):
                return self._error(403, 'Personal documents require same-origin access')
            library = self.server.survival_library
            if library is None:
                return self._error(503, 'Survival Library unavailable')
            try:
                params = parse_qs(urlparse(self.path).query)
                relative = params.get('file',[''])[0]
                revision = params.get('revision',[''])[0]
                if not re.fullmatch(r'[0-9a-f]{64}',revision):raise ValueError('Refresh document selection')
                if path.endswith('/media'):
                    with documents.indexed(library, relative, revision) as (stream,row,_):
                        mime = documents.MEDIA.get(Path(relative).suffix.lower())
                        if not mime or row['format'] not in ('pdf','audio','video'):
                            raise ValueError('This format is not streamable')
                        if row['format']=='pdf':
                            if stream.read(5)!=b'%PDF-': raise ValueError('Invalid PDF header')
                            stream.seek(0)
                        size = row['size_bytes']
                        header = self.headers.get('Range')
                        try: start,end = documents.byte_range(header,size)
                        except ValueError:
                            return self._send(416,b'', 'text/plain', {'Content-Range':f'bytes */{size}'})
                        self.send_response(206 if header else 200)
                        self.send_header('Content-Type',mime)
                        self.send_header('Content-Length',str(max(0,end-start+1)))
                        self.send_header('Accept-Ranges','bytes')
                        if header: self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
                        self.send_header('Content-Disposition',('attachment' if params.get('download')==['1'] else 'inline')+"; filename*=UTF-8''"+quote(Path(relative).name,safe=''))
                        self.send_header('Content-Security-Policy',"sandbox; default-src 'none'; frame-ancestors 'none'")
                        self.send_header('X-Content-Type-Options','nosniff')
                        self.send_header('X-Frame-Options','DENY')
                        self.send_header('Cross-Origin-Resource-Policy','same-origin')
                        self.send_header('Referrer-Policy','no-referrer')
                        self.send_header('Cache-Control','no-store')
                        self.end_headers()
                        try:
                            stream.seek(start);remaining=end-start+1
                            while remaining>0:
                                chunk=stream.read(min(65536,remaining))
                                if not chunk:break
                                self.wfile.write(chunk);remaining-=len(chunk)
                        except OSError:self.close_connection=True
                        return
                return self._json(200,documents.preview(library,relative,int(params.get('chapter',['0'])[0]),revision))
            except (ValueError,TypeError) as exc:
                return self._error(400,str(exc))
            except (OSError,sqlite3.Error):
                return self._error(404,'Personal document unavailable; rescan')
        if path == '/api/emergency/survival-library/education':
            if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):
                return self._error(403,'Education management requires same-origin access')
            return self._json(200,self.server.survival_education.status())
        if path == '/api/emergency/survival-library/ai/models':
            if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin','none'):
                return self._error(403, 'Local model management requires same-origin access')
            return self._json(200, survival_models.status())
        if path == '/api/emergency/survival-library/ai/history':
            if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):
                return self._error(403,'Local AI history requires same-origin access')
            try: return self._json(200,survival_ai_history.listing(self.server.survival_library))
            except (ValueError,OSError,sqlite3.Error): return self._error(503,'Saved answers unavailable')
        if path == '/api/emergency/survival-library/ai/status':
            if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin','none'):
                return self._error(403, 'Local AI requires same-origin access')
            return self._json(200, survival_ai.status())
        if path == '/api/emergency/survival-library/migration':
            if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none') or not self._allowed_origin():
                return self._error(403,'Library migration requires same-origin access')
            manager = getattr(self.server,'survival_migration',None)
            return self._json(200,manager.status()) if manager else self._error(503,'Library migration unavailable')
        if path == '/api/emergency/survival-library/sharing':
            manager = self.server.survival_sharing
            return self._json(200,manager.status()) if manager else self._error(503,'Library sharing unavailable')
        if path == '/api/emergency/survival-library/reader/saved':
            try:
                reader = self.server.survival_reader
                if reader is None:
                    return self._error(503, 'Survival reader unavailable')
                return self._json(200, reader.reading.list())
            except (OSError, sqlite3.Error):
                return self._error(503, 'Reading list unavailable')
        if path == '/api/emergency/survival-library/downloads':
            manager = self.server.survival_downloads
            if manager is None:
                return self._error(503, 'Survival downloads unavailable')
            return self._json(200, {'jobs': manager.jobs(), 'active': manager.active})
        if path == '/api/emergency/survival-library/catalog':
            try:
                catalog = self.server.survival_catalog
                if catalog is None:
                    return self._error(503, 'Survival catalog unavailable')
                params = parse_qs(urlparse(self.path).query)
                def param(name, default=''):
                    return params.get(name, [default])[0]
                maximum = param('max_bytes')
                return self._json(200, catalog.browse(param('q'), param('language'), param('category'),
                    int(maximum) if maximum else None, int(param('offset','0'))))
            except (ValueError, TypeError) as exc:
                return self._error(400, str(exc))
            except (OSError, sqlite3.Error):
                return self._error(503, 'Survival catalog unavailable')
        if path == '/api/emergency/survival-library':
            try:
                query = parse_qs(urlparse(self.path).query)
                q = query.get('q', [''])[0]
                offset = int(query.get('offset', ['0'])[0])
                if len(q) > 120 or not 0 <= offset <= 10000:
                    raise ValueError('Invalid search or page')
                library = self.server.survival_library
                if library is None:
                    return self._error(503, 'Survival Library index unavailable')
                reader = self.server.survival_reader.status()
                with library.lock:
                    category = query.get('category',[''])[0]
                    fmt = query.get('format',[''])[0]
                    if category not in ('',*documents.CATEGORIES) or fmt not in ('',*set(documents.FORMATS.values())):
                        raise ValueError('Invalid document filter')
                    items = library.resources(q, limit=101, offset=offset, category=category, format_filter=fmt)
                    return self._json(200, {'status': library.status(), 'reader': reader, 'resources': items[:100], 'offset': offset, 'has_more': len(items) > 100})
            except (ValueError, TypeError) as exc:
                return self._error(400, str(exc))
            except (OSError, sqlite3.Error):
                return self._error(503, 'Survival Library storage unavailable')
        if path == '/api/emergency/library':
            query = parse_qs(urlparse(self.path).query).get('q',[''])[0]
            try:
                return self._json(200, {'references':self.server.emergency_store.search_references(query),
                                        'notice':'Locally saved user references; verify source, date and accuracy.'})
            except ValueError as exc:
                return self._error(400,str(exc))
        if path == '/api/emergency/records':
            return self._json(200, {'records': self.server.emergency_store.list(),
                                    'transmission_available': False,
                                    'message': 'SOS drafts are stored locally; no emergency transmission is configured.'})
        # Serve only the six approved OpenRF brand-kit images, never an
        # arbitrary client-supplied file path or private local-data directory.
        brand_images = {
            '/favicon.ico': 'openrf-icon-32.png',
            '/static/assets/openrf-icon-32.png': 'openrf-icon-32.png',
            '/static/assets/openrf-icon-180.png': 'openrf-icon-180.png',
            '/static/assets/openrf-icon-192.png': 'openrf-icon-192.png',
            '/static/assets/openrf-icon-512.png': 'openrf-icon-512.png',
            '/static/assets/openrf-wordmark-light.png': 'openrf-wordmark-light.png',
            '/static/assets/openrf-tower-light.png': 'openrf-tower-light.png',
        }
        if path in brand_images:
            image_file = STATIC_DIR / 'assets' / brand_images[path]
            if not image_file.is_file() or image_file.is_symlink():
                return self._error(500, 'OpenRF brand image missing')
            try:
                raw = image_file.read_bytes()
            except OSError:
                return self._error(500, 'OpenRF brand image unreadable')
            return self._send(200, raw, 'image/png', cache_control='private, max-age=86400')
        if path == '/static/assets/fa-location-arrow.svg':
            # Single audited CC BY 4.0 offline icon; never serve arbitrary paths.
            icon_file = STATIC_DIR / 'assets' / 'fa-location-arrow.svg'
            if not icon_file.is_file() or icon_file.is_symlink():
                return self._error(500, 'Navigation icon missing')
            try:
                raw = icon_file.read_bytes()
            except OSError:
                return self._error(500, 'Navigation icon unreadable')
            return self._send(200, raw, 'image/svg+xml; charset=utf-8', cache_control='private, max-age=86400')
        if path == '/manifest.webmanifest':
            manifest_file = STATIC_DIR / 'manifest.webmanifest'
            if not manifest_file.is_file() or manifest_file.is_symlink():
                return self._error(500, 'OpenRF app manifest missing')
            try:
                raw = manifest_file.read_bytes()
            except OSError:
                return self._error(500, 'OpenRF app manifest unreadable')
            return self._send(200, raw, 'application/manifest+json; charset=utf-8')
        if path in ('/static/vendor/maplibre-gl.js', '/static/vendor/maplibre-gl.css'):
            suffix = '.js' if path.endswith('.js') else '.css'
            installed = self.server.map_asset_directory / ('maplibre-gl-5.24.0' + suffix)
            bundled = STATIC_DIR / 'vendor' / ('maplibre-gl' + suffix)
            asset = installed if installed.is_file() and not installed.is_symlink() else bundled
            if not asset.is_file() or asset.is_symlink():
                return self._error(503,'Local MapLibre runtime missing')
            try: raw=asset.read_bytes()
            except OSError: return self._error(500,'MapLibre runtime inaccessible')
            return self._send(200,raw,'text/javascript; charset=utf-8' if suffix=='.js' else 'text/css; charset=utf-8',cache_control='private, max-age=86400')
        # Approved OpenRF custom vector styles and regional OSM-derived tiles.
        # Nothing is proxied to third parties; external online sources are
        # referenced only by the explicitly selected online style JSON.
        if path == '/api/vector/streets':
            params=parse_qs(urlparse(self.path).query)
            if set(params)-{'q'} or len(params.get('q',[])) != 1:
                return self._error(400,'Supply a single street-name prefix')
            query=params['q'][0]
            if len(query)>140:
                return self._error(400,'Street-name prefix too long')
            return self._json(200,{'results':vector_maps.street_name_suggestions(query),
                'source':'OSM-derived regional offline road names',
                'geocoded':False,'house_numbers_verified':False,
                'coverage':'Amador/Calaveras prototype region; no precise address coordinates'})
        if path == '/api/vector/status':
            return self._json(200, vector_maps.status())
        if path in ('/api/vector/styles/dark.json','/api/vector/styles/light.json',
                    '/api/vector/styles/satellite.json','/api/vector/styles/topographic.json'):
            mode = parse_qs(urlparse(self.path).query).get('offline',['0'])
            if len(mode)!=1 or mode[0] not in ('0','1'):
                return self._error(400,'Unsupported map source')
            try:
                return self._json(200,vector_maps.style(path.rsplit('/',1)[-1][:-5], offline=mode[0]=='1'))
            except ValueError as exc:
                return self._error(503,str(exc))
        if path.startswith('/api/vector/tiles/'):
            m=re.fullmatch(r'/api/vector/tiles/(\d{1,2})/(\d{1,8})/(\d{1,8})\.pbf',path)
            if not m:return self._error(404,'Unknown vector tile')
            try:
                raw, compressed=vector_maps.tile(*(int(i) for i in m.groups()))
                headers={'Content-Encoding':'gzip'} if compressed else {}
                return self._send(200,raw,'application/vnd.mapbox-vector-tile',headers,cache_control='private, max-age=120')
            except (ValueError,OSError,sqlite3.Error):
                return self._error(404,'Vector tile unavailable outside regional coverage')
        if path.startswith('/api/vector/fonts/'):
            m=re.fullmatch(r'/api/vector/fonts/([^/]+)/(\d{1,5})-(\d{1,5})\.pbf',path)
            if not m:return self._error(404,'Invalid font request')
            try:
                raw=vector_maps.font(unquote(m.group(1)),int(m.group(2)),int(m.group(3)))
                return self._send(200,raw,'application/x-protobuf',cache_control='private, max-age=86400')
            except (ValueError,OSError):
                return self._error(404,'Local glyph range unavailable')
        if path == '/api/meta':
            return self._json(200, {'version': __version__, 'platform': 'Linux / Raspberry Pi', 'mode': 'local-only', 'scan_active': self.server.sdr_captures.status()['running']})
        if path == '/api/cameras/import-status':
            return self._json(200, self.server.camera_import_manager.status())
        if path == '/api/cameras/traffic-snapshot':
            return self._json(200, self.server.national_traffic_manager.status())
        if path == '/api/cameras/snapshot':
            return self._json(200, self.server.national_alpr_manager.status())
        if path == '/api/cameras':
            params = parse_qs(urlparse(self.path).query)
            if set(params)-{'bounds','types'} or len(params.get('bounds',[]))!=1 or len(params.get('types',[]))>1:
                return self._error(400,'Provide map bounds [west,south,east,north].')
            try:
                bounds=json.loads(params['bounds'][0])
                types=params['types'][0].split(',') if 'types' in params else None
                return self._json(200,camera_catalog.list_sites(self.repo,bounds,types=types))
            except (ValueError,TypeError,json.JSONDecodeError) as exc:
                return self._error(400,str(exc))
        if path == '/api/radio/cat/readiness':
            return self._json(200, ham_cat.readiness())
        if path == '/api/radio/aprs/plan':
            return self._json(200, ham_aprs_plan.status(self.repo))
        if path == '/api/radio/aprs/status':
            return self._json(200, self.server.ham_aprs.status())
        if path == '/api/radio/ham-scan/status':
            return self._json(200, self.server.ham_scan.status())
        if path == '/api/radio/operating':
            return self._json(200, ham_operating.status(self.repo))
        if path == '/api/radio/profiles':
            return self._json(200,{'profiles':chirp_channels.profiles(self.repo),
                'mode':'IMPORT_ONLY','radio_write_enabled':False})
        if path == '/api/health':
            return self._json(200, {'status': 'ok', 'version': __version__})
        if path == '/api/weather/status':
            weather_status = self.server.weather_store.status()
            recorder = self.server.weather_recorder.status()
            weather_status['automatic_collection'] = recorder['running']
            weather_status['recording'] = recorder
            return self._json(200, weather_status)
        if path == '/api/weather/stations':
            return self._json(200, {'stations': self.server.weather_store.stations()})
        if path == '/api/weather/alerts':
            params = parse_qs(urlparse(self.path).query, keep_blank_values=True)
            if set(params) != {'station_id'} or len(params['station_id']) != 1:
                return self._error(400, 'Choose exactly one saved weather station for local alerts.')
            try:
                return self._json(200, {'settings': self.server.weather_store.alert_settings(
                    int(params['station_id'][0]))})
            except (ValueError, WeatherError) as exc:
                return self._error(400, str(exc))
        if path == '/api/weather/recording/status':
            return self._json(200, self.server.weather_recorder.status())
        if path == '/api/weather/recording/sessions':
            return self._json(200, {'sessions': self.server.weather_recorder.sessions()})
        if path == '/api/weather/recording/export.csv':
            params = parse_qs(urlparse(self.path).query, keep_blank_values=True)
            if set(params) != {'session_id'} or len(params['session_id']) != 1:
                return self._error(400, 'Select exactly one saved weather recording session.')
            try:
                session_id = int(params['session_id'][0])
                raw = self.server.weather_store.export_recording_csv(session_id)
                return self._send(200, raw, 'text/csv; charset=utf-8',
                                  {'Content-Disposition': f'attachment; filename="openrf-weather-session-{session_id}.csv"'})
            except (ValueError, WeatherError) as exc:
                return self._error(400, str(exc))
        if path == '/api/weather/compare':
            params = parse_qs(urlparse(self.path).query, keep_blank_values=True)
            if (set(params) != {'station_id', 'days', 'metric'} or
                    any(len(values) != 1 for values in params.values())):
                return self._error(400, 'Choose exactly one station, period and weather metric.')
            try:
                return self._json(200, self.server.weather_store.compare_periods(
                    int(params['station_id'][0]), int(params['days'][0]), params['metric'][0]))
            except (ValueError, WeatherError) as exc:
                return self._error(400, str(exc))
        if path == '/api/weather/rtl433/status':
            if urlparse(self.path).query:
                return self._error(400, 'Weather receiver status takes no query parameters.')
            return self._json(200, self.server.weather_receiver.status())
        if path == '/api/weather/serial/ports':
            if urlparse(self.path).query:
                return self._error(400, 'Weather serial inventory takes no query parameters.')
            return self._json(200, {'ports': enumerate_serial_ports(),
                                    'diagnostics': serial_port_diagnostics(),
                                    'last_snapshot': self.server.weather_serial_receipts.summary(),
                                    'protocol': 'openrf.weather.serial.v1',
                                    'automatic_connection': False,
                                    'note': 'Visible ports are unverified; this read-only listing never opens a device.'})
        if path in ('/api/weather/readings', '/api/weather/export.csv'):
            params = parse_qs(urlparse(self.path).query, keep_blank_values=True)
            allowed = {'station_id', 'days', 'limit'} if path.endswith('/readings') else {'station_id'}
            if set(params) - allowed or any(len(values) != 1 for values in params.values()) or 'station_id' not in params:
                return self._error(400, 'Select one station and valid history options.')
            try:
                station_id = int(params['station_id'][0])
                if path.endswith('/export.csv'):
                    raw = self.server.weather_store.export_csv(station_id)
                    return self._send(200, raw, 'text/csv; charset=utf-8',
                                      {'Content-Disposition': 'attachment; filename="openrf-weather-history.csv"'})
                days = int(params.get('days', ['7'])[0])
                limit = int(params.get('limit', ['500'])[0])
                return self._json(200, {'station_id': station_id, 'days': days,
                                        'readings': self.server.weather_store.readings(station_id, days, limit),
                                        'units': 'SI', 'data_origin': 'SOURCE_TAGGED_LOCAL_WEATHER_ARCHIVE'})
            except (ValueError, WeatherError) as exc:
                return self._error(400, str(exc))
        if path == '/api/maps/areas':
            try:
                return self._json(200, {'areas': list_areas(self.server.map_directory),
                    'source': 'user-planned-regions', 'downloads_enabled': False})
            except AreaError as exc:
                return self._error(409, str(exc))
        if path.startswith('/api/maps/areas/') and path.endswith('.geojson'):
            ident = path[len('/api/maps/areas/'):-len('.geojson')]
            try:
                plan = get_area(self.server.map_directory, ident)
                raw = json.dumps(area_geojson(plan), ensure_ascii=False, indent=2).encode('utf-8')
                return self._send(200, raw, 'application/geo+json; charset=utf-8',
                                  {'Content-Disposition': 'attachment; filename="openrf-area-' + ident + '.geojson"'})
            except AreaError as exc:
                return self._error(404, str(exc))
        if path.startswith('/api/maps/areas/') and path.endswith('.plan.json'):
            ident = path[len('/api/maps/areas/'):-len('.plan.json')]
            try:
                plan = get_area(self.server.map_directory, ident)
                raw = json.dumps(area_tile_manifest(plan), ensure_ascii=False, indent=2).encode('utf-8')
                return self._send(200, raw, 'application/json; charset=utf-8',
                                  {'Content-Disposition': 'attachment; filename="openrf-tile-plan-' + ident + '.json"'})
            except AreaError as exc:
                return self._error(404, str(exc))
        if path == '/api/maps':
            return self._json(200, {'maps': available_maps(self.server.map_directory),
                                    'storage': 'local-raster-mbtiles',
                                    'downloads_enabled': True, 'imports_enabled': True, 'max_import_bytes': MAX_IMPORT_BYTES,
                                    'topographic_download': 'explicit-bounded-usgs-region-only'})
        if path == '/api/maps/catalog':
            if urlparse(self.path).query:
                return self._error(400, 'Offline map catalog accepts no query options')
            try:
                maps = available_maps(self.server.map_directory)
                areas = list_areas(self.server.map_directory)
            except AreaError as exc:
                return self._error(409, str(exc))
            return self._json(200, {'maps': maps, 'area_plans': areas,
                'package_count': len(maps), 'total_bytes': sum(item['size_bytes'] for item in maps),
                'local_only': True, 'read_only': True, 'bounds_verified': False,
                'routing_graph_included': False,
                'notice': 'Bounds and sources are package-declared. An installed raster does not verify continuous route tiles, trail access, Valhalla graph coverage, or GNSS.'})
        if path == '/api/terrain/tiles':
            return self._json(200,{'tiles':list_terrain_tiles(self.server.terrain_directory),
                                   'format':'SRTM-compatible-HGT','local_only':True})
        if path == '/api/maps/topographic/status':
            return self._json(200, {'download': self.server.topo_jobs.status()})
        if path == '/api/maps/trips/status':
            if urlparse(self.path).query:
                return self._error(400, 'Trip download status accepts no query parameters')
            return self._json(200, {'download': self.server.trip_map_jobs.status()})
        if path.startswith('/api/maps/') and '/tiles/' in path:
            pieces = path.split('/')
            if len(pieces) != 8 or pieces[:3] != ['', 'api', 'maps'] or pieces[4] != 'tiles':
                return self._error(404, 'Not found')
            try:
                zoom, x = int(pieces[5]), int(pieces[6])
                if not pieces[7].endswith('.png'):
                    return self._error(404, 'Not found')
                y = int(pieces[7][:-4])
                raw, mime = tile_bytes(self.server.map_directory, pieces[3], zoom, x, y)
                return self._send(200, raw, mime, cache_control='no-store')
            except (MapNotFound, TileMissing, ValueError, OSError):
                return self._error(404, 'Tile unavailable in local offline package')
            except Exception:
                logging.exception('Invalid local map file')
                return self._error(404, 'Tile unavailable in local offline package')
        if path.startswith('/api/reports/sessions/'):
            # Only read-only session reports; no arbitrary path lookup or stored
            # report file in the app/project tree. GET does not mutate a session.
            suffix = path[len('/api/reports/sessions/'):]
            ident, dot, kind = suffix.partition('.')
            if not dot or kind not in ('json', 'html') or not ident.isascii() or not ident.isdecimal() or len(ident) > 12:
                return self._error(404, 'Unknown report format')
            try:
                session_id = int(ident)
                if not 1 <= session_id <= 2_147_483_647:
                    raise ValueError()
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
            except ValueError:
                return self._error(400, 'Invalid report selection')
        if path == '/api/navigation/gnss':
            # Read only during active navigation following OR an explicit
            # operator map-recenter tap. Never a background location service.
            # Consent and loopback-origin checks prevent casual prefetch reads.
            if self.headers.get('X-OpenRF-GNSS-Consent') not in ('navigation-follow', 'map-recenter') or not self._allowed_origin():
                return self._error(403, 'Local GNSS requires explicit location consent.')
            if urlparse(self.path).query:
                return self._error(400, 'GNSS polling does not accept query parameters.')
            return self._json(200, read_local_gpsd())
        if path == '/api/navigation/routing/status':
            return self._json(200, local_status())
        if path == '/api/navigation/offline-readiness':
            if urlparse(self.path).query:
                return self._error(400, 'Offline navigation preflight accepts no query parameters')
            return self._json(200, offline_navigation_readiness_report(
                route_status=local_status(), vector_status=vector_maps.status(),
                raster_maps=available_maps(self.server.map_directory)))
        if path == '/api/navigation/geocoding/status':
            return self._json(200, geocoder_status())
        if path == '/api/navigation/geocode':
            params = parse_qs(urlparse(self.path).query)
            if set(params) - {'q', 'online', 'mode'} or len(params.get('q', [])) != 1 or \
               (('online' in params) and params.get('online') != ['1']) or \
               (('mode' in params) and (len(params['mode']) != 1 or params['mode'][0] not in ('final', 'auto'))) :
                return self._error(400, 'Provide one address search query.')
            if params.get('online') == ['1'] and self.headers.get('X-OpenRF-Address-Consent') != 'yes':
                return self._error(403, 'Online address search requires an explicit in-app opt-in request.')
            try:
                return self._json(200, address_search(params['q'][0], online_allowed=params.get('online') == ['1'],
                                                     final=params.get('mode') == ['final'],
                                                     autocomplete=params.get('mode') == ['auto']))
            except GeocoderUnavailable as exc:
                return self._error(503, str(exc), 'geocoder_unavailable')
            except GeocoderError as exc:
                return self._error(400, str(exc), 'geocoder_error')
        if path == '/api/navigation/destinations':
            return self._json(200, {'destinations': self.repo.list_destinations(),
                                     'routing_status': 'local_valhalla_opt_in',
                                     'location_tracking': False})
        if path == '/api/survey/waypoints':
            return self._json(200, self.repo.list_waypoints())
        if path == '/api/survey/waypoints.geojson':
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
        if path == '/api/observations':
            return self._json(200, {'observations': self.repo.list_observations()})
        if path == '/api/sessions':
            return self._json(200, {'sessions': self.repo.sessions()})
        if path == '/api/captures':
            return self._json(200, {'captures': self.repo.captures()})
        if path == '/api/stats':
            return self._json(200, self.repo.stats())
        if path == '/api/radio/interfaces':
            report = inspect_interfaces()
            report['receive_inputs'] = receive_inputs(report)
            return self._json(200, report)
        if path == '/api/radio/ham-live/status':
            return self._json(200, self.server.ham_live.status())
        if path == '/api/radio/ham-audio/status':
            return self._json(200, self.server.ham_audio.status())
        if path == '/api/radio/status':
            return self._json(200, self.server.radio_receiver.status())
        if path == '/api/cellular/coverage/downloads/job':
            return self._json(200, self.server.coverage_transfers.snapshot())
        if path == '/api/cellular/coverage/downloads/status':
            from .coverage_downloads import inventory
            try: return self._json(200, inventory(self.server.cellular_catalog.path.parent/'fcc-coverage'))
            except (OSError, ValueError, sqlite3.Error): return self._error(503, 'Local coverage inventory unavailable')
        if path == '/api/cellular/reference/status':
            try: return self._json(200, self.server.cellular_catalog.status())
            except (OSError, sqlite3.Error): return self._error(503, 'Cellular reference cache unavailable')
        if path == '/api/cellular/reference/view':
            try:
                q = parse_qs(urlparse(self.path).query)
                bounds = q.get('bbox',[''])[0].split(',')
                if len(bounds)!=4: raise ValueError('Four viewport bounds required')
                return self._json(200,self.server.cellular_catalog.view(bounds,q.get('kind',[]),q.get('carrier',[]),q.get('profile',[])))
            except (ValueError, TypeError) as exc: return self._error(400,str(exc))
            except (OSError, sqlite3.Error): return self._error(503,'Cellular reference cache unavailable')
        if path == '/api/mesh/public/reticulum/status':
            return self._json(200, self.server.public_reticulum.download_status())
        if path == '/api/mesh/public/reticulum':
            return self._json(200, self.server.public_reticulum.snapshot())
        if path == '/api/mesh/public/meshtastic/status':
            return self._json(200, self.server.public_meshtastic.download_status())
        if path == '/api/mesh/public/meshtastic':
            return self._json(200, self.server.public_meshtastic.snapshot())
        if path == '/api/mesh/public/status':
            return self._json(200, self.server.public_mesh.download_status())
        if path == '/api/mesh/public':
            return self._json(200, self.server.public_mesh.snapshot())
        if path == '/api/mesh/dashboard':
            from .mesh_monitor import topology, SnapshotBusy
            try:
                result = self.server.mesh_snapshot()
            except SnapshotBusy:
                return self._error(503, 'Mesh inventory is busy; retry shortly')
            result['topology'] = topology(result['nodes'])
            try:
                if self.server.mesh_history is None:
                    raise OSError('Mesh history unavailable')
                result['collector'] = self.server.mesh_monitor.status()
                result['history_usage'] = self.server.mesh_history.usage()
                result['history_settings'] = self.server.mesh_history.settings()
                if result['history_settings']['enabled'] and not result['history_settings']['background_enabled']:
                    self.server.mesh_history.record(result['nodes'])
            except (OSError, ValueError, sqlite3.Error):
                result['history_error'] = 'Local history storage unavailable'
            return self._json(200, result)
        if path == '/api/mesh/dashboard/history':
            params = parse_qs(urlparse(self.path).query)
            protocol = params.get('protocol', [''])[0]
            ident = params.get('id', [''])[0]
            if protocol not in ('Meshtastic','MeshCore','Reticulum') or not ident or len(ident)>128:
                return self._error(400, 'Invalid node identity')
            try:
                if self.server.mesh_history is None: raise OSError('History unavailable')
                return self._json(200, self.server.mesh_history.history(protocol, ident))
            except (OSError, sqlite3.Error, ValueError):
                return self._error(503, 'Local mesh history unavailable')
        if path == '/api/mesh/status':
            return self._json(200, self.server.mesh_manager.status())
        if path == '/api/mesh/connections':
            return self._json(200, connection_report(self.server.mesh_manager,
                                                      self.server.reticulum_manager,
                                                      self.server.meshcore_manager))
        if path == '/api/mesh/messages':
            return self._json(200, self.server.mesh_manager.messages())
        if path == '/api/meshcore/status':
            return self._json(200, self.server.meshcore_manager.status())
        if path == '/api/meshcore/contacts':
            return self._json(200, self.server.meshcore_manager.contacts())
        if path == '/api/meshcore/messages':
            return self._json(200, self.server.meshcore_manager.messages())
        if path == '/api/reticulum/status':
            return self._json(200, self.server.reticulum_manager.status())
        if path == '/api/reticulum/rnode/readiness':
            return self._json(200, rnode_readiness())
        if path == '/api/reticulum/diagnostics':
            try:
                return self._json(200, self.server.reticulum_manager.diagnostics())
            except ReticulumError as exc:
                return self._error(exc.status, str(exc), exc.code)
        if path == '/api/reticulum/messages':
            try:
                return self._json(200, self.server.reticulum_manager.messages())
            except ReticulumError as exc:
                return self._error(exc.status, str(exc), exc.code)
        if path.startswith('/api/reticulum/attachments/'):
            token = path[len('/api/reticulum/attachments/'):]
            try:
                attachment = self.server.reticulum_manager.attachment(token)
                name = attachment['filename']
                disposition = 'attachment' if parse_qs(urlparse(self.path).query).get('download', ['0'])[0]=='1' else 'inline'
                return self._send(200, attachment['data'], attachment['mime'], {
                    'Content-Disposition': f"{disposition}; filename=\"openrf-attachment\"; filename*=UTF-8''{quote(name, safe='')}"})
            except ReticulumError as exc:
                return self._error(exc.status, str(exc), exc.code)
        if path == '/api/reticulum/files/status':
            try:
                return self._json(200, self.server.reticulum_manager.files_status())
            except ReticulumError as exc:
                return self._error(exc.status, str(exc), exc.code)
        if path == '/api/bluetooth/status':
            if urlparse(self.path).query:
                return self._error(400, 'Bluetooth status accepts no query options')
            return self._json(200, self.server.bluetooth_file_manager.status())
        if path.startswith('/api/bluetooth/download/'):
            token = path[len('/api/bluetooth/download/'):]
            if urlparse(self.path).query:
                return self._error(400, 'Bluetooth download accepts no query options')
            try:
                file = self.server.bluetooth_file_manager.download(token)
                return self._send(200, file['data'], 'application/octet-stream', {
                    'Content-Disposition': f"attachment; filename=\"openrf-bluetooth-file\"; filename*=UTF-8''{quote(file['filename'], safe='')}"})
            except BluetoothFileError as exc:
                return self._error(exc.status, str(exc), exc.code)
        if path.startswith('/api/reticulum/files/download/'):
            ident = path[len('/api/reticulum/files/download/'):]
            try:
                file = self.server.reticulum_manager.files_download(ident)
                return self._send(200, file['data'], 'application/octet-stream', {
                    'Content-Disposition': f"attachment; filename=\"openrf-file\"; filename*=UTF-8''{quote(file['filename'], safe='')}"})
            except ReticulumError as exc:
                return self._error(exc.status, str(exc), exc.code)
        if path == '/api/reticulum/contacts':
            return self._json(200, self.server.reticulum_manager.contacts())
        if path == '/api/reticulum/history':
            return self._json(200, self.server.reticulum_manager.history_status())
        if path == '/api/mesh/nodes':
            return self._json(200, self.server.mesh_manager.nodes())
        if path.startswith('/api/radio/ham-audio/clip/') and path.endswith('.wav'):
            ident = path[len('/api/radio/ham-audio/clip/'):-len('.wav')]
            try:
                return self._send(200, self.server.ham_audio.audio(ident), 'audio/wav', cache_control='no-store')
            except RadioError as exc:
                return self._error(exc.status, str(exc), exc.code)
        if path.startswith('/api/radio/audio/') and path.endswith('.wav'):
            ident = path[len('/api/radio/audio/'):-len('.wav')]
            try:
                audio = self.server.radio_receiver.audio(ident)
                return self._send(200, audio, 'audio/wav', cache_control='no-store')
            except RadioError as exc:
                return self._error(exc.status, str(exc), exc.code)
        if path == '/api/sdr/status':
            report = sdr_capability_report()
            report['capture'] = self.server.sdr_captures.status()
            return self._json(200, report)
        if path == '/api/sdr/capture':
            return self._json(200, self.server.sdr_captures.status())
        if path in ('/api/sdr/survey/sites', '/api/sdr/survey/sites.geojson'):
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
        if path == '/api/sdr/captures':
            return self._json(200, {'captures': self.server.sdr_captures.list_saved(),
                                    'storage': 'private_local_server_only'})
        if path.startswith('/api/sdr/captures/') and path.endswith('.csv'):
            capture_id = path[len('/api/sdr/captures/'):-4]
            try:
                raw = self.server.sdr_captures.csv(capture_id)
            except CaptureError as exc:
                return self._error(exc.status, str(exc), exc.code)
            return self._send(200, raw, 'text/csv; charset=utf-8',
                              {'Content-Disposition': f'attachment; filename="openrf-rtl-power-{capture_id}.csv"'})
        if path == '/api/hardware':
            return self._json(200, status_report())
        if path == '/api/hardware/manager':
            return self._json(200, manager_report(status_report(),
                                                   last_probe=self.server.serial_last_probe))
        if path == '/api/wifi-halow/status':
            return self._json(200, halow_status_report())
        if path == '/api/network/field-readiness':
            if urlparse(self.path).query:
                return self._error(400, 'Field network inspection accepts no query parameters')
            return self._json(200, field_network_readiness_report())
        if path == '/api/network/wifi/status':
            if urlparse(self.path).query:
                return self._error(400, 'Wi-Fi status accepts no query parameters')
            return self._json(200, wifi_status())
        if path == '/api/network/hotspot/status':
            if urlparse(self.path).query:
                return self._error(400, 'Hotspot status accepts no query parameters')
            try:
                return self._json(200, self.server.hotspot_manager.status())
            except HotspotError as exc:
                return self._error(exc.status, str(exc), exc.code)
        if path == '/api/wifi-halow/diagnostics':
            query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
            if (set(query) != {'interface'} or len(query['interface']) != 1 or
                    not query['interface'][0]):
                return self._error(400, 'Choose exactly one candidate HaLow interface')
            try:
                return self._json(200, halow_diagnostic_report(query['interface'][0]))
            except HaLowDiagnosticError as exc:
                return self._error(exc.status, str(exc))
        if path == '/api/hardware/readiness':
            return self._json(200, readiness_report(status_report(),
                last_probe=self.server.serial_last_probe,
                last_wifi_scan=self.server.scan_receipts.summary()))
        if path == '/api/sensors':
            hardware = status_report()
            return self._json(200, {'schema_version': 2, 'sensors': connections(hardware),
                                   'wifi_last_scan': self.server.scan_receipts.summary(),
                                   'ble_last_scan': self.server.ble_receipts.summary(),
                                   'serial_transport': {'protocol': 'openrf.serial.v1',
                                     'ports': hardware['serial_ports'], 'port_details': hardware['serial_port_details'],
                                     'last_probe': self.server.serial_last_probe,
                                     'mode': 'user-triggered probe and snapshot only; no background acquisition'}})
        if path == '/api/sensors/diagnostics':
            hardware = status_report()
            return self._json(200, {
                'collected_at_utc': hardware['inventory_collected_utc'],
                'wifi': {'prerequisites': hardware['wifi_one_shot'],
                         'last_retrieval': self.server.scan_receipts.summary(),
                         'explanation': 'One-shot NetworkManager retrieval, possibly cached; never equivalent to passive packet capture'},
                'ble': {'prerequisites': hardware.get('bluetooth_readiness'), 'last_retrieval': self.server.ble_receipts.summary(),
                        'explanation': 'Opt-in BlueZ LE-only scan; no pairing, device connection, background monitoring or implied stable IDs.'},
                'receiver_status': 'Bounded user-started rtl_power SDR sweep is available when installed with compatible Linux-visible receiver; continuous SDR/cellular capture is unavailable. BLE and USB Serial v1 remain opt-in.',
                'serial_transport': {'protocol': 'openrf.serial.v1', 'ports': hardware['serial_ports'],
                   'port_details': hardware['serial_port_details'], 'last_probe': self.server.serial_last_probe, 'port_diagnostics': serial_port_diagnostics()},
                'hardware_is_measurement': False,
            })
        if path == '/api/export.geojson':
            raw = json.dumps(to_geojson(self.repo.list_observations()), ensure_ascii=False, indent=2).encode('utf-8')
            return self._send(200, raw, 'application/geo+json; charset=utf-8', {'Content-Disposition': 'attachment; filename="openrf-observations.geojson"'})
        if path == '/api/export.csv':
            raw = ('\ufeff' + to_csv(self.repo.list_observations())).encode('utf-8')
            return self._send(200, raw, 'text/csv; charset=utf-8', {'Content-Disposition': 'attachment; filename="openrf-observations.csv"'})
        if path in ('/', '/index.html'):
            file = STATIC_DIR / 'index.html'
        elif path == '/static/hardware-tabs.js':
            file = STATIC_DIR / 'hardware-tabs.js'
        elif path in ('/static/app.css', '/static/app.js', '/static/app-settings.js', '/static/tab-session.js', '/static/browser-workspace.js', '/static/saved-trips.js', '/static/wifi-quick.js', '/static/map-elevation.js', '/static/battery-status.js', '/static/route-elevation.js', '/static/trip-map.js', '/static/field-breadcrumbs.js', '/static/breadcrumb_follow.js', '/static/emergency-tabs.js', '/static/emergency.js', '/static/emergency-library.js', '/static/survival-library.js', '/static/emergency-sos.js', '/static/emergency-handoff.js', '/static/emergency-teams.js', '/static/emergency-checkins.js', '/static/emergency-inbox.js', '/static/emergency-protocol.js', '/static/emergency-dashboard.js', '/static/emergency-survival.js', '/static/emergency-backup.js', '/static/field-calendar.js', '/static/history-analysis.js', '/static/navigation.js', '/static/route_guidance.js', '/static/navigation_health.js', '/static/camera_alerts.js', '/static/offline_readiness.js', '/static/survey_map.js', '/static/spectrum.js', '/static/spectrum-analysis.js', '/static/sdr-history.js', '/static/radio.js', '/static/weather.js', '/static/mesh.js', '/static/meshcore.js', '/static/mesh-dashboard.js', '/static/public-mesh.js', '/static/cellular-map.js', '/static/coverage-downloads.js', '/static/coverage-trip.js', '/static/messaging-tabs.js', '/static/mesh_connections.js', '/static/field_network.js', '/static/field_hotspot.js', '/static/wifi_halow.js', '/static/reticulum.js', '/static/reticulum-files.js', '/static/reticulum-tabs.js', '/static/bluetooth-files.js', '/static/camera-layers.js', '/static/chirp-import.js', '/static/ham-transceiver.js', '/static/ham-audio.js', '/static/ham-live.js', '/static/ham-operating.js', '/static/ham-tabs.js', '/static/ham-scan.js', '/static/ham-aprs.js', '/static/ham-cat.js', '/static/ham-bluetooth.js', '/static/surveillance.js', '/static/surveillance.css'):
            file = STATIC_DIR / Path(path).name
        elif path in ('/static/offline-trails.js', '/static/survival-ai.js', '/static/survival-education.js', '/static/survival-tabs.js'):
            file = STATIC_DIR / Path(path).name
        else:
            return self._error(404, 'Not found')
        try:
            raw = file.read_bytes()
        except OSError:
            return self._error(500, 'Static resource missing')
        mime = 'text/html; charset=utf-8' if file.suffix == '.html' else ('text/css; charset=utf-8' if file.suffix == '.css' else 'text/javascript; charset=utf-8')
        self._send(200, raw, mime)

    def do_POST(self):
        if not self._allowed_host() or not self._allowed_origin() or self.headers.get('Sec-Fetch-Site') == 'cross-site':
            return self._error(HTTPStatus.FORBIDDEN, 'Cross-origin requests are not allowed')
        path = urlparse(self.path).path
        if path in tuple('/api/emergency/survival-library/education/'+a for a in ('inventory','scan','import')):
            if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):
                return self._error(403,'Education management requires same-origin access')
            try:
                body=self._decode_body();action=path.rsplit('/',1)[-1]
                if action=='import':return self._json(202,self.server.survival_education.start(body))
                if action=='inventory' and body=={'confirm':True} and body.get('confirm') is True:
                    return self._json(200,self.server.survival_education.inventory())
                if action=='scan' and isinstance(body,dict) and set(body)=={'path'}:
                    return self._json(200,survival_education.scan(body['path']))
                raise ValueError('Invalid education request')
            except (ValueError,TypeError) as exc:return self._error(400,str(exc))
            except (OSError,RuntimeError):return self._error(503,'Kolibri operation unavailable; check installation, media and native logs')
        if path in ('/api/emergency/survival-library/ai/models/pull','/api/emergency/survival-library/ai/models/remove'):
            if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin','none'):
                return self._error(403, 'Local model management requires same-origin access')
            try:
                handler = survival_models.start if path.endswith('/pull') else survival_models.remove
                return self._json(200, handler(self._decode_body()))
            except (ValueError, TypeError) as exc:
                return self._error(400, str(exc))
            except (OSError, survival_models.HTTPException):
                return self._error(503, 'Local model operation not confirmed; refresh inventory')
        if path in tuple('/api/emergency/survival-library/ai/history/'+a for a in ('save','settings','open','delete')):
            if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):
                return self._error(403,'Local AI history requires same-origin access')
            try: return self._json(200,survival_ai_history.action(self.server.survival_library,path.rsplit('/',1)[-1],self._decode_body()))
            except (ValueError,TypeError) as exc: return self._error(400,str(exc))
            except (OSError,sqlite3.Error): return self._error(503,'Saved answers unavailable')
        if path in tuple('/api/emergency/survival-library/ai/'+action for action in ('ask','search','clear-index')):
            if self.headers.get('Sec-Fetch-Site', 'same-origin') not in ('same-origin','none'):
                return self._error(403, 'Local AI requires same-origin access')
            try:
                handler = {'ask':survival_ai.ask,'search':survival_ai.search,'clear-index':survival_ai.clear_index}[path.rsplit('/',1)[-1]]
                body=self._decode_body()
                result=handler(self.server.survival_library,body)
                if path.endswith('/ask') and result.get('state')=='answered':
                    try:
                        saved=survival_ai_history.auto_save(self.server.survival_library,body['question'],body['model'],result)
                        if saved: result['saved_id']=saved
                    except (ValueError,OSError,sqlite3.Error):
                        result['save_error']='Answer generated, but automatic saving failed. Try Save response or check saved-answer storage.'
                return self._json(200,result)
            except (ValueError, TypeError) as exc:
                return self._error(400, str(exc))
            except (OSError, sqlite3.Error):
                return self._error(503, 'Local AI or selected reference unavailable; check service and rescan')
        if path in tuple('/api/emergency/survival-library/migration/'+a for a in ('preview','start','pause','resume','abandon')):
            if self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):
                return self._error(403,'Library migration requires same-origin access')
            manager=getattr(self.server,'survival_migration',None)
            if manager is None:return self._error(503,'Library migration unavailable')
            try:
                body=self._decode_body();action=path.rsplit('/',1)[-1]
                keys={'confirm','path','files','all_files'} if action in ('preview','start') else {'confirm'}
                if action=='start':keys.add('token')
                if not isinstance(body,dict) or set(body)!=keys or body['confirm'] is not True:raise ValueError('Explicit migration confirmation required')
                if action=='preview':return self._json(200,manager.preview(body['path'],body['files'],body['all_files']))
                if action=='start':return self._json(202,manager.start(body['path'],body['files'],body['all_files'],body['token']))
                return self._json(200,getattr(manager,action)())
            except (ValueError,TypeError) as exc:return self._error(400,str(exc))
            except (OSError,sqlite3.Error):return self._error(503,'Migration storage unavailable')
        if path in tuple('/api/emergency/survival-library/'+a for a in ('sharing/start','sharing/stop','portable/export','portable/restore')):
            library = self.server.survival_library
            manager = self.server.survival_sharing
            if library is None or manager is None:return self._error(503,'Survival Library unavailable')
            try:
                body = self._decode_body()
                action = path.rsplit('/',1)[-1]
                keys = {'start':{'confirm','address','files','minutes'},'stop':{'confirm'},'export':{'confirm','files'},'restore':{'confirm','manifest'}}[action]
                if not isinstance(body,dict) or (set(body)!=keys and not (action=='start' and set(body)==keys|{'transport'})) or body['confirm'] is not True:raise ValueError('Explicit confirmation required')
                if action=='start':return self._json(200,manager.start(body['address'],body['files'],body['minutes'],body.get('transport','http')))
                if action=='stop':return self._json(200,manager.stop())
                if action=='export':return self._json(200,survival_portable.export(library,body['files']))
                return self._json(200,survival_portable.restore(library,body['manifest']))
            except (ValueError,TypeError) as exc:return self._error(400,str(exc))
            except (OSError,sqlite3.Error):return self._error(503,'Local address, file or storage unavailable')
        if path in ('/api/emergency/survival-library/document/import','/api/emergency/survival-library/document/metadata'):
            library = self.server.survival_library
            if library is None:return self._error(503,'Survival Library unavailable')
            try:
                if path.endswith('/import'):
                    if self.headers.get('Content-Type')!='application/octet-stream' or self.headers.get('X-OpenRF-Import')!='confirmed' or self.headers.get('Transfer-Encoding'):
                        return self._error(415,'Explicit raw file import required')
                    params=parse_qs(urlparse(self.path).query)
                    length=int(self.headers.get('Content-Length','0'))
                    self.connection.settimeout(30)
                    try:return self._json(201,documents.import_file(library,params.get('name',[''])[0],length,self.rfile))
                    finally:self.close_connection=True
                body=self._decode_body()
                if not isinstance(body,dict) or set(body)!={'confirm','file','title','category','notes','revision'} or body['confirm'] is not True:
                    raise ValueError('Explicit document metadata required')
                return self._json(200,documents.set_metadata(library,body['file'],body['title'],body['category'],body['notes'],body['revision'] if isinstance(body['revision'],str) else ''))
            except (ValueError,TypeError) as exc:return self._error(400,str(exc))
            except (OSError,sqlite3.Error):return self._error(503,'Personal document operation failed; verify storage and rescan')
        if path in tuple('/api/emergency/survival-library/reader/'+a for a in ('search','open','bookmark','remove','favorite','history')):
            try:
                if self.headers.get('Content-Type','').split(';')[0].lower() != 'application/json':
                    return self._error(415, 'JSON required')
                body = self._decode_body()
                action = path.rsplit('/',1)[-1]
                expected = {'search':{'query','offset'},'favorite':{'archive'},'history':{'enabled','clear'}}.get(action,{'entry'})
                if not isinstance(body,dict) or set(body) != expected | {'confirm'} or body['confirm'] is not True:
                    raise ValueError('Explicit confirmation and valid reader parameters required')
                reader = self.server.survival_reader
                if reader is None:
                    return self._error(503, 'Survival reader unavailable')
                if action == 'search':
                    return self._json(200, reader.search(body['query'],body['offset']))
                if action == 'history':
                    if body['enabled'] is not None and type(body['enabled']) is not bool or type(body['clear']) is not bool:
                        raise ValueError('Invalid history settings')
                    return self._json(200, reader.reading.settings(enabled=body['enabled'],clear=body['clear']))
                if action == 'favorite':
                    return self._json(200, reader.location_action('bookmark',reader.archive_entry(body['archive'])))
                return self._json(200, reader.location_action(action,body['entry']))
            except (ValueError,TypeError) as exc:
                return self._error(400,str(exc))
            except (OSError,sqlite3.Error):
                return self._error(503,'Survival reader or storage unavailable')
        if path in ('/api/emergency/survival-library/packs/preview','/api/emergency/survival-library/packs/stage'):
            try:
                if self.headers.get('Content-Type','').split(';')[0].lower() != 'application/json':
                    return self._error(415,'JSON required')
                body = self._decode_body()
                stage = path.endswith('/stage')
                required = {'packs','profile','confirm','token'} if stage else {'packs','profile'}
                if not isinstance(body,dict) or set(body)!=required or (stage and body['confirm'] is not True):
                    raise ValueError('Invalid pack request or missing explicit confirmation')
                manager = self.server.survival_downloads
                if manager is None: return self._error(503,'Survival downloads unavailable')
                return self._json(202 if stage else 200, manager.stage_pack(body['packs'],body['profile'],body['token']) if stage else manager.pack_plan(body['packs'],body['profile']))
            except (ValueError,TypeError) as exc:
                return self._error(400,str(exc))
            except (OSError,sqlite3.Error):
                return self._error(503,'Survival pack storage unavailable')
        if path in tuple('/api/emergency/survival-library/downloads/'+a for a in ('start','pause','resume','cancel')):
            try:
                if self.headers.get('Content-Type','').split(';')[0].lower() != 'application/json':
                    return self._error(415,'JSON required')
                body = self._decode_body()
                if not isinstance(body,dict) or set(body) != {'confirm','id'} or body['confirm'] is not True:
                    raise ValueError('Explicit confirmation and ID required')
                manager = self.server.survival_downloads
                if manager is None: return self._error(503,'Survival downloads unavailable')
                action = path.rsplit('/',1)[-1]
                return self._json(202, manager.start(body['id']) if action=='start' else manager.action(action,body['id']))
            except (ValueError,TypeError) as exc:
                return self._error(400,str(exc))
            except (OSError,sqlite3.Error):
                return self._error(503,'Survival download storage unavailable')
        if path == '/api/emergency/survival-library/catalog/refresh':
            try:
                body = self._decode_body()
                if not isinstance(body, dict) or set(body) != {'confirm'} or body['confirm'] is not True:
                    raise ValueError('Explicit confirmation required')
                if self.server.survival_catalog is None:
                    return self._error(503, 'Survival catalog unavailable')
                return self._json(202, self.server.survival_catalog.start())
            except (ValueError, TypeError) as exc:
                return self._error(400, str(exc))
        if path in ('/api/emergency/survival-library/reader/start', '/api/emergency/survival-library/reader/stop', '/api/emergency/survival-library/default-storage'):
            try:
                body = self._decode_body()
                start = path.endswith('/start')
                if not isinstance(body, dict) or set(body) != ({'confirm', 'archive'} if start else {'confirm'}) or body['confirm'] is not True:
                    raise ValueError('Explicit confirmation required')
                library = self.server.survival_library
                reader = self.server.survival_reader
                if library is None or reader is None:
                    return self._error(503, 'Survival Library unavailable')
                if path.endswith('/default-storage'):
                    from contextlib import nullcontext
                    manager = self.server.survival_downloads
                    with manager.lock if manager else nullcontext():
                        if manager and manager.active: raise ValueError('Pause the download before changing storage')
                        self.server.survival_sharing.stop()
                        reader.stop()
                        default = library.db_path.parent / 'survival-library'
                        default.mkdir(mode=0o700, exist_ok=True)
                        if default.is_symlink() or not default.is_dir():
                            raise ValueError('Default library folder is not a regular directory')
                        return self._json(200, library.set_root(default.resolve()))
                if start:
                    with reader.lock:
                        state = reader.start(body['archive'])
                        entry = reader.archive_entry(body['archive'])
                        reader.reading.put(**entry,opened=True)
                        return self._json(200,state)
                return self._json(200,reader.stop())
            except (ValueError, TypeError) as exc:
                return self._error(400, str(exc))
            except (OSError, sqlite3.Error):
                return self._error(503, 'Survival Library reader or storage unavailable')
        if path in ('/api/emergency/survival-library/storage', '/api/emergency/survival-library/scan'):
            try:
                body = self._decode_body()
                storage = path.endswith('/storage')
                if not isinstance(body, dict) or set(body) != ({'confirm', 'path'} if storage else {'confirm'}) or body['confirm'] is not True:
                    raise ValueError('Explicit confirmation required')
                library = self.server.survival_library
                if library is None:
                    return self._error(503, 'Survival Library index unavailable')
                if storage:
                    from contextlib import nullcontext
                    manager = self.server.survival_downloads
                    with manager.lock if manager else nullcontext():
                        if manager and manager.active: raise ValueError('Pause the download before changing storage')
                        self.server.survival_sharing.stop()
                        self.server.survival_reader.stop()
                        return self._json(200, library.set_root(body['path']))
                return self._json(200, library.scan())
            except (ValueError, TypeError, FileNotFoundError, NotADirectoryError) as exc:
                return self._error(400, str(exc))
            except (OSError, sqlite3.Error):
                return self._error(503, 'Survival Library storage unavailable')
        if path == '/api/cellular/coverage/downloads/trip-plan':
            from .coverage_trip import trip_plan
            from .coverage_downloads import inventory
            try:
                body = self._decode_body()
                if not isinstance(body, dict) or set(body) != {'points'}:
                    raise ValueError('Planned route points required')
                return self._json(200, trip_plan(body['points'], inventory(self.server.cellular_catalog.path.parent/'fcc-coverage')))
            except (ValueError, TypeError, OverflowError) as exc: return self._error(400, str(exc))
            except (OSError, sqlite3.Error): return self._error(503, 'Local coverage inventory unavailable')
        if path in ('/api/cellular/coverage/downloads/start','/api/cellular/coverage/downloads/pause','/api/cellular/coverage/downloads/resume','/api/cellular/coverage/downloads/update','/api/cellular/coverage/downloads/remove','/api/cellular/coverage/downloads/cancel'):
            try:
                if self.headers.get('Content-Type','').split(';')[0].lower() != 'application/json':
                    return self._error(415,'JSON required')
                body=self._decode_body()
                action=path.rsplit('/',1)[-1]
                start=action in ('start','update')
                if not isinstance(body,dict) or set(body)!=({'confirm','states'} if start else {'confirm','state'} if action=='remove' else {'confirm'}) or body['confirm'] is not True:
                    raise ValueError('Explicit confirmation required')
                manager=self.server.coverage_transfers
                if action=='remove': return self._json(200,manager.remove(body['state']))
                return self._json(202,manager.start(body['states'],update=action=='update') if start else manager.pause() if action=='pause' else manager.cancel() if action=='cancel' else manager.resume())
            except ValueError as exc: return self._error(400,str(exc))
            except (OSError,sqlite3.Error): return self._error(503,'Coverage storage unavailable')
        if path == '/api/cellular/reference/coverage/import':
            from .cellular_catalog import MAX_FILE, CARRIERS
            from datetime import date
            self.close_connection = True
            if self.headers.get('Content-Type','').split(';')[0].lower() != 'application/octet-stream':
                return self._error(415,'Select a local WGS84 GeoJSON coverage file')
            try:
                length = int(self.headers.get('Content-Length','0'))
                if not 1 <= length <= MAX_FILE:
                    return self._error(413,'Coverage file must be 1 byte–128 MiB; split large regional files')
                q = parse_qs(urlparse(self.path).query, keep_blank_values=True)
                limits = {'carrier':16,'pack':80,'date':10,'technology':60,'environment':80,'confirm':4}
                if set(q) != set(limits) or any(len(q[k]) != 1 or not q[k][0].strip() or len(q[k][0]) > v for k,v in limits.items()):
                    raise ValueError('Carrier, pack name, date, technology, environment and explicit confirmation required')
                meta = {k:v[0].strip() for k,v in q.items()}
                if meta['carrier'] not in CARRIERS or meta['confirm'] != 'true':
                    raise ValueError('Valid carrier and explicit confirmation required')
                if date.fromisoformat(meta['date']).isoformat() != meta['date']:
                    raise ValueError('Use an ISO coverage date YYYY-MM-DD')
                with tempfile.TemporaryDirectory(prefix='openrf-coverage-') as folder:
                    f = Path(folder)/'coverage.geojson'
                    with f.open('wb') as out:
                        remaining = length
                        while remaining:
                            chunk = self.rfile.read(min(remaining, 1024*1024))
                            if not chunk: raise ValueError('Incomplete local file transfer')
                            out.write(chunk); remaining -= len(chunk)
                    count = self.server.cellular_catalog.replace_coverage(meta['carrier'],meta['pack'],f,meta['date'],meta['technology'],meta['environment'])
                return self._json(201,{'count':count,'carrier':meta['carrier'],'pack':meta['pack']})
            except (ValueError,TypeError,AttributeError,IndexError,OverflowError) as exc:
                return self._error(400,'Coverage import failed: '+str(exc)[:240])
            except (OSError,sqlite3.Error):
                return self._error(503,'Local coverage import or storage unavailable; previous pack retained')
        if path == '/api/cellular/reference/refresh':
            try:
                body = self._decode_body()
                if not isinstance(body,dict) or set(body)!={'confirm'} or body['confirm'] is not True: raise ValueError('Explicit confirmation required')
                return self._json(202,self.server.cellular_catalog.refresh())
            except ValueError as exc: return self._error(400,str(exc))
            except (OSError, sqlite3.Error): return self._error(503,'Cellular reference cache unavailable')
        if path in ('/api/mesh/public/refresh','/api/mesh/public/clear','/api/mesh/public/meshtastic/refresh','/api/mesh/public/meshtastic/clear','/api/mesh/public/reticulum/refresh','/api/mesh/public/reticulum/clear'):
            from .public_mesh import DirectoryError
            try:
                body = self._decode_body()
                if not isinstance(body, dict) or set(body) != {'confirm'} or body['confirm'] is not True:
                    raise ValueError('Explicit confirmation required')
                directory = self.server.public_reticulum if '/reticulum/' in path else self.server.public_meshtastic if '/meshtastic/' in path else self.server.public_mesh
                result = directory.refresh() if path.endswith('/refresh') else directory.clear()
                return self._json(200, result)
            except ValueError as exc:
                return self._error(400, str(exc))
            except DirectoryError as exc:
                return self._error(409, str(exc))
            except OSError:
                return self._error(503, 'Public directory storage unavailable')
        if path in ('/api/mesh/dashboard/history/settings','/api/mesh/dashboard/history/clear'):
            try:
                if self.server.mesh_history is None: raise OSError('History unavailable')
                data = self._decode_body()
                if path.endswith('/clear'):
                    if not isinstance(data, dict) or set(data) != {'confirm'} or data['confirm'] is not True:
                        raise ValueError('Explicit confirmation required')
                    return self._json(200, self.server.mesh_history.clear())
                return self._json(200, self.server.mesh_history.configure(data))
            except (ValueError, TypeError) as exc:
                return self._error(400, str(exc))
            except (OSError, sqlite3.Error):
                return self._error(503, 'Local mesh history unavailable')
        if path == '/api/surveillance/schedules' or path == '/api/surveillance/schedules/arm':
            if urlparse(self.path).query:
                return self._error(400, 'Schedule action does not accept query parameters')
            try:
                data = self._decode_body()
                if path.endswith('/arm'):
                    if not isinstance(data, dict) or set(data) != {'armed'}:
                        raise SurveillanceError('Provide an explicit armed true/false setting')
                    return self._json(200, self.server.surveillance_schedules.arm(data['armed']))
                return self._json(200, self.server.surveillance_schedules.add(data))
            except (SurveillanceError, ValueError, TypeError) as exc:
                return self._error(409, str(exc))
        if path in ('/api/surveillance/cleanup/preview', '/api/surveillance/cleanup/apply'):
            try:
                data = self._decode_body()
                if not isinstance(data, dict) or type(data.get('days')) is not int:
                    raise SurveillanceError('A retention age in whole days is required')
                if path.endswith('/preview'):
                    if set(data) != {'days'}:
                        raise SurveillanceError('Invalid preview fields')
                    return self._json(200, self.server.surveillance_recordings.cleanup_preview(data['days']))
                if set(data) != {'days', 'ids'}:
                    raise SurveillanceError('Invalid cleanup fields')
                return self._json(200, self.server.surveillance_recordings.cleanup_apply(data['days'], data['ids']))
            except (SurveillanceError, ValueError) as exc:
                return self._error(400, str(exc))
        motion_match = re.fullmatch(r'/api/surveillance/recordings/([1-9][0-9]{0,9})/motion-scan', path)
        if motion_match:
            if urlparse(self.path).query:
                return self._error(400, 'Motion scan does not accept query parameters')
            try:
                data = self._decode_body()
                if not isinstance(data, dict) or set(data) != {'sensitivity'}:
                    raise SurveillanceError('Motion scan requires a sensitivity setting')
                return self._json(200, self.server.surveillance_motion.scan(int(motion_match.group(1)), data['sensitivity']))
            except (SurveillanceError, ValueError) as exc:
                return self._error(409, str(exc))
        live_motion_action = re.fullmatch(r'/api/surveillance/cameras/([1-9][0-9]{0,9})/motion/(start|stop)', path)
        if live_motion_action:
            if urlparse(self.path).query:
                return self._error(400, 'Live motion action does not accept query parameters')
            try:
                ident = int(live_motion_action.group(1))
                if live_motion_action.group(2) == 'stop':
                    return self._json(200, self.server.surveillance_live_motion.stop(ident))
                body = self._decode_body()
                if not isinstance(body, dict) or set(body) != {'sensitivity'}:
                    raise SurveillanceError('Choose a sensitivity before starting live motion')
                source = self.server.surveillance_store.get_source(ident)
                return self._json(200, self.server.surveillance_live_motion.start(source, body['sensitivity']))
            except SurveillanceError as exc:
                return self._error(409, str(exc))
        action = re.fullmatch(r'/api/surveillance/cameras/([1-9][0-9]{0,9})/(record|stop|snapshot)', path)
        if action:
            if urlparse(self.path).query:
                return self._error(400, 'Camera action does not accept query parameters')
            try:
                camera = self.server.surveillance_store.get_source(int(action.group(1)))
                op = action.group(2)
                if op == 'stop':
                    self.server.surveillance_schedules.pause_camera(camera['id'])
                    if camera['id'] not in self.server.surveillance_recordings.active:
                        return self._json(200, {'state': 'STOPPED', 'note': 'Scheduled recording stopped for the current window.'})
                result = (self.server.surveillance_recordings.start(camera) if op == 'record' else
                          self.server.surveillance_recordings.stop(camera['id']) if op == 'stop' else
                          self.server.surveillance_recordings.snapshot(camera))
                return self._json(200, result)
            except SurveillanceError as exc:
                return self._error(409, str(exc))
        ptz_action = re.fullmatch(r'/api/surveillance/cameras/([1-9][0-9]{0,9})/ptz', path)
        if ptz_action:
            if urlparse(self.path).query:
                return self._error(400, 'Camera controls do not accept query parameters')
            try:
                source = self.server.surveillance_store.get_source(int(ptz_action.group(1)))
                if source['source'] != 'USB':
                    raise SurveillanceError('Network camera PTZ is not supported in this release')
                return self._json(200, set_usb_ptz(source['location'], self._decode_body()))
            except (SurveillanceError, ValueError, TypeError) as exc:
                return self._error(409, str(exc))
        probe_match = re.fullmatch(r'/api/surveillance/cameras/([1-9][0-9]{0,9})/probe', path)
        if probe_match:
            if urlparse(self.path).query:
                return self._error(400, 'Camera check does not accept query parameters')
            if not self.server.surveillance_probe_lock.acquire(blocking=False):
                return self._error(429, 'Another camera diagnostic is in progress')
            try:
                try:
                    source = self.server.surveillance_store.get_source(int(probe_match.group(1)))
                except SurveillanceError as exc:
                    return self._error(404, str(exc))
                if source['source'] == 'USB':
                    return self._json(200, {'state': 'DEVICE_PRESENT' if Path(source['location']).exists() else 'UNAVAILABLE',
                                            'detail': 'Local V4L2 device path exists (not a verified video stream).' if Path(source['location']).exists() else 'USB video device is not present.'})
                return self._json(200, probe_camera(source['location']))
            finally:
                self.server.surveillance_probe_lock.release()
        if path == '/api/surveillance/cameras' or re.fullmatch(r'/api/surveillance/cameras/[1-9][0-9]{0,9}', path):
            try:
                body = self._decode_body()
                match = re.fullmatch(r'/api/surveillance/cameras/([1-9][0-9]{0,9})', path)
                if match and self.server.surveillance_live_motion.status().get('camera_id') == int(match.group(1)) and self.server.surveillance_live_motion.status().get('state') in ('STARTING', 'MONITORING', 'STOPPING'):
                    raise SurveillanceError('Stop the live motion monitor before editing this camera')
                result = self.server.surveillance_store.save(body, int(match.group(1)) if match else None)
                return self._json(200 if match else 201, result)
            except (SurveillanceError, ValueError, TypeError) as exc:
                return self._error(400, str(exc))
        if path == '/api/terrain/import':
            if self.headers.get('Content-Type','').lower().split(';')[0]!='application/octet-stream':
                return self._error(415,'Select a local .hgt terrain file')
            try:declared=int(self.headers.get('Content-Length','0'))
            except ValueError:return self._error(400,'Invalid HGT upload length')
            if declared not in HGT_SIZES:
                self.close_connection=True
                return self._error(413,'Only raw 1201×1201 or 3601×3601 SRTM-compatible HGT files are accepted')
            try:
                installed=import_terrain_hgt(self.server.terrain_directory,
                    self.headers.get('X-OpenRF-Terrain-Name',''),
                    unquote(self.headers.get('X-OpenRF-Terrain-Source','')),
                    self.rfile,declared,self.server.terrain_lock)
                return self._json(201,installed)
            except (TerrainError,OSError) as exc:
                self.close_connection=True
                return self._error(400,str(exc))
        if path.startswith('/api/maps/areas/') and path.endswith('/import-xyz'):
            # Locally selected raster tile ZIP only. Never fetch provider URLs,
            # download tiles, or accept arbitrary target paths from the client.
            area_id = path[len('/api/maps/areas/'):-len('/import-xyz')]
            if self.headers.get('Content-Type', '').lower().split(';')[0] not in ('application/zip', 'application/octet-stream'):
                return self._error(415, 'Select a local .zip raster tile archive')
            try:
                declared = int(self.headers.get('Content-Length', '0'))
            except ValueError:
                return self._error(400, 'Invalid ZIP size')
            if not 100 <= declared <= MAX_ZIP_BYTES:
                self.close_connection = True
                return self._error(413, 'ZIP size must be 100 bytes–512 MiB')
            try:
                result = import_xyz_zip(self.server.map_directory, area_id,
                    self.headers.get('X-OpenRF-Map-Id', ''), self.rfile, declared,
                    unquote(self.headers.get('X-OpenRF-Attribution', '')),
                    unquote(self.headers.get('X-OpenRF-Source-Name', '')),
                    self.headers.get('X-OpenRF-Tile-Scheme', 'xyz').lower(),
                    self.headers.get('X-OpenRF-Rights-Confirmed', '') == 'true',
                    self.server.map_lock)
                return self._json(201, result)
            except (MapBusy, MapExists) as exc:
                self.close_connection = True
                return self._error(409, str(exc))
            except (AreaError, TileArchiveError, ValueError, OSError) as exc:
                self.close_connection = True
                return self._error(400, str(exc))
        if path == '/api/cameras/snapshot/upload':
            # Explicit operator-selected local GeoJSON(.gz) backup; never accept
            # filesystem paths or arbitrary URLs supplied by the browser.
            if self.headers.get('Content-Type','').split(';')[0].lower()!='application/octet-stream':
                return self._error(415,'Select a local GeoJSON or GeoJSON.gz file')
            try:declared=int(self.headers.get('Content-Length','0'))
            except ValueError:return self._error(400,'Invalid uploaded file length')
            if not 100<=declared<=national_alpr.MAX_DOWNLOAD_BYTES:
                self.close_connection=True
                return self._error(413,'Snapshot file must be 100 bytes to 128 MiB')
            if self.server.national_alpr_manager.status()['running']:
                self.close_connection=True
                return self._error(409,'An ALPR import is already running')
            temp_path=None
            try:
                with tempfile.NamedTemporaryFile(prefix='.alpr-upload-',suffix='.geojson',
                        dir=self.repo.path.parent,delete=False) as dest:
                    temp_path=Path(dest.name)
                    remaining=declared
                    while remaining:
                        chunk=self.rfile.read(min(65536,remaining))
                        if not chunk:raise ValueError('Incomplete file upload')
                        dest.write(chunk);remaining-=len(chunk)
                result=self.server.national_alpr_manager.start_uploaded(temp_path)
                temp_path=None
                return self._json(202,result)
            except (ValueError,OSError,national_alpr.SnapshotError) as exc:
                self.close_connection=True
                return self._error(400,str(exc))
            finally:
                if temp_path is not None:
                    temp_path.unlink(missing_ok=True)
        if path == '/api/maps/import':
            # A browser-selected file only. Never fetch a remote URL, traverse
            # arbitrary local filesystem paths, or decode the whole file in RAM.
            if self.headers.get('Content-Type', '').lower().split(';')[0] != 'application/octet-stream':
                return self._error(415, 'Select a local .mbtiles file for upload')
            try:
                declared = int(self.headers.get('Content-Length', '0'))
            except ValueError:
                return self._error(400, 'Invalid upload size')
            if not 100 <= declared <= MAX_IMPORT_BYTES:
                self.close_connection = True
                return self._error(413, 'Upload must be between 100 bytes and 1 GiB')
            map_id = self.headers.get('X-OpenRF-Map-Id', '')
            try:
                installed = import_map(self.server.map_directory, map_id,
                                       self.rfile, declared, self.server.map_lock)
                return self._json(201, {'map': installed})
            except MapExists as exc:
                self.close_connection = True
                return self._error(409, str(exc))
            except MapBusy as exc:
                self.close_connection = True
                return self._error(409, str(exc))
            except (MapNotFound, ValueError, OSError) as exc:
                self.close_connection = True
                return self._error(400, str(exc))
        try:
            body = self._decode_body()
            if path == '/api/weather/stations':
                return self._json(201, {'station': self.server.weather_store.create_station(body)})
            if path == '/api/weather/alerts':
                return self._json(200, {'settings': self.server.weather_store.save_alert_settings(body)})
            if path == '/api/weather/readings/manual':
                return self._json(201, {'reading': self.server.weather_store.add_manual(body)})
            if path == '/api/weather/import/csv':
                return self._json(201, self.server.weather_store.import_csv(body))
            if path == '/api/weather/import/weewx':
                return self._json(201, self.server.weather_store.import_weewx_csv(body))
            if path == '/api/weather/ecowitt/read':
                receipt = self.server.weather_store.read_ecowitt(body)
                return self._json(201 if receipt['saved'] else 200, {'reading': receipt})
            if path == '/api/weather/recording/start':
                try:
                    return self._json(202, self.server.weather_recorder.start(body))
                except WeatherRecordingError as exc:
                    return self._error(409 if 'already running' in str(exc) else 400, str(exc))
            if path == '/api/weather/recording/stop':
                if body:
                    raise ValueError('Recording stop request accepts an empty object only.')
                return self._json(200, self.server.weather_recorder.stop())
            if path == '/api/weather/rtl433/start':
                try:
                    with self.server.receiver_start_lock:
                        if self.server.ham_scan.status()['running'] or self.server.radio_receiver.status()['running'] or self.server.sdr_captures.status()['running']:
                            raise WeatherReceiverError('Stop radio reception and SDR spectrum sweeps before listening for weather sensors.', 'receiver_busy')
                        report = self.server.weather_receiver.start(body)
                    return self._json(202, {'run': report})
                except WeatherReceiverError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path == '/api/weather/rtl433/stop':
                if body:
                    raise ValueError('Weather stop request accepts an empty object only.')
                try:
                    return self._json(200, {'run': self.server.weather_receiver.stop()})
                except WeatherReceiverError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path == '/api/weather/rtl433/save':
                try:
                    reading = self.server.weather_receiver.save(body, self.server.weather_store)
                    return self._json(201, {'reading': reading})
                except WeatherReceiverError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path in ('/api/weather/serial/probe', '/api/weather/serial/read'):
                if not isinstance(body, dict) or set(body) != {'port'} or not isinstance(body.get('port'), str):
                    return self._error(400, 'Choose exactly one Linux USB serial port.')
                port = body['port']
                try:
                    reply = safe_weather_serial_query(self.server, port, snapshot=path.endswith('/read'))
                    if path.endswith('/read'):
                        return self._json(200, {'capture': self.server.weather_serial_receipts.remember(reply)})
                    return self._json(200, {'probe': reply})
                except WeatherSerialError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path == '/api/weather/serial/save':
                try:
                    return self._json(201, {'reading': self.server.weather_serial_receipts.save(body, self.server.weather_store)})
                except WeatherSerialError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if not isinstance(body, dict):
                raise ValueError('Expected a JSON object')
            if path in ('/api/network/wifi/scan', '/api/network/wifi/connect'):
                if self.headers.get('X-OpenRF-Wifi-Consent') != ('scan' if path.endswith('/scan') else 'connect'):
                    return self._error(403, 'Wi-Fi operations require an explicit local UI action')
                if not self.server.wifi_connection_lock.acquire(blocking=False):
                    return self._error(409, 'Another Wi-Fi operation is in progress')
                try:
                    if path.endswith('/scan'):
                        if body:
                            return self._error(400, 'Wi-Fi scan accepts no extra options')
                        try:
                            return self._json(200, list_wifi())
                        except WifiConnectionError as exc:
                            return self._error(exc.status, str(exc), exc.code)
                    if set(body) != {'ssid', 'password', 'confirm'}:
                        return self._error(400, 'Choose a network, enter a password if required, and confirm')
                    try:
                        return self._json(200, connect_wifi(body['ssid'], body['password'], body['confirm']))
                    except WifiConnectionError as exc:
                        return self._error(exc.status, str(exc), exc.code)
                finally:
                    self.server.wifi_connection_lock.release()
            if path.startswith('/api/bluetooth/'):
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
            if path == '/api/emergency/packs/install':
                return self._json(200, self.server.emergency_store.install_pack(body))
            if path == '/api/emergency/sos/draft':
                return self._json(201, {'record':self.server.emergency_store.add(compose_draft(body)),
                                        'transmitted':False})
            if path == '/api/emergency/protocol/prepare':
                frame=compose_checkin_frame(body)
                record=self.server.emergency_store.add({'kind':'sos_draft',
                    'title':f'ORF1 check-in · {body["person"].strip()}',
                    'details':frame['text']})
                return self._json(201,{'frame':frame,'draft_id':record['id'],'sent':False,
                    'note':'Prepared only; queue by explicit action, then send manually.'})
            if path == '/api/emergency/protocol/ack':
                if set(body)!={'message_id'}:
                    raise ValueError('Provide message_id only')
                return self._json(200,{'text':compose_ack(body['message_id']),'sent':False,
                    'note':'Text acknowledgment draft only; no reply transmitted.'})
            if path == '/api/emergency/preflight':
                if set(body)!={'key','checked'}:
                    raise ValueError('Preflight requires key and checked only')
                return self._json(200,self.server.emergency_store.set_preflight(body['key'],body['checked']))
            if path == '/api/navigation/trails/import':
                return self._json(201,{'trail':self.server.trail_store.import_gpx(body),
                    'note':'Sanitized user-supplied GPX coordinates stored separately and locally. Not a safe route.'})
            if path == '/api/navigation/breadcrumbs':
                if set(body) not in ({'label'},{'label','travel_mode'}):
                    raise ValueError('Track start requires label and optional travel_mode only')
                return self._json(201,{'session':self.server.breadcrumb_store.start(body['label'],body.get('travel_mode','pedestrian')),
                    'recording':'BROWSER_GEOLOCATION_ONLY','automatic_start':False})
            if path.startswith('/api/navigation/breadcrumbs/'):
                parts=path.split('/')
                if len(parts)!=6 or not parts[4].isascii() or not parts[4].isdecimal() or len(parts[4])>10:
                    raise ValueError('Invalid track action')
                ident=int(parts[4])
                if parts[5]=='points':
                    return self._json(201,self.server.breadcrumb_store.append(ident,body))
                if parts[5]=='stop':
                    if body:
                        raise ValueError('Stop requires an empty object')
                    return self._json(200,{'stopped':self.server.breadcrumb_store.stop(ident)})
                return self._error(404,'Unknown track action')
            if path == '/api/emergency/backup/create':
                if set(body)!={'passphrase'}:
                    raise ValueError('Backup requires passphrase only')
                encrypted=make_emergency_backup(self.server.repository.path,body['passphrase'])
                return self._send(200,encrypted,'application/octet-stream',
                    {'Content-Disposition':'attachment; filename="openrf-private-backup.orfbak"'})
            if path == '/api/emergency/backup/inspect':
                if set(body)!={'passphrase','bundle'} or not isinstance(body['bundle'],str):
                    raise ValueError('Preview requires passphrase and encrypted bundle')
                return self._json(200,inspect_emergency_backup(body['bundle'].encode('utf-8'),body['passphrase']))
            if path == '/api/emergency/outbox':
                if set(body)!={'draft_id','transport','destination','channel','text'}:
                    raise ValueError('Invalid offline queue fields')
                draft_id=body['draft_id']
                if type(draft_id) is not int or not 1<=draft_id<=2_147_483_647:
                    raise ValueError('Invalid SOS draft ID')
                if body['transport']=='meshtastic':
                    if body['destination']=='^all':
                        raise ValueError('Emergency queue requires a direct recipient')
                    try:
                        selected=validate_mesh_send({'text':body['text'],'destination':body['destination'],'channel':body['channel']})
                    except MeshError as exc:
                        return self._error(exc.status,str(exc),exc.code)
                elif body['transport']=='reticulum':
                    if body['channel'] is not None:
                        raise ValueError('Reticulum queue does not use a channel')
                    try:
                        selected=validate_lxmf_message({'text':body['text'],'destination':body['destination']})
                    except ReticulumError as exc:
                        return self._error(exc.status,str(exc),exc.code)
                    selected['channel']=None
                else:
                    raise ValueError('Unknown emergency transport')
                return self._json(201,{'entry':self.server.emergency_store.queue_message(draft_id,body['transport'],
                    selected['destination'],selected['channel'],selected['text']),
                    'sent':False,'note':'Stored locally only. Requires an explicit later send.'})
            if path == '/api/emergency/teams':
                if set(body)!={'group_name','alias','transport','destination','channel'}:
                    raise ValueError('Invalid team member fields')
                if body['transport']=='meshtastic':
                    if body['destination']=='^all':
                        raise ValueError('Team members must have direct radio addresses')
                    try:
                        selected=validate_mesh_send({'text':'Team address check',
                            'destination':body['destination'],'channel':body['channel']})
                    except MeshError as exc:
                        return self._error(exc.status,str(exc),exc.code)
                elif body['transport']=='reticulum':
                    if body['channel'] is not None:
                        raise ValueError('Reticulum does not use channel indices')
                    try:
                        selected=validate_lxmf_message({'text':'Team address check','destination':body['destination']})
                    except ReticulumError as exc:
                        return self._error(exc.status,str(exc),exc.code)
                    selected['channel']=None
                else:
                    raise ValueError('Unsupported group transport')
                return self._json(201,{'member':self.server.emergency_store.add_team_member(
                    body['group_name'],body['alias'],body['transport'],selected['destination'],selected['channel'])})
            if path == '/api/emergency/teams/queue':
                if set(body)!={'group_name','draft_id','text'} or type(body['draft_id']) is not int or not isinstance(body['text'],str):
                    raise ValueError('Invalid team queue fields')
                members=sorted((m for m in self.server.emergency_store.team_members() if m['group_name']==body['group_name']),key=lambda item:item['id'])
                deliveries=[{'member_id':member['id'],'text':body['text']} for member in members]
                return self._json(201,self.server.emergency_store.queue_team(body['draft_id'],body['group_name'],deliveries))
            if path == '/api/emergency/checkins':
                return self._json(201,{'checkin':self.server.emergency_store.add_checkin(body),
                                       'shared':False,'sent':False})
            if path == '/api/emergency/inbox/scan':
                if body:
                    raise ValueError('Inbox scan requires an empty object')
                mesh=self.server.mesh_manager.messages()
                reticulum=self.server.reticulum_manager.messages()
                count=self.server.emergency_store.import_radio_candidates('meshtastic',mesh.get('messages',[]))
                count+=self.server.emergency_store.import_radio_candidates('reticulum',reticulum.get('messages',[]))
                return self._json(200,{'new_candidates':count,'sent':False,'automatic_monitoring':False})
            if path.startswith('/api/emergency/inbox/'):
                parts=path.split('/')
                if len(parts)!=6 or not parts[4].isascii() or not parts[4].isdecimal() or len(parts[4])>10:
                    raise ValueError('Invalid inbox entry')
                return self._json(200,self.server.emergency_store.review_radio_candidate(int(parts[4]),parts[5],body))
            if path.startswith('/api/emergency/outbox/'):
                segments=path.split('/')
                if len(segments)!=6 or not segments[4].isascii() or not segments[4].isdecimal() or len(segments[4])>10:
                    raise ValueError('Invalid outbox request')
                entry_id=int(segments[4]);action=segments[5]
                if body:
                    raise ValueError('Outbox action requires an empty object')
                if action=='prepare-retry':
                    changed=self.server.emergency_store.prepare_queued_retry(entry_id)
                    return self._json(200 if changed else 409,{'ready':changed,'sent':False})
                if action!='send':
                    return self._error(404,'Unknown outbox action')
                entry=self.server.emergency_store.claim_queued(entry_id)
                if entry is None:
                    return self._error(409,'Outbox item is not ready. No transmission attempted.')
                status='SEND_FAILED_NOT_DELIVERED'
                result={}
                try:
                    if entry['transport']=='meshtastic':
                        result=self.server.mesh_manager.send({'text':entry['outbound_text'],
                            'destination':entry['destination'],'channel':entry['channel']})
                        status='SUBMITTED_TO_RADIO_NOT_DELIVERED' if result.get('submitted_to_radio') else status
                    else:
                        result=self.server.reticulum_manager.send({'text':entry['outbound_text'],
                            'destination':entry['destination']})
                        value=result.get('status')
                        if value in ('QUEUED_WITH_LXMF_NOT_DELIVERED','PATH_REQUESTED_NOT_SENT','NO_RECALLED_IDENTITY_NOT_SENT'):
                            status=value
                except (MeshError,ReticulumError) as exc:
                    logging.info('Explicit emergency queued send failed: %s',exc.code)
                except Exception:
                    logging.exception('Unexpected emergency queued send failure')
                self.server.emergency_store.finish_queued(entry_id,status)
                attempt=self.server.emergency_store.record_send_attempt(entry['draft_id'],entry['transport'],
                    entry['destination'],status,text=entry['outbound_text'],channel=entry['channel'],
                    packet_id=result.get('packet_id') if entry['transport']=='meshtastic' else None)
                return self._json(202,{'outbox_id':entry_id,'attempt':attempt,'delivered_to_person':False,
                    'note':'Submission/queueing does not prove recipient delivery.'})
            if path == '/api/emergency/sos/handoff':
                if set(body) != {'draft_id','transport','destination','channel','text'}:
                    raise ValueError('Invalid emergency handoff fields')
                draft_id=body['draft_id']
                if type(draft_id) is not int or draft_id<1 or draft_id>2_147_483_647:
                    raise ValueError('Invalid SOS draft ID')
                if not self.server.emergency_store.get_sos_draft(draft_id):
                    return self._error(404,'Unsent SOS draft not found')
                transport=body['transport']
                destination=body['destination']
                if not isinstance(destination,str):
                    raise ValueError('Invalid recipient')
                if transport == 'meshtastic':
                    if destination == '^all':
                        raise ValueError('Emergency handoff requires a specific Meshtastic node, not broadcast')
                    try:
                        validated=validate_mesh_send({'text':body['text'],'destination':destination,'channel':body['channel']})
                    except MeshError as exc:
                        return self._error(exc.status,str(exc),exc.code)
                    try:
                        result=self.server.mesh_manager.send(validated)
                    except MeshError as exc:
                        self.server.emergency_store.record_send_attempt(draft_id,transport,destination,'SEND_FAILED_NOT_DELIVERED',
                                                                        text=validated['text'],channel=validated['channel'])
                        return self._error(exc.status,str(exc),exc.code)
                    status='SUBMITTED_TO_RADIO_NOT_DELIVERED' if result.get('submitted_to_radio') else 'SEND_FAILED_NOT_DELIVERED'
                elif transport == 'reticulum':
                    if body['channel'] is not None:
                        raise ValueError('Reticulum handoff does not use a Meshtastic channel')
                    try:
                        validated=validate_lxmf_message({'text':body['text'],'destination':destination})
                    except ReticulumError as exc:
                        return self._error(exc.status,str(exc),exc.code)
                    try:
                        result=self.server.reticulum_manager.send(validated)
                    except ReticulumError as exc:
                        self.server.emergency_store.record_send_attempt(draft_id,transport,destination,'SEND_FAILED_NOT_DELIVERED',
                                                                        text=validated['text'])
                        return self._error(exc.status,str(exc),exc.code)
                    status=result.get('status')
                    if status not in ('QUEUED_WITH_LXMF_NOT_DELIVERED','PATH_REQUESTED_NOT_SENT','NO_RECALLED_IDENTITY_NOT_SENT'):
                        status='SEND_FAILED_NOT_DELIVERED'
                else:
                    raise ValueError('Choose Meshtastic or Reticulum')
                attempt=self.server.emergency_store.record_send_attempt(draft_id,transport,destination,status,
                    text=validated['text'],channel=validated['channel'] if transport=='meshtastic' else None,
                    packet_id=result.get('packet_id') if transport=='meshtastic' else None)
                return self._json(202,{'attempt':attempt,'delivered_to_person':False,
                                       'note':'Radio submission or LXMF queueing is NOT a confirmed human receipt.'})
            if path == '/api/emergency/library':
                return self._json(201, {'reference':self.server.emergency_store.add_reference(body)})
            if path == '/api/emergency/records':
                return self._json(201, {'record': self.server.emergency_store.add(body)})
            if path.startswith('/api/emergency/checklists/'):
                ident = path.rsplit('/', 1)[-1]
                if not ident.isascii() or not ident.isdecimal() or len(ident) > 10 or set(body) != {'completed'}:
                    raise ValueError('Invalid checklist update')
                updated = self.server.emergency_store.complete(int(ident), body['completed'])
                return self._json(200 if updated else 404, {'updated': updated})
            if path in ('/api/network/hotspot/start', '/api/network/hotspot/stop'):
                if urlparse(self.path).query:
                    raise ValueError('Hotspot actions accept no query parameters')
                try:
                    action = self.server.hotspot_manager.start if path.endswith('/start') else self.server.hotspot_manager.stop
                    return self._json(200, action(body))
                except HotspotError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path == '/api/radio/bluetooth/snapshot':
                if urlparse(self.path).query:
                    raise ValueError('Bluetooth snapshot accepts no query parameters')
                return self._json(200, ham_bluetooth.snapshot(body))
            if path == '/api/radio/cat/snapshot':
                if urlparse(self.path).query:
                    raise ValueError('CAT snapshot accepts no query parameters')
                return self._json(200, ham_cat.snapshot(body))
            if path == '/api/radio/aprs/plan':
                return self._json(200, ham_aprs_plan.save(self.repo, body))
            if path == '/api/radio/aprs/plan-clear':
                return self._json(200, ham_aprs_plan.clear(self.repo, body))
            if path.startswith('/api/radio/aprs/'):
                action = path.rsplit('/', 1)[-1]
                manager = self.server.ham_aprs
                if action == 'start': return self._json(202, manager.start(body))
                if action == 'import': return self._json(200, manager.import_text(body))
                if action in ('stop', 'clear') and not body:
                    return self._json(200, manager.stop() if action == 'stop' else manager.clear())
                return self._error(400, 'Unsupported APRS operation')
            if path == '/api/radio/operating/vfo':
                return self._json(200, ham_operating.save_vfo(self.repo, body))
            if path == '/api/radio/operating/memories':
                return self._json(200, ham_operating.save_memory(self.repo, body))
            if path == '/api/radio/profiles/import':
                if set(body) != {'name','model','csv'}:
                    raise ValueError('Import only a named CHIRP CSV radio profile.')
                return self._json(201,{'profile':chirp_channels.import_csv(self.repo,body['name'],body['model'],body['csv'])})
            if path == '/api/mesh/connect':
                try:
                    with self.server.messaging_port_lock:
                        reticulum = self.server.reticulum_manager.status()
                        if (isinstance(body.get('port'), str) and reticulum['enabled'] and
                                body['port'] in reticulum.get('rnode_ports',
                                                            [reticulum.get('rnode_port')])):
                            raise MeshError('That USB port is already assigned to the running Reticulum RNode. Stop Reticulum first.',
                                            'mesh_port_in_use_by_reticulum', 409)
                        core = self.server.meshcore_manager.status()
                        if body.get('port') == core.get('port') and core['state'] != 'DISCONNECTED':
                            raise MeshError('That USB port is reserved for MeshCore. Disconnect MeshCore first.',
                                            'mesh_port_in_use_by_meshcore', 409)
                        result = self.server.mesh_manager.connect(body)
                    return self._json(200, result)
                except MeshError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path.startswith('/api/meshcore/'):
                try:
                    manager = self.server.meshcore_manager
                    if path == '/api/meshcore/connect':
                        with self.server.messaging_port_lock:
                            port = body.get('port') if isinstance(body, dict) else None
                            mesh = self.server.mesh_manager.status()
                            if port == mesh.get('port') and mesh.get('state', 'CONNECTED' if mesh.get('connected') else 'DISCONNECTED') != 'DISCONNECTED':
                                raise MeshCoreError('That USB port is already in use by Meshtastic. Disconnect it first.',
                                                    'meshcore_port_in_use_by_meshtastic', 409)
                            reticulum = self.server.reticulum_manager.status()
                            if (port and reticulum['enabled'] and
                                    port in reticulum.get('rnode_ports', [reticulum.get('rnode_port')])):
                                raise MeshCoreError('That USB port is already assigned to a running Reticulum RNode. Stop Reticulum first.',
                                                    'meshcore_port_in_use_by_reticulum', 409)
                            result = manager.connect(body)
                        return self._json(200, result)
                    if path == '/api/meshcore/disconnect':
                        if body != {}:
                            raise MeshCoreError('Disconnect accepts an empty object.', 'meshcore_bad_request', 400)
                        with self.server.messaging_port_lock:
                            result = manager.disconnect()
                        return self._json(200, result)
                    if path == '/api/meshcore/refresh':
                        return self._json(200, manager.refresh(body))
                    if path == '/api/meshcore/send':
                        return self._json(202, manager.send(body))
                except MeshCoreError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path.startswith('/api/reticulum/'):
                try:
                    manager = self.server.reticulum_manager
                    if path == '/api/reticulum/start':
                        selected = body.get('rnode')
                        selected_ports = [selected.get('port')] if isinstance(selected, dict) else []
                        if isinstance(body.get('rnodes'), list):
                            selected_ports.extend(item.get('port') for item in body['rnodes'] if isinstance(item, dict))
                        with self.server.messaging_port_lock:
                            mesh = self.server.mesh_manager.status()
                            if mesh.get('state', 'CONNECTED' if mesh.get('connected') else 'DISCONNECTED') != 'DISCONNECTED' and mesh.get('port') in selected_ports:
                                raise ReticulumError('That USB port is already in use by Meshtastic. Disconnect Mesh messages first.',
                                                     'rnode_port_in_use_by_mesh', 409)
                            core = self.server.meshcore_manager.status()
                            if core['state'] != 'DISCONNECTED' and core.get('port') in selected_ports:
                                raise ReticulumError('That USB port is reserved for MeshCore. Disconnect MeshCore first.',
                                                     'rnode_port_in_use_by_meshcore', 409)
                            result = manager.start(body)
                        return self._json(200, result)
                    if path == '/api/reticulum/stop':
                        return self._json(200, manager.stop(body))
                    if path == '/api/reticulum/announce':
                        return self._json(200, manager.announce(body))
                    if path == '/api/reticulum/send':
                        return self._json(202, manager.send(body))
                    if path == '/api/reticulum/files/announce':
                        return self._json(200, manager.files_announce(body))
                    if path == '/api/reticulum/files/arm':
                        return self._json(200, manager.files_arm(body))
                    if path == '/api/reticulum/files/send':
                        return self._json(202, manager.files_send(body))
                    if path == '/api/reticulum/files/cancel':
                        return self._json(200, manager.files_cancel(body))
                    if path == '/api/reticulum/contacts':
                        return self._json(200, manager.save_contact(body))
                    if path == '/api/reticulum/contacts/delete':
                        return self._json(200, manager.delete_contact(body))
                    if path == '/api/reticulum/history':
                        return self._json(200, manager.set_history(body))
                    if path == '/api/reticulum/history/clear':
                        return self._json(200, manager.clear_history(body))
                except ReticulumError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path == '/api/mesh/disconnect':
                if body:
                    raise ValueError('Disconnect accepts an empty JSON object only')
                return self._json(200, self.server.mesh_manager.disconnect())
            if path == '/api/mesh/mode':
                try:
                    return self._json(200, self.server.mesh_manager.set_mode(body))
                except MeshError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path == '/api/mesh/history':
                try:
                    return self._json(200, self.server.mesh_manager.set_history(body))
                except MeshError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path == '/api/mesh/nodes/alias':
                try:
                    return self._json(200, self.server.mesh_manager.set_alias(body))
                except MeshError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path == '/api/mesh/history/clear':
                if body:
                    raise ValueError('Clear history accepts an empty object only.')
                return self._json(200, self.server.mesh_manager.clear_history())
            if path == '/api/mesh/send':
                try:
                    return self._json(202, self.server.mesh_manager.send(body))
                except MeshError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path == '/api/cameras/nationwide/update':
                if body: raise ValueError('Nationwide download accepts an empty JSON object only.')
                results={}
                for name,manager in [('alpr',self.server.national_alpr_manager),('traffic',self.server.national_traffic_manager)]:
                    try: results[name]=manager.start()
                    except national_alpr.SnapshotError:
                        results[name]=manager.status()  # Existing job continues.
                    except Exception as exc:
                        results[name]={'error':str(exc),'phase':'failed','running':False}
                return self._json(202,results)
            if path == '/api/cameras/traffic-snapshot/update':
                if body: raise ValueError('Nationwide download accepts an empty JSON object only.')
                try: return self._json(202,self.server.national_traffic_manager.start())
                except national_alpr.SnapshotError as exc: return self._error(409,str(exc))
            if path == '/api/cameras/snapshot/update':
                if body:
                    raise ValueError('Nationwide download accepts an empty JSON object only.')
                try:
                    return self._json(202,self.server.national_alpr_manager.start())
                except national_alpr.SnapshotError as exc:
                    return self._error(409,str(exc))
            if path == '/api/cameras':
                return self._json(201,{'camera':camera_catalog.add_manual(self.repo,body)})
            if path in ('/api/cameras/import-osm', '/api/cameras/import-start'):
                if set(body) not in ({'bounds'}, {'bounds', 'types'}):
                    raise ValueError('Import requires map bounds and optional camera categories.')
                if 'types' in body and body['types'] is None:
                    raise ValueError('Invalid camera import categories')
                try:
                    return self._json(202, self.server.camera_import_manager.start(body['bounds'], body.get('types')))
                except RuntimeError as exc:
                    return self._error(409, str(exc))
            if path in ('/api/radio/ham-live/start', '/api/radio/ham-live/poll', '/api/radio/ham-live/stop'):
                try:
                    if path.endswith('/start'):
                        with self.server.receiver_start_lock:
                            if self.server.ham_audio.status()['running']:
                                raise RadioError('Stop the short receive test first.', 'ham_busy')
                            return self._json(202, self.server.ham_live.start(body))
                    if path.endswith('/poll'):
                        return self._json(200, self.server.ham_live.poll(body))
                    return self._json(200, self.server.ham_live.stop_live(body))
                except RadioError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path in ('/api/radio/ham-audio/start', '/api/radio/ham-audio/stop', '/api/radio/ham-audio/discard'):
                try:
                    if path.endswith('/start'):
                        with self.server.receiver_start_lock:
                            if self.server.ham_live.status()['running']:
                                raise RadioError('Stop live reception first.', 'ham_busy')
                            return self._json(202, {'radio': self.server.ham_audio.start(body)})
                    if body:
                        raise ValueError('Use an empty JSON object.')
                    if path.endswith('/stop'):
                        return self._json(200, {'radio': self.server.ham_audio.stop()})
                    self.server.ham_audio.discard()
                    return self._json(200, {'discarded': True})
                except RadioError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path == '/api/radio/ham-scan/start':
                try:
                    with self.server.receiver_start_lock:
                        if self.server.sdr_captures.status()['running'] or self.server.weather_receiver.status()['running']:
                            raise RadioError('Stop other SDR operations before scanning.', 'receiver_busy')
                        result = self.server.ham_scan.start(self.repo, body)
                    return self._json(202, result)
                except RadioError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path == '/api/radio/ham-scan/stop':
                if body:
                    raise ValueError('Stop accepts an empty JSON object only')
                return self._json(200, self.server.ham_scan.stop())
            if path == '/api/radio/start':
                if set(body) != {'frequency_mhz', 'mode', 'duration_seconds'}:
                    raise ValueError('Receive requests accept frequency_mhz, mode and duration_seconds only')
                try:
                    with self.server.receiver_start_lock:
                        if self.server.sdr_captures.status()['running']:
                            raise RadioError('Stop the SDR spectrum sweep before starting radio reception.', 'receiver_busy')
                        if self.server.weather_receiver.status()['running']:
                            raise RadioError('Stop the rtl_433 weather listen before starting radio reception.', 'receiver_busy')
                        if self.server.ham_scan.status()['running']:
                            raise RadioError('Stop Ham Radio scanning first.', 'receiver_busy')
                        record = self.server.radio_receiver.start(body)
                    return self._json(202, {'radio': record})
                except RadioError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path == '/api/radio/stop':
                if body:
                    raise ValueError('Stop accepts an empty JSON object only')
                try:
                    with self.server.receiver_start_lock:
                        if self.server.ham_scan.status()['running']:
                            raise RadioError('Stop the scan from Ham Radio.', 'receiver_busy')
                        return self._json(200, {'radio': self.server.radio_receiver.stop()})
                except RadioError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path == '/api/sdr/capture/start':
                if set(body) - {'start_mhz', 'stop_mhz', 'step_khz', 'duration_seconds', 'survey_location', 'session_id'}:
                    raise ValueError('Unexpected SDR capture fields; no browser-supplied RF readings accepted')
                settings = {key: value for key, value in body.items() if key not in ('survey_location', 'session_id')}
                session_id = body.get('session_id')
                if session_id is not None:
                    if type(session_id) is not int or session_id < 1:
                        raise ValueError('Invalid investigation ID')
                    if not any(row['id'] == session_id and row['status'] == 'ACTIVE' for row in self.repo.sessions()):
                        raise ValueError('Investigation must exist and be active at sweep start')
                try:
                    with self.server.receiver_start_lock:
                        if self.server.ham_scan.status()['running'] or self.server.radio_receiver.status()['running']:
                            raise CaptureError('Stop radio reception before starting an SDR spectrum sweep.', 'receiver_busy')
                        if self.server.weather_receiver.status()['running']:
                            raise CaptureError('Stop the rtl_433 weather listen before starting an SDR sweep.', 'receiver_busy')
                        record = self.server.sdr_captures.start(settings, survey_location=body.get('survey_location'), session_id=session_id)
                    return self._json(202, {'capture': record})
                except CaptureError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path == '/api/sdr/capture/stop':
                if body:
                    raise ValueError('Stop request takes no measurement data')
                try:
                    return self._json(200, {'capture': self.server.sdr_captures.stop()})
                except CaptureError as exc:
                    return self._error(exc.status, str(exc), exc.code)
            if path == '/api/maps/areas':
                if set(body) - {'name', 'bounds', 'minzoom', 'maxzoom'}:
                    raise ValueError('Unexpected map area fields')
                created = save_area(self.server.map_directory, body.get('name'), body.get('bounds'),
                                    body.get('minzoom'), body.get('maxzoom'), self.server.map_lock)
                return self._json(201, {'area': created})
            if path == '/api/maps/topographic/start':
                if set(body) != {'area_id', 'map_id', 'confirm_network'}:
                    raise ValueError('Topographic download needs a saved area, safe output filename and explicit network confirmation')
                try:
                    return self._json(202, {'download': self.server.topo_jobs.start(
                        body['area_id'], body['map_id'], body['confirm_network'])})
                except (TopoError, AreaError, MapExists, MapBusy) as exc:
                    return self._error(409, str(exc))
            if path == '/api/maps/topographic/cancel':
                if body:
                    raise ValueError('Cancellation accepts no fields')
                return self._json(200, {'download': self.server.topo_jobs.cancel()})
            if path == '/api/maps/trips/estimate':
                if urlparse(self.path).query or set(body) != {'points','corridor_miles','minzoom','maxzoom','source'}:
                    raise ValueError('Trip map estimate accepts only route points, corridor, zoom range and source')
                return self._json(200, {'estimate': estimate_trip(**body)})
            if path == '/api/maps/trips/start':
                if urlparse(self.path).query or set(body) != {'points','corridor_miles','minzoom','maxzoom','source','preview_id','map_id','confirm_network'}:
                    raise ValueError('Trip download requires an unchanged preview, new filename and explicit USGS consent')
                try:
                    return self._json(202, {'download': self.server.trip_map_jobs.start(body)})
                except (TripMapError, MapExists, MapBusy) as exc:
                    return self._error(409, str(exc))
            if path == '/api/maps/trips/cancel':
                if body or urlparse(self.path).query:
                    raise ValueError('Trip download cancellation accepts an empty JSON object only')
                return self._json(200, {'download': self.server.trip_map_jobs.cancel()})
            if path.startswith('/api/maps/areas/') and path.endswith('/build'):
                if set(body) - {'source_map_id', 'output_map_id', 'rights_confirmed'}:
                    raise ValueError('Unexpected map build fields; remote URLs are not supported')
                area_id = path[len('/api/maps/areas/'):-len('/build')]
                built = build_subset(self.server.map_directory, area_id,
                    body.get('source_map_id'), body.get('output_map_id'),
                    body.get('rights_confirmed'), self.server.map_lock)
                return self._json(201, built)
            if path == '/api/navigation/geocoding/config':
                if set(body) != {'maptiler_key'}:
                    raise ValueError('Only maptiler_key may be configured.')
                return self._json(200, save_maptiler_key(body['maptiler_key']))
            if path == '/api/navigation/elevation-profile':
                if set(body) != {'points', 'allow_online'}:
                    raise ValueError('Terrain profile requires only sampled route points and explicit online permission')
                try:
                    data = terrain_profile(self.server.map_directory, body['points'],
                                           body['allow_online'], self.server.elevation_lock,
                                           terrain_folder=self.server.terrain_directory)
                    return self._json(200, {'profile': data})
                except ElevationError as exc:
                    return self._error(422, str(exc), 'terrain_elevation_unavailable')
            if path == '/api/navigation/route-coverage':
                if urlparse(self.path).query:
                    raise ValueError('Offline route coverage accepts no query parameters')
                if set(body) != {'points'}:
                    raise ValueError('Only sampled route coordinates are accepted for offline coverage')
                return self._json(200, route_coverage_report(
                    points=body['points'], route_status=local_status(),
                    vector_status=vector_maps.status(),
                    raster_maps=available_maps(self.server.map_directory),
                    vector_probe=vector_maps.tile,
                    raster_probe=lambda map_id, z, x, y: tile_bytes(
                        self.server.map_directory, map_id, z, x, y)))
            if path == '/api/navigation/route':
                if set(body) not in ({'locations'}, {'locations', 'options'}):
                    raise ValueError('Only route locations and optional routing preferences are allowed.')
                try:
                    result = local_route(body['locations'], **({'options':body['options']} if 'options' in body else {}))
                    return self._json(200, {'route': result, 'camera_report': camera_routes.route_cameras(self.repo, result)
                                            if result.get('travel_mode')!='pedestrian' else None})
                except RouteUnavailable as exc:
                    return self._error(503, str(exc), 'routing_unavailable')
                except RouteError as exc:
                    return self._error(422, str(exc), 'routing_error')
            if path == '/api/navigation/camera-comparison':
                if not {'locations','types'} <= set(body) or set(body)-{'locations','types','options','mode'}:
                    raise ValueError('Only route locations, camera categories, priority mode and optional preferences are accepted.')
                try:
                    extra={key:body[key] for key in ('options','mode') if key in body}
                    data = camera_routes.compare(self.repo, body['locations'], body['types'], **extra)
                    return self._json(200, data)
                except RouteUnavailable as exc:
                    return self._error(503, str(exc), 'routing_unavailable')
                except RouteError as exc:
                    return self._error(422, str(exc), 'routing_error')
            if path == '/api/navigation/destinations':
                return self._json(201, {'destination': self.repo.add_destination(body)})
            if path == '/api/survey/waypoints':
                return self._json(201, {'waypoint': self.repo.record_waypoint(body)})
            if path == '/api/observations':
                # Do not let a manual browser entry falsely claim a measured hardware source.
                body['source'] = 'MANUAL'
                body['source_device'] = 'Manual browser entry'
                return self._json(201, self.repo.add_observation(body))
            if path == '/api/sessions':
                if set(body) - {'name', 'receiver_plan', 'site_label', 'objective', 'field_notes'}:
                    raise ValueError('Unknown investigation creation field')
                plan = {k: v for k, v in body.items() if k != 'name'}
                return self._json(201, self.repo.begin_session(body.get('name'), **plan))
            if path.startswith('/api/sessions/') and path.endswith('/plan'):
                ident = path[len('/api/sessions/'):-len('/plan')]
                if not ident.isascii() or not ident.isdecimal() or not 1 <= len(ident) <= 10:
                    raise ValueError('Invalid investigation ID')
                return self._json(200, {'session': self.repo.update_session_plan(int(ident), body)})
            if path.startswith('/api/sessions/') and path.endswith('/stop'):
                session_id = int(path.split('/')[3])
                return self._json(200, {'stopped': self.repo.stop_session(session_id)})
            if path in ('/api/sensors/serial/probe', '/api/sensors/serial/snapshot'):
                # Serialize the physical exchange, but RELEASE the mutex before
                # writing HTTP response bytes. Clients can issue the next request
                # immediately upon receiving a response (probe -> snapshot).
                allowed = {'port'} if path.endswith('/probe') else {'port', 'survey_location', 'session_id'}
                if set(body) - allowed:
                    raise ValueError('Unexpected fields: measured data cannot be submitted by the browser.')
                if not self.server.serial_lock.acquire(blocking=False):
                    return self._error(409, 'Another USB serial request is in progress.')
                try:
                    port = body.get('port')
                    current_ports = enumerate_serial_ports()
                    if port not in current_ports or not isinstance(port, str):
                        reply_status, reply = 409, {'error': 'Selected USB serial port is unavailable; refresh hardware inventory.'}
                    else:
                        try:
                            result = query_port(port, current_ports, snapshot=path.endswith('/snapshot'))
                        except SerialSensorError as exc:
                            self.server.serial_last_probe = {'port': port, 'status': 'failed',
                                'detail': str(exc), 'error_code': exc.code,
                                'at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
                            reply_status, reply = 409, {'error': str(exc), 'error_code': exc.code}
                        else:
                            self.server.serial_last_probe = {'port': port, 'status': 'responding',
                                'hardware_id': result['hardware_id'], 'firmware_version': result.get('firmware_version'),
                                'at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                                'identity_verified': False}
                            if path.endswith('/probe'):
                                reply_status, reply = 200, result
                            else:
                                details = browser_location_details(body.get('survey_location'))
                                session_id = body.get('session_id')
                                reply_status, reply = 201, {'capture': self.repo.store_serial_capture(result, session_id, details),
                                                            'snapshot': result}
                finally:
                    self.server.serial_lock.release()
                return self._json(reply_status, reply)
            if path == '/api/ble/scan':
                if body:
                    raise ValueError('BLE scan request takes no client-provided RF data')
                if not self.server.ble_scan_lock.acquire(blocking=False):
                    return self._error(409, 'Another BLE scan is already in progress.', 'scan_busy')
                try:
                    now = time.monotonic()
                    if now - self.server.ble_scan_last < 15:
                        return self._error(429, 'Wait 15 seconds before another BLE scan.', 'scan_rate_limited')
                    self.server.ble_scan_last = now
                    try:
                        reply = self.server.ble_receipts.remember(ble_scan_once())
                        status_code = 200
                    except BleScanUnavailable as exc:
                        reply = {'error': str(exc), 'error_code': exc.code}
                        status_code = 409
                finally:
                    self.server.ble_scan_lock.release()
                return self._json(status_code, reply)
            if path == '/api/sensors/linux-ble/save':
                if set(body) - {'scan_id', 'address', 'survey_location', 'session_id'}:
                    raise ValueError('Unexpected BLE fields. The browser cannot submit measured RF data.')
                def save_ble(scan, device):
                    data, timestamp = verified_ble_observation(scan, device,
                        body.get('survey_location'), body.get('session_id'))
                    return self.repo.add_observation(data, observed_at_utc=timestamp)
                return self._json(201, self.server.ble_receipts.take(body.get('scan_id'), body.get('address'), save_ble))
            if path == '/api/wifi/scan':
                # Explicit foreground scan only. No background process or sensor data storage.
                if not self.server.wifi_scan_lock.acquire(blocking=False):
                    return self._error(409, 'A Wi-Fi scan is already in progress.')
                try:
                    now = time.monotonic()
                    if now - self.server.wifi_scan_last < 15:
                        return self._error(429, 'Wait at least 15 seconds before requesting another scan.')
                    self.server.wifi_scan_last = now
                    try:
                        return self._json(200, self.server.scan_receipts.remember(scan_once()))
                    except WifiScanUnavailable as exc:
                        return self._error(409, str(exc), error_code=exc.code)
                finally:
                    self.server.wifi_scan_lock.release()
            if path == '/api/sensors/networkmanager-wifi/save-scan':
                # Only server-retrieved network records are accepted; browser does
                # not supply signal values, device identifiers, or capture timestamps.
                def save_capture(scan, rows):
                    details = browser_location_details(body.get('survey_location'))
                    checked = [verified_wifi_observation(scan, row,
                               body.get('survey_location'), body.get('session_id')) for row in rows]
                    return self.repo.store_wifi_capture(scan, checked, body.get('session_id'), details)
                return self._json(201, self.server.scan_receipts.take_all(body.get('scan_id'), save_capture))
            if path == '/api/sensors/networkmanager-wifi/save':
                # The client supplies only a reference to a server-observed AP;
                # it cannot submit arbitrary measurements or SENSOR provenance.
                def save(scan, network):
                    data, observed_at = verified_wifi_observation(
                        scan, network, body.get('survey_location'), body.get('session_id'))
                    return self.repo.add_observation(data, observed_at_utc=observed_at)
                return self._json(201, self.server.scan_receipts.take(body.get('scan_id'), body.get('bssid'), save))
            if path == '/api/demo/load':
                return self._json(200, {'created': self.repo.load_demo()})
            if path == '/api/demo/clear':
                return self._json(200, {'removed': self.repo.clear_demo()})
            self._error(404, 'Not found')
        except (AreaError, WeatherError, ValueError, TypeError) as exc:
            self._error(400, str(exc))
        except (MapBusy, MapExists) as exc:
            self._error(409, str(exc))
        except Exception:
            logging.exception('Request failed')
            self._error(500, 'Internal server error')

    def do_DELETE(self):
        if not self._allowed_host() or not self._allowed_origin():
            return self._error(HTTPStatus.FORBIDDEN, 'Cross-origin requests are not allowed')
        path = urlparse(self.path).path
        scheduled = re.fullmatch(r'/api/surveillance/schedules/([1-9][0-9]{0,9})', path)
        if scheduled:
            return self._json(200, {'deleted': self.server.surveillance_schedules.remove(int(scheduled.group(1)))})
        motion = re.fullmatch(r'/api/surveillance/motion-scans/([1-9][0-9]{0,9})', path)
        if motion:
            if urlparse(self.path).query:
                return self._error(400, 'Motion deletion does not accept query parameters')
            try:
                return self._json(200, {'deleted': self.server.surveillance_motion.delete_history(int(motion.group(1)))})
            except SurveillanceError as exc:
                return self._error(400, str(exc))
        recorded = re.fullmatch(r'/api/surveillance/recordings/([1-9][0-9]{0,9})', path)
        if recorded:
            try:
                return self._json(200, {'deleted': self.server.surveillance_recordings.delete(int(recorded.group(1)))})
            except SurveillanceError as exc:
                return self._error(409, str(exc))
        match = re.fullmatch(r'/api/surveillance/cameras/([1-9][0-9]{0,9})', path)
        if match:
            camera_id = int(match.group(1))
            live = self.server.surveillance_live_motion.status()
            if live.get('camera_id') == camera_id and live.get('state') in ('STARTING', 'MONITORING', 'STOPPING'):
                return self._error(409, 'Stop live motion monitoring before removing this camera')
            if camera_id in self.server.surveillance_recordings.active:
                return self._error(409, 'Stop the camera recording before deleting its configuration')
            self.server.surveillance_schedules.remove_camera(camera_id)
            return self._json(200, {'deleted': self.server.surveillance_store.delete(camera_id)})
        if path.startswith('/api/terrain/tiles/') and path.count('/')==4:
            try:return self._json(200,remove_terrain_hgt(self.server.terrain_directory,
                                    path.rsplit('/',1)[-1],self.server.terrain_lock))
            except TerrainError as exc:return self._error(404,str(exc))
        if path.startswith('/api/emergency/outbox/'):
            ident=path.rsplit('/',1)[-1]
            if not ident.isascii() or not ident.isdecimal() or len(ident)>10:
                return self._error(400,'Invalid outbox ID')
            removed=self.server.emergency_store.delete_queued(int(ident))
            return self._json(200 if removed else 409,{'deleted':removed})
        if path.startswith('/api/emergency/teams/'):
            ident=path.rsplit('/',1)[-1]
            if not ident.isascii() or not ident.isdecimal() or len(ident)>10:
                return self._error(400,'Invalid team member ID')
            return self._json(200,{'deleted':self.server.emergency_store.delete_team_member(int(ident))})
        if path.startswith('/api/emergency/checkins/'):
            ident=path.rsplit('/',1)[-1]
            if not ident.isascii() or not ident.isdecimal() or len(ident)>10:
                return self._error(400,'Invalid check-in ID')
            return self._json(200,{'deleted':self.server.emergency_store.delete_checkin(int(ident))})
        if path.startswith('/api/emergency/library/'):
            ident = path.rsplit('/',1)[-1]
            if not ident.isascii() or not ident.isdecimal() or len(ident) > 10:
                return self._error(400,'Invalid reference ID')
            return self._json(200,{'deleted':self.server.emergency_store.delete_reference(int(ident))})
        if path.startswith('/api/emergency/records/'):
            ident = path.rsplit('/', 1)[-1]
            if not ident.isascii() or not ident.isdecimal() or len(ident) > 10:
                return self._error(400, 'Invalid emergency record ID')
            return self._json(200, {'deleted': self.server.emergency_store.delete(int(ident))})
        if path.startswith('/api/cameras/') and path.count('/')==3:
            ident=path.rsplit('/',1)[1]
            if not ident.isascii() or not ident.isdecimal() or len(ident)>10:
                return self._error(400,'Invalid camera ID')
            return self._json(200,{'deleted':camera_catalog.remove(self.repo,int(ident))})
        if path.startswith('/api/radio/operating/memories/') and path.count('/') == 5:
            ident = path.rsplit('/',1)[1]
            if not ident.isascii() or not ident.isdecimal() or len(ident)>9 or int(ident)<1:
                return self._error(400,'Invalid memory ID')
            return self._json(200, {'deleted': ham_operating.delete(self.repo,int(ident))})
        if path.startswith('/api/radio/profiles/') and path.count('/')==4:
            ident=path.rsplit('/',1)[1]
            if not ident.isascii() or not ident.isdecimal() or len(ident)>10:
                return self._error(400,'Invalid radio profile ID')
            return self._json(200,{'deleted':chirp_channels.delete(self.repo,int(ident))})
        if path.startswith('/api/sdr/captures/') and path.count('/') == 4:
            try:
                self.server.sdr_captures.delete(path.rsplit('/', 1)[1])
                return self._json(200, {'deleted': True})
            except CaptureError as exc:
                return self._error(exc.status, str(exc), exc.code)
        if path.startswith('/api/maps/areas/') and path.count('/') == 4:
            try:
                area_id = path.rsplit('/', 1)[1]
                remove_area(self.server.map_directory, area_id, self.server.map_lock)
                return self._json(200, {'removed': True})
            except MapBusy as exc:
                return self._error(409, str(exc))
            except AreaError as exc:
                return self._error(404, str(exc))
        if path.startswith('/api/maps/') and path.count('/') == 3:
            try:
                remove_map(self.server.map_directory, path.split('/')[3], self.server.map_lock)
                return self._json(200, {'removed': True})
            except MapBusy as exc:
                return self._error(409, str(exc))
            except MapNotFound:
                return self._error(404, 'Offline map not available')
            except OSError:
                return self._error(500, 'Could not remove local map file')
        if path.startswith('/api/navigation/destinations/') and path.count('/') == 4:
            segment = path.rsplit('/', 1)[1]
            if not segment.isascii() or not segment.isdecimal() or len(segment) > 10:
                return self._error(400, 'Invalid destination ID')
            return self._json(200, {'deleted': self.repo.delete_destination(int(segment))})
        if path.startswith('/api/navigation/trails/') and path.count('/')==4:
            ident=path.rsplit('/',1)[-1]
            if not ident.isascii() or not ident.isdecimal() or len(ident)>10:
                return self._error(400,'Invalid offline trail ID')
            return self._json(200,{'deleted':self.server.trail_store.delete(int(ident))})
        if path.startswith('/api/navigation/breadcrumbs/') and path.count('/')==4:
            ident=path.rsplit('/',1)[-1]
            if not ident.isascii() or not ident.isdecimal() or len(ident)>10:
                return self._error(400,'Invalid track ID')
            return self._json(200,{'deleted':self.server.breadcrumb_store.delete(int(ident))})
        if path.startswith('/api/survey/waypoints/') and path.count('/') == 4:
            segment = path.rsplit('/', 1)[1]
            if not segment.isascii() or not segment.isdecimal() or len(segment) > 10:
                return self._error(400, 'Invalid waypoint ID')
            return self._json(200, {'deleted': self.repo.delete_waypoint(int(segment))})
        if not path.startswith('/api/observations/'):
            return self._error(404, 'Not found')
        try:
            record_id = int(path.rsplit('/', 1)[1])
            return self._json(200, {'deleted': self.repo.delete_observation(record_id)})
        except ValueError:
            return self._error(400, 'Invalid observation ID')


def safe_weather_serial_query(server, port, *, snapshot):
    """One USB weather transaction with all messaging port owners protected."""
    with server.messaging_port_lock:
        if not server.serial_lock.acquire(blocking=False):
            raise WeatherSerialError('Another OpenRF USB sensor operation is in progress.', 'serial_busy')
        try:
            mesh = server.mesh_manager.status()
            core = server.meshcore_manager.status()
            reticulum = server.reticulum_manager.status()
            if mesh.get('port') == port and mesh.get('state', 'CONNECTED' if mesh.get('connected') else 'DISCONNECTED') != 'DISCONNECTED':
                raise WeatherSerialError('USB port is occupied by Meshtastic. Disconnect it first.', 'port_owned_by_meshtastic')
            if core.get('port') == port and core.get('state') != 'DISCONNECTED':
                raise WeatherSerialError('USB port is occupied by MeshCore. Disconnect it first.', 'port_owned_by_meshcore')
            if reticulum.get('enabled') and port in reticulum.get('rnode_ports', [reticulum.get('rnode_port')]):
                raise WeatherSerialError('USB port is occupied by a Reticulum RNode. Stop Reticulum first.', 'port_owned_by_reticulum')
            return query_weather_port(port, enumerate_serial_ports(), snapshot=snapshot)
        finally:
            server.serial_lock.release()


def create_server(repository: Repository, port: int = 8765) -> ThreadingHTTPServer:
    server = OpenRFHTTPServer(('127.0.0.1', port), Handler)
    server.recovery_lock=restore_exclusive_lock(repository.path)
    try:
        server.recovery_lock.__enter__()
    except Exception:
        server.server_close()
        raise
    server.repository = repository
    from .mesh_history import MeshHistory
    try:
        server.mesh_history = MeshHistory.separate(repository.path)
    except (OSError, ValueError, sqlite3.Error):
        logging.warning('Mesh history unavailable; existing data retained. Other workspaces remain available.')
        server.mesh_history = None
    server.surveillance_store = SurveillanceStore(repository.path)
    server.surveillance_recordings = RecordingManager(repository.path)
    server.surveillance_motion = MotionHistory(server.surveillance_recordings)
    server.surveillance_live_motion = LiveMotionService(repository.path, server.surveillance_recordings)
    server.surveillance_schedules = SurveillanceSchedules(repository.path, server.surveillance_store, server.surveillance_recordings)
    server.surveillance_previews = PreviewSlots()
    server.surveillance_recordings.preview_stopper = server.surveillance_previews.stop_camera
    server.surveillance_probe_lock = threading.BoundedSemaphore(1)
    server.weather_store = WeatherStore(repository.path)
    server.emergency_store = EmergencyStore(repository.path)
    try:
        server.survival_library = SurvivalLibrary(repository.path.parent / 'survival-library.sqlite3')
        server.survival_reader = KiwixReader(server.survival_library)
    except (OSError, ValueError, sqlite3.Error):
        logging.warning('Survival Library index unavailable; other workspaces remain available.')
        server.survival_library = None
        server.survival_reader = None
    server.survival_education = survival_education.Education()
    server.survival_sharing = SurvivalSharing(server.survival_library) if server.survival_library is not None else None
    server.survival_migration = None
    if server.survival_library is not None:
        try:
            server.survival_migration = SurvivalMigration(server.survival_library)
        except (OSError, ValueError, sqlite3.Error):
            logging.warning("Survival migration unavailable; library remains available.")
    server.survival_catalog = None
    if server.survival_library is not None:
        try:
            server.survival_catalog = SurvivalCatalog(server.survival_library)
        except (OSError, sqlite3.Error):
            logging.warning('Survival catalog unavailable; local library remains available.')
    server.survival_downloads = None
    if server.survival_catalog is not None:
        try:
            server.survival_downloads = SurvivalDownloads(server.survival_library)
        except (OSError, sqlite3.Error):
            logging.warning('Survival downloads unavailable; library remains available.')
    server.breadcrumb_store = BreadcrumbStore(repository.path)
    server.trail_store = TrailStore(repository.path.parent / 'imported-trails.sqlite3')
    server.map_directory = repository.path.parent / 'maps'
    server.map_lock = threading.Lock()
    server.terrain_directory = server.map_directory / 'terrain-hgt'
    server.terrain_lock = threading.Lock()
    server.topo_jobs = TopographicJobs(server.map_directory, server.map_lock)
    server.trip_map_jobs = TripMapJobs(server.map_directory, server.map_lock)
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
    server.sdr_captures = SdrCaptureManager(repository.path.parent / 'sdr-captures')
    server.weather_receiver = WeatherRtl433Manager()
    server.weather_serial_receipts = WeatherSerialReceipts()
    server.radio_receiver = RadioReceiver()
    server.ham_scan = HamScan(server.radio_receiver)
    server.ham_aprs = AprsReceiver()
    server.ham_audio = HamAudioReceiver()
    server.ham_live = HamLiveReceiver()
    server.messaging_port_lock = threading.RLock()
    server.mesh_manager = MeshManager(history_path=repository.path.parent / 'mesh-history.sqlite3')
    server.meshcore_manager = MeshCoreManager()
    server.reticulum_manager = ReticulumManager(repository.path.parent / 'reticulum')
    server.weather_recorder = WeatherRecorder(server.weather_store, ports=enumerate_serial_ports,
        serial_snapshot=lambda port: safe_weather_serial_query(server, port, snapshot=True))
    server.bluetooth_file_manager = BluetoothFileManager()
    server.hotspot_manager = HotspotManager(repository.path.parent / 'field-network')
    server.camera_import_manager = camera_jobs.ImportManager(repository)
    server.national_alpr_manager = national_alpr.UpdateManager(repository)
    server.national_traffic_manager = national_traffic.UpdateManager(repository)
    from .mesh_monitor import MeshMonitor, SnapshotCoordinator
    from .mesh_dashboard import dashboard
    from .public_mesh import PublicMeshDirectory, fetch_meshtastic, normalize_meshtastic, fetch_reticulum, normalize_reticulum
    server.public_reticulum = PublicMeshDirectory(repository.path.parent / 'public-reticulum.json', fetch_reticulum, normalizer=normalize_reticulum, provider='REPMAP', max_cache_age=7*86400)
    server.public_meshtastic = PublicMeshDirectory(repository.path.parent / 'public-meshtastic.json', fetch_meshtastic, normalizer=normalize_meshtastic, provider='MeshMap.net', max_cache_age=7*86400)
    from .cellular_catalog import Catalog
    server.cellular_catalog = Catalog(repository.path.parent / 'cellular-reference.sqlite3')
    from .coverage_transfer import Manager as CoverageTransferManager
    server.coverage_transfers = CoverageTransferManager(repository.path.parent / 'fcc-coverage')
    server.public_mesh = PublicMeshDirectory(repository.path.parent / 'public-meshcore.json')
    server.mesh_snapshot = SnapshotCoordinator(lambda: dashboard(server.mesh_manager, server.meshcore_manager, server.reticulum_manager))
    if server.mesh_history is not None:
        server.mesh_monitor = MeshMonitor(server.mesh_history, server.mesh_snapshot)
    return server


def main():
    parser = argparse.ArgumentParser(description='OpenRF Linux Edition — local investigation dashboard')
    parser.add_argument('--port', type=int, default=8765, help='Local HTTP port (default 8765)')
    parser.add_argument('--db', type=Path, default=DEFAULT_DB, help='Local SQLite database path')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('--port must be between 1 and 65535')
    repo = Repository(args.db)
    server = create_server(repo, port=args.port)
    from .valhalla_startup import ensure_existing_valhalla
    print('Valhalla: '+ensure_existing_valhalla(), flush=True)
    print(f'OpenRF v{__version__} — http://localhost:{args.port}')
    print(f'Private database: {repo.path}')
    print('Loopback only; press Ctrl+C to stop. On-demand Linux Wi-Fi scans require a visible compatible adapter; RTL-SDR scans are user-triggered, bounded and require compatible Linux-visible hardware.', flush=True)
    # The Electron child launcher stops only the backend process it owns.
    # HTTPServer.shutdown must run on another thread than serve_forever.
    previous_sigterm = signal.getsignal(signal.SIGTERM)
    def stop_on_sigterm(_signum, _frame):
        threading.Thread(target=server.shutdown, daemon=True).start()
    signal.signal(signal.SIGTERM, stop_on_sigterm)
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        print('\nShutting down OpenRF...')
    finally:
        server.server_close()
        signal.signal(signal.SIGTERM, previous_sigterm)

if __name__ == '__main__':
    main()
