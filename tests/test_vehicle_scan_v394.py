"""Synthetic vehicle scan fixtures; no physical equipment or ECU writes."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from openrf.drivers.serial_openrf import SerialSensorError
from openrf.server import create_server
from openrf.storage import Repository
from openrf.vehicle_diagnostics import usb
from test_vehicle_usb_v392 import FakeAdapter


class ScanTests(unittest.TestCase):
    def test_codes_preserve_reply_boundaries(self):
        a = FakeAdapter(overrides={'03': '43010133\r4300>', '07': 'NO DATA>', '0A': '4A01C001>'})
        d = usb.scan_session(a.exchange, protocol=6, kind='codes')
        self.assertEqual(d['source'], 'USB_DIAGNOSTIC_SNAPSHOT')
        self.assertFalse(d['vehicle_identity_verified'])
        self.assertFalse(d['ecu_identity_available'])
        self.assertEqual([c['request'] for c in d['captures']], ['03', '07', '0A'])
        self.assertEqual([c['outcome'] for c in d['captures']], ['valid', 'no_data', 'valid'])
        self.assertEqual([r['value']['codes'] for r in d['captures'][0]['replies']], [('P0133',), ()])
        self.assertEqual(d['captures'][2]['replies'][0]['value']['codes'], ('U0001',))
        self.assertEqual(a.commands[-7:], ['03', 'ATDPN', '07', 'ATDPN', '0A', 'ATDPN', 'ATPC'])
        self.assertNotIn('04', a.commands)

    def test_legacy_skips_permanent(self):
        a = FakeAdapter(3, overrides={'03': '430000>', '07': '4701330000>'})
        d = usb.scan_session(a.exchange, protocol=3, kind='codes')
        self.assertEqual(d['captures'][2]['outcome'], 'not_queried')
        self.assertIsNone(d['captures'][2]['captured_at_utc'])
        self.assertNotIn('0A', a.commands)

    def test_readiness_spark_and_compression(self):
        for payload, expected in [('410182150305', {'Misfire':'incomplete', 'Fuel system':'unsupported', 'Catalyst':'incomplete', 'Heated catalyst':'complete', 'Evaporative system':'inconsistent'}),
                                  ('410100088181', {'NMHC catalyst':'incomplete', 'EGR/VVT':'incomplete', 'Boost pressure':'unsupported'})]:
            a = FakeAdapter(overrides={'0101': payload+'>'})
            d = usb.scan_session(a.exchange, protocol=6, kind='readiness')
            actual = {m['name']: m['status'] for m in d['captures'][0]['replies'][0]['monitors']}
            for name, status in expected.items(): self.assertEqual(actual[name], status)
            if payload == '410100088181': self.assertNotIn('Evaporative system', actual)

    def test_freeze_trigger_and_values(self):
        a = FakeAdapter(overrides={'020200': '4202000133>', '020C00':'420C001AF8>', '020D00':'420D0000>', '020500':'NO DATA>'})
        d = usb.scan_session(a.exchange, protocol=6, kind='freeze')
        self.assertEqual(d['captures'][0]['replies'][0]['value']['code'], 'P0133')
        self.assertEqual(d['captures'][1]['replies'][0]['value']['value'], 1726)
        self.assertEqual(d['captures'][2]['replies'][0]['value']['value'], 0)
        self.assertEqual(d['captures'][3]['outcome'], 'no_data')
        self.assertEqual(a.commands[-9:], ['020200','ATDPN','020C00','ATDPN','020D00','ATDPN','020500','ATDPN','ATPC'])

    def test_freeze_missing_trigger_not_queried(self):
        for reply in ('4202000000>', 'NO DATA>', '4202010133>', '7F0211>'):
            a = FakeAdapter(overrides={'020200':reply})
            d = usb.scan_session(a.exchange, protocol=6, kind='freeze')
            self.assertEqual([c['outcome'] for c in d['captures'][1:]], ['not_queried']*3)
            self.assertNotIn('020C00', a.commands)
            self.assertEqual(a.commands[-1], 'ATPC')

    def test_allowlist_no_retry_and_close(self):
        for kind in ('04', 'raw', [], None, True):
            a = FakeAdapter()
            with self.assertRaises(SerialSensorError): usb.scan_session(a.exchange, protocol=6, kind=kind)
            self.assertEqual(a.commands, [])
        a = FakeAdapter(overrides={'ATPC':'?>'})
        with self.assertRaises(SerialSensorError): usb.scan_session(a.exchange, protocol=6, kind='codes')
        self.assertEqual(a.commands.count('03'), 1)
        a = FakeAdapter()
        def switch(cmd, timeout):
            if cmd == 'ATDPN' and '03' in a.commands: return '7>'
            return a.exchange(cmd, timeout)
        with self.assertRaises(SerialSensorError): usb.scan_session(switch, protocol=6, kind='codes')
        self.assertNotIn('07', a.commands)
        a = FakeAdapter(); cancel = threading.Event()
        def stop(cmd, timeout):
            reply = a.exchange(cmd, timeout)
            if cmd == '03': cancel.set()
            return reply
        with self.assertRaises(SerialSensorError): usb.scan_session(stop, protocol=6, kind='codes', cancel=cancel)
        self.assertNotIn('07', a.commands)

    def test_http_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = create_server(Repository(Path(tmp)/'db'), port=0, require_auth=True)
            thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
            body = dict(confirm=True, port='ttyUSB0', baud=38400, protocol=6, scan='codes')
            def request(data, auth=True, cross=False, query=''):
                c = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
                headers = {'Content-Type':'application/json'}
                if auth: headers['Authorization'] = 'Bearer '+server.admin_token
                if cross: headers['Sec-Fetch-Site'] = 'cross-site'
                try:
                    c.request('POST', '/api/hardware/vehicle-usb/scan'+query, json.dumps(data), headers)
                    r = c.getresponse(); raw = r.read(); return r.status, json.loads(raw) if r.status == 200 else None
                finally: c.close()
            try:
                fake = usb.scan_session(FakeAdapter(overrides={'03':'4300>', '07':'NO DATA>', '0A':'NO DATA>'}).exchange, protocol=6, kind='codes')
                with patch('openrf.hardware.enumerate_serial_ports', return_value=['ttyUSB0']), patch.object(usb, 'query_usb_port', return_value=fake) as probe:
                    self.assertEqual(request(body, auth=False)[0], 401)
                    self.assertEqual(request(body, cross=True)[0], 403)
                    for bad in (dict(body, confirm=1), dict(body, scan='04'), dict(body, scan=[]), dict(body, command='04'), dict(body, protocol=True)):
                        self.assertEqual(request(bad)[0], 400)
                    self.assertEqual(request(body, query='?x=1')[0], 400)
                    server.serial_lock.acquire()
                    try: self.assertEqual(request(body)[0], 409)
                    finally: server.serial_lock.release()
                    self.assertFalse(probe.called)
                    status, result = request(body)
                    self.assertEqual(status, 200)
                    self.assertEqual(result['captures'][0]['outcome'], 'valid')
                    probe.assert_called_once_with('ttyUSB0', ['ttyUSB0'], baud=38400, protocol=6, cancel=server.request_stop, kind='codes')
                    probe.reset_mock()
                    with patch.object(usb.time,'sleep'):
                        probe.return_value = usb.scan_session(FakeAdapter(overrides={'0142':'41423520>'}).exchange, protocol=6, kind='sample-42')
                    self.assertEqual(request(dict(body, scan='sample-00'))[0], 400)
                    self.assertFalse(probe.called)
                    status, result = request(dict(body, scan='sample-42'))
                    self.assertEqual(status, 200)
                    self.assertEqual(result['source'], 'USB_SENSOR_SERIES')
                    self.assertEqual(len(result['captures']), 3)
                    probe.assert_called_once_with('ttyUSB0', ['ttyUSB0'], baud=38400, protocol=6, cancel=server.request_stop, kind='sample-42')
            finally: server.shutdown(); server.server_close(); thread.join(5)
