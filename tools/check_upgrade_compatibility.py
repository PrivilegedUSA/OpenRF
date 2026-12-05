#!/usr/bin/env python3
"""Create synthetic data with trusted prior source, then verify it with current source.

Never point this check at an installed database. The parent owns the disposable
HOME and data directory. This is not a test of the Windows PowerShell updater.
"""
from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import threading
from contextlib import closing
from pathlib import Path

from benchmark_openrf import network_guard, require
from sync_release_version import canonical

ROOT = Path(__file__).resolve().parents[1]
API_PATHS = (
    '/api/observations', '/api/sessions', '/api/captures', '/api/stats',
    '/api/navigation/destinations', '/api/weather/stations',
    '/api/weather/alerts?station_id=1', '/api/emergency/records',
    '/api/emergency/preflight', '/api/maps/areas',
)


def request(port, path, token=None):
    headers = {'Authorization': 'Bearer ' + token} if token else {}
    with closing(http.client.HTTPConnection('127.0.0.1', port, timeout=10)) as conn:
        conn.request('GET', path, headers=headers)
        response = conn.getresponse()
        body = response.read()
        return response.status, json.loads(body) if response.status == 200 else None


def seed(server, root):
    from openrf import survival_documents
    from openrf.device_survival import PREFLIGHT
    from openrf.map_areas import save_area
    from openrf.sensor_connections import browser_location_details

    repo = server.repository
    session = repo.begin_session('Synthetic completed survey', receiver_plan='MANUAL',
                                 site_label='Fixture', objective='Preserve records')
    repo.add_observation({'label': 'Synthetic RF note π', 'kind': 'RF', 'frequency_mhz': 433.92,
                          'notes': 'Fixture only', 'session_id': session['id'], 'latitude': 0,
                          'longitude': 0, 'accuracy_m': 8, 'location_source': 'MANUAL_ENTRY'})
    scan = {'source': 'NETWORKMANAGER_WIFI', 'interface': 'fixture', 'records': [],
            'retrieved_at_utc': '2026-01-01T00:00:00+00:00', 'freshness': 'SYNTHETIC'}
    repo.store_wifi_capture(scan, [], session['id'], browser_location_details(None))
    require(repo.stop_session(session['id']), 'Fixture session did not complete')
    repo.begin_session('Synthetic interrupted survey')
    repo.add_destination({'name': 'Synthetic saved destination', 'latitude': 38.1, 'longitude': -120.1})
    station = server.weather_store.create_station({'name': 'Synthetic station', 'notes': 'Fixture only'})
    server.weather_store.add_manual({'station_id': station['id'], 'measurements': {'temperature_c': 18}})
    server.weather_store.save_alert_settings({'station_id': station['id'], 'enabled': True,
        'stale_minutes': 60, 'low_temperature_c': 2, 'high_temperature_c': 35,
        'high_wind_gust_mps': 12, 'high_rain_rate_mm_h': None})
    server.emergency_store.add({'kind': 'checklist', 'title': 'Synthetic checklist', 'details': 'Fixture only'})
    server.emergency_store.set_preflight(next(iter(PREFLIGHT)), True)
    server.mesh_history.configure({'enabled': False, 'days': 73, 'interval_seconds': 90,
                                   'background_enabled': False})
    media = root / 'library-files'
    media.mkdir()
    (media / 'guide.txt').write_text('Synthetic reference only.\n', 'utf-8')
    library = server.survival_library
    library.set_root(media)
    library.scan()
    row = library.resources()[0]
    survival_documents.set_metadata(library, row['relative_path'], 'Synthetic guide', 'Emergency',
                                    'Fixture only', row['revision'])
    save_area(server.map_directory, 'Synthetic map plan', [-120.8, 38.3, -120.6, 38.6],
              9, 11, server.map_lock)
    (root / 'local-user-file.txt').write_text('Synthetic unmanaged file.\n', 'utf-8')


def snapshot(server, root):
    port = server.server_port
    status, _ = request(port, '/api/observations')
    require(status == 401, 'Private observations exposed without credentials')
    status, _ = request(port, '/api/observations', 'invalid-fixture-credential')
    require(status == 401, 'Invalid credential accepted')
    result = {}
    for path in API_PATHS:
        status, body = request(port, path, server.admin_token)
        require(status == 200, f'Upgrade fixture endpoint failed: {path} ({status})')
        result[path] = body
    status, library = request(port, '/api/emergency/survival-library', server.admin_token)
    require(status == 200 and library['status']['storage'] == 'available', 'Library not available')
    result['library'] = {'root': library['status']['root'], 'resources': library['resources']}
    result['mesh_settings'] = server.mesh_history.settings()
    # Include persisted historical readings, not time-dependent alerts/health reports.
    with closing(sqlite3.connect(server.repository.path)) as db:
        db.row_factory = sqlite3.Row
        result['weather_readings'] = [dict(row) for row in db.execute('SELECT * FROM weather_readings ORDER BY id')]
    result['files'] = {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
                       for name in ('local-user-file.txt', 'library-files/guide.txt')}
    return result


def worker(source, root, mode):
    # The root is created by the parent and is not the source or an installed data path.
    require(root == Path(os.environ['OPENRF_UPGRADE_ROOT']) and Path.home() == root / 'home',
            'Expected disposable upgrade environment')
    data = root / 'data'
    if mode == 'seed':
        require(not data.exists(), 'Refusing to seed an existing database')
        data.mkdir()
    else:
        require((data / 'openrf.sqlite3').is_file(), 'Missing synthetic baseline')
    allowed = [None]
    sys.addaudithook(lambda event, args: network_guard(event, args, allowed[0]))
    sys.path.insert(0, str(source))
    from openrf import __version__
    from openrf.server import create_server
    from openrf.storage import Repository
    require(__version__ == canonical(source), 'Wrong source imported')
    require(Path(sys.modules['openrf'].__file__).resolve().parent == source / 'openrf', 'Wrong package location')
    server = create_server(Repository(data / 'openrf.sqlite3'), port=0)
    allowed[0] = server.server_port
    thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .1}, daemon=True)
    thread.start()
    try:
        status, health = request(server.server_port, '/api/health')
        require(status == 200 and health['version'] == __version__, 'Wrong HTTP version')
        if mode == 'seed':
            seed(server, root)
        result = snapshot(server, root)
    finally:
        server.shutdown()
        closed = server.server_close()
        thread.join(5)
        require(closed is True and not thread.is_alive(), 'Upgrade fixture shutdown incomplete')
    dbs = sorted(data.rglob('*.sqlite3'))
    require(dbs, 'No SQLite fixture files')
    for path in dbs:
        with closing(sqlite3.connect(path)) as db:
            require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)], 'SQLite integrity failure')
            require(not db.execute('PRAGMA foreign_key_check').fetchall(), 'SQLite foreign-key failure')
    return {'version': __version__, 'snapshot': result, 'databases_checked': len(dbs)}


def compare(before, after):
    # An active session from a previous process must not silently resume.
    expected = json.loads(json.dumps(before))
    sessions = expected['/api/sessions']['sessions']
    active = [s for s in sessions if s['status'] == 'ACTIVE']
    require(len(active) == 1, 'Missing interrupted-session fixture')
    active[0]['status'] = 'INTERRUPTED'
    for key, value in expected.items():
        require(after.get(key) == value, f'Upgrade changed fixture state: {key}')
    require(after.keys() == expected.keys(), 'Snapshot fields changed')


def run(previous):
    require(sys.platform == 'linux', 'Use Linux, WSL or Raspberry Pi OS')
    previous = previous.resolve()
    canonical(previous)
    with tempfile.TemporaryDirectory(prefix='openrf-upgrade-') as folder:
        root = Path(folder)
        home = root / 'home'
        home.mkdir()
        # Keep only execution/locale settings, no real OpenRF or provider credentials.
        env = {k: v for k, v in os.environ.items() if k in ('PATH', 'LANG', 'LC_ALL', 'TZ')}
        env.update(HOME=str(home), XDG_DATA_HOME=str(home / 'data'), XDG_CONFIG_HOME=str(home / 'config'),
                   XDG_CACHE_HOME=str(home / 'cache'), XDG_RUNTIME_DIR=str(home / 'runtime'),
                   OPENRF_UPGRADE_ROOT=str(root), OPENRF_DISABLED_FEATURES='', OPENRF_DISABLE_NATIVE_KIWIX='1')
        results = []
        for source, mode in ((previous, 'seed'), (ROOT, 'verify'), (ROOT, 'verify')):
            proc = subprocess.run([sys.executable, '-B', str(Path(__file__).resolve()), '--worker', mode,
                                   '--source', str(source), '--root', str(root)], cwd=source, env=env,
                                  capture_output=True, text=True, timeout=90)
            require(proc.returncode == 0, f'Upgrade {mode} failed:\n{proc.stderr}')
            results.append(json.loads(proc.stdout))
        before, after, restart = results
        compare(before['snapshot'], after['snapshot'])
        require(after['snapshot'] == restart['snapshot'], 'Repeated startup changed persisted state')
        require(after['databases_checked'] == restart['databases_checked'], 'Repeated startup changed database inventory')
        return {'synthetic': True, 'previous_version': before['version'], 'current_version': after['version'],
                'snapshot_sections': len(after['snapshot']), 'sqlite_databases_per_stage': [r['databases_checked'] for r in results],
                'verified_restarts': 2, 'windows_updater_executed': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous-source', type=Path, default=ROOT,
                        help='Trusted extracted previous project/ directory; default tests current-source restart')
    parser.add_argument('--worker', choices=('seed', 'verify'), help=argparse.SUPPRESS)
    parser.add_argument('--source', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--root', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    report = worker(args.source.resolve(), args.root.resolve(), args.worker) if args.worker else run(args.previous_source)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
