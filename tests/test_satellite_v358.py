"""Phase 10A offline registry, metadata boundaries and HTTP authorization."""
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from openrf.satellite import CAPABILITIES, readiness_report
from openrf.server import create_server
from openrf.storage import Repository


class SatelliteReadinessTests(unittest.TestCase):
    def test_empty_inventory_and_contract(self):
        with tempfile.TemporaryDirectory() as root:
            report = readiness_report(Path(root))
        self.assertEqual(report['serial_endpoints'], [])
        self.assertEqual(report['service_status'], 'not_configured')
        self.assertFalse(report['monitored_sos_supported'])
        self.assertTrue(report['read_only'])
        for flag in ('opens_serial_ports', 'contacts_provider', 'performs_transmission'):
            self.assertIs(report[flag], False)
        ids = [c['id'] for c in report['capabilities']]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), len(CAPABILITIES))
        self.assertIn(report['capabilities'][0]['state'], ('local_compute_available','optional_dependency_missing'))
        self.assertEqual({c['id']: c['state'] for c in report['capabilities'][1:]},
                         {c[0]: 'historical_import_available' if c[0]=='digital_receive' else 'test_codec_available' if c[0]=='satellite_text' else 'local_preview_available' if c[0]=='satellite_checkin' else 'local_handoff_available' if c[0]=='satellite_gateway' else 'not_implemented' for c in CAPABILITIES[1:]})
        self.assertIsInstance(report['rtl_433_on_path'], bool)

    def test_regular_file_is_not_a_modem(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root)
            (p/'ttyUSB0').touch()
            (p/'ttyUSBbad').touch()
            report = readiness_report(p)
        self.assertEqual(report['serial_endpoints'], [{'port':'ttyUSB0',
            'state':'not_character_device', 'identity_verified':False}])

    def test_metadata_statuses_and_wsl(self):
        items = [{'port':'ttyUSB0','device_type':'character_device','access':'permission_ok_unverified'},
                 {'port':'ttyUSB1','device_type':'character_device','access':'permission_denied'},
                 {'port':'ttyACM0','device_type':'unknown','access':'stat_failed'}]
        with patch('openrf.satellite.serial_port_diagnostics', return_value=items), \
             patch('openrf.satellite.is_wsl', return_value=True):
            report = readiness_report()
        self.assertEqual(report['environment'], 'wsl')
        self.assertEqual([p['state'] for p in report['serial_endpoints']],
                         ['visible_unverified','permission_denied','metadata_unavailable'])
        self.assertTrue(all(p['identity_verified'] is False for p in report['serial_endpoints']))

    def test_authenticated_get_only(self):
        with tempfile.TemporaryDirectory() as root:
            server = create_server(Repository(Path(root)/'db'), port=0, require_auth=True)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            def request(path, auth=False, extra=None):
                conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
                headers = dict(extra or {})
                if auth:
                    headers['Authorization'] = 'Bearer '+server.admin_token
                try:
                    conn.request('GET', path, headers=headers)
                    response = conn.getresponse()
                    return response.status, response.getheader('Cache-Control'), response.read()
                finally:
                    conn.close()
            try:
                path = '/api/satellite/readiness'
                with patch('openrf.satellite.serial_port_diagnostics', return_value=[]) as inventory:
                    self.assertEqual(request(path)[0],401)
                    self.assertEqual(request(path,True,{'Sec-Fetch-Site':'cross-site'})[0],403)
                    self.assertEqual(request(path+'?port=/dev/ttyUSB0',True)[0],400)
                    inventory.assert_not_called()
                    code, cache, data = request(path,True)
                    self.assertEqual((code,cache),(200,'no-store'))
                    self.assertEqual(json.loads(data)['serial_endpoints'],[])
                    inventory.assert_called_once()
            finally:
                server.shutdown(); server.server_close(); thread.join(5)
