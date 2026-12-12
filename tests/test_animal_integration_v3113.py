"""Phase 14N cross-domain lifecycle, persistence and private API boundary."""
import http.client
import json
import tempfile
import threading
import time
import unittest
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from openrf.animal_tracking import alerts, exchange, history, positions, profiles, telemetry
from openrf import automation_notifications
from openrf.routes.animals import ROUTES
from openrf.server import create_server
from openrf.storage import Repository
from test_animal_positions_v3102 import SCOPE, packet
from test_animal_telemetry_v3103 import report
import test_survival_sharing_v271 as guest_fixture


class AnimalIntegrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'integration.db'
        self.repo = Repository(self.path)
        self.start = int(time.time()) - 30
        self.now = self.start
        self.raw = json.dumps(dict(version=5, profiles=[dict(id=str(uuid.uuid4()), name='Integration dog',
            species='Dog', collar='!abcdef12', safeZones=[dict(sharedId=(z := str(uuid.uuid4())))])],
            sharedZones=[dict(id=z, name='Pasture', lat=38, lon=-120, radiusMeters=100, vertices=[])],
            retainedFixes=[dict(lat=38.5, lon=-120.5, fixMillis=self.start * 1000)], autoRetain=True))

    def import_profile(self):
        body = dict(raw=self.raw, receiver_scope=SCOPE)
        preview = exchange.operate(self.repo, dict(body, action='preview'))
        self.assertEqual(preview['retained_fixes_omitted'], 1)
        self.assertEqual(profiles.listing(self.repo)['profiles'], [])
        with patch('openrf.animal_tracking.exchange.now_iso', return_value=datetime.fromtimestamp(self.start, timezone.utc).isoformat()):
            exchange.operate(self.repo, dict(body, action='import', digest=preview['digest'], confirm=True))
        saved = profiles.listing(self.repo)
        self.assertEqual(len(saved['safe_zones']), 1)
        animal = saved['profiles'][0]
        self.assertIsNone(animal['latest_position'])
        self.assertIsNone(animal['latest_telemetry'])
        self.assertFalse(saved['history_policy']['enabled'])
        return animal

    def test_import_to_received_tracking_alert_history_and_restart(self):
        animal = self.import_profile()
        with patch('openrf.animal_tracking.history.now_ms', return_value=self.start * 1000):
            history.operate(self.repo, dict(action='settings', confirm=True, enabled=True, days=7, generation=0))
        monitor = alerts.AnimalMonitor(self.repo, clock=lambda: self.now - self.start, wall=lambda: self.now * 1000)
        self.addCleanup(monitor.close)
        with patch('openrf.animal_tracking.alerts.threading.Thread') as thread:
            thread.return_value.is_alive.return_value = False
            monitor.change(dict(action='arm', confirm=True, zone_enabled=True, gap_enabled=True, gap_seconds=180))
            monitor.worker = None
        for outside in (False, True, True):
            self.now += 1
            fix = packet(self.now)
            if outside:
                fix['decoded']['position']['latitudeI'] += 100000
            self.assertEqual(positions.ingest(self.repo, SCOPE, fix, received_ms=self.now * 1000), 'ACCEPTED')
            monitor.tick()
        self.assertEqual(positions.ingest(self.repo, SCOPE, fix, received_ms=(self.now + 1)*1000), 'DUPLICATE')
        self.assertEqual(telemetry.ingest(self.repo, SCOPE, report(self.now), received_ms=self.now*1000), 'ACCEPTED')
        notices = automation_notifications.listing(self.repo)['notifications']
        self.assertEqual([n['title'] for n in notices], ['Possible safe-zone escape'])
        monitor.close()
        reopened = Repository(self.path)
        saved = profiles.listing(reopened)
        self.assertEqual(saved['profiles'][0]['latest_position']['fix_utc_ms'], self.now * 1000)
        self.assertEqual(saved['profiles'][0]['latest_telemetry']['battery_percent'], 64)
        self.assertEqual(len(history.operate(reopened, dict(action='review', animal_id=animal['id']))['fixes']), 3)
        self.assertEqual(automation_notifications.listing(reopened)['notifications'], notices)
        self.assertFalse(alerts.AnimalMonitor(reopened).listing()['armed'])
        exported = exchange.operate(reopened, dict(action='export', confirm=True))
        self.assertEqual(exported['retainedFixes'], [])
        self.assertFalse(exported['autoRetain'])
        profiles.change(reopened, dict(action='delete', confirm=True, id=animal['id'], revision=animal['revision']))
        with reopened._connect() as db:
            for table in ('animal_profiles','animal_collar_assignments','animal_history_fixes','animal_latest_positions'):
                self.assertEqual(db.execute(f'SELECT count(*) FROM {table}').fetchone()[0], 0)

    def test_every_tracking_endpoint_rejects_unauthenticated_and_cross_site_requests(self):
        server = create_server(self.repo, port=0, require_auth=True)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        def req(method, path, auth=False, cross=False):
            c = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
            h = {'Content-Type': 'application/json'}
            if auth: h['Authorization'] = 'Bearer ' + server.admin_token
            if cross: h['Sec-Fetch-Site'] = 'cross-site'
            try:
                c.request(method, path, '{}' if method == 'POST' else None, h)
                r = c.getresponse(); body = r.read(); return r.status, r.getheader('Cache-Control'), body
            finally: c.close()
        try:
            for route in ROUTES:
                with self.subTest(method=route.method, path=route.path):
                    self.assertEqual(req(route.method, route.path)[0], 401)
                    self.assertEqual(req(route.method, route.path, auth=True, cross=True)[0], 403)
            status, cache, body = req('GET', '/api/animals/profiles', auth=True)
            self.assertEqual(status, 200)
            self.assertEqual(cache, 'no-store')
            self.assertEqual(json.loads(body)['profiles'], [])
        finally:
            server.shutdown(); server.server_close(); worker.join(5)


class GuestTrackingIsolationTests(unittest.TestCase):
    setUp = guest_fixture.SharingTests.setUp
    choose = guest_fixture.SharingTests.choose
    start = guest_fixture.SharingTests.start
    request = guest_fixture.SharingTests.request

    def test_guest_cannot_access_any_tracking_route(self):
        self.start('a.txt')
        for route in ROUTES:
            self.assertEqual(self.request(route.path, method=route.method)[0], 404 if route.method == 'GET' else 405)
