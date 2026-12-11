"""Synthetic cross-layer checks; no real vehicle or adapter access."""
import http.client
import json
import os
from pathlib import Path
import pty
import select
import tempfile
import termios
import threading
import unittest
from unittest.mock import patch

from openrf.server import create_server
from openrf.storage import Repository
from openrf.vehicle_diagnostics import usb
from test_vehicle_usb_v392 import FakeAdapter


class VehicleIntegrationTests(unittest.TestCase):
    def test_usb_scan_to_persistent_history(self):
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        original = termios.tcgetattr(slave)
        adapter = FakeAdapter(overrides={'03': '43 01 03 00>', '07': '47 00>', '0A': 'NO DATA>'})
        stop = threading.Event()
        errors = []

        def emulate():
            buf = b''
            try:
                while not stop.is_set():
                    if not select.select([master], [], [], .05)[0]:
                        continue
                    buf += os.read(master, 4096)
                    while b'\r' in buf:
                        cmd, buf = buf.split(b'\r', 1)
                        answer = adapter.exchange(cmd.decode('ascii'), 2).encode('ascii')
                        os.write(master, answer)
            except Exception as exc:
                errors.append(exc)

        thread = threading.Thread(target=emulate, daemon=True)
        thread.start()
        self.addCleanup(lambda: (stop.set(), thread.join(2)))
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'openrf.sqlite3'
            server = create_server(Repository(db), port=0, require_auth=True)
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            scan = '/api/hardware/vehicle-usb/scan'
            history = '/api/hardware/vehicle-history'
            body = dict(confirm=True, port='ttyUSB0', baud=38400, protocol=6, scan='codes', record=True)

            def req(method, path, data=None, auth=True):
                conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=10)
                headers = {'Content-Type': 'application/json'}
                if auth:
                    headers['Authorization'] = 'Bearer ' + server.admin_token
                try:
                    conn.request(method, path, json.dumps(data) if data is not None else None, headers)
                    resp = conn.getresponse()
                    raw = resp.read()
                    return resp.status, json.loads(raw) if resp.status == 200 else None
                finally:
                    conn.close()

            try:
                with patch('openrf.hardware.enumerate_serial_ports', return_value=['ttyUSB0']), \
                        patch.object(usb, 'eligible_port', return_value=Path(os.ttyname(slave))):
                    self.assertEqual(req('POST', scan, body, auth=False)[0], 401)
                    self.assertEqual(adapter.commands, [])
                    status, result = req('POST', scan, body)
                    self.assertEqual(status, 200)
                    self.assertTrue(result['recording']['saved'])
                    ident = result.pop('recording')['id']
                    self.assertEqual([c['outcome'] for c in result['captures']], ['valid', 'valid', 'no_data'])
                    self.assertEqual(result['captures'][0]['replies'][0]['value']['codes'], ['P0300'])
                    self.assertEqual(result['captures'][1]['replies'][0]['value']['codes'], [])
                    self.assertEqual([c for c in adapter.commands if not c.startswith('AT')], ['03', '07', '0A'])
                    self.assertEqual(adapter.commands[-1], 'ATPC')
                    self.assertEqual(termios.tcgetattr(slave), original)
                    count = len(adapter.commands)
                    self.assertEqual(req('GET', history)[1]['records'][0]['id'], ident)
                    report = req('POST', history, dict(action='read', id=ident, confirm=True))[1]
                    self.assertTrue(report['historical'])
                    self.assertEqual(report['result'], result)
                    self.assertEqual(len(adapter.commands), count)
                    # Failed protocol close must not archive a second result or retain the mutex.
                    adapter.overrides['ATPC'] = '?>'
                    self.assertEqual(req('POST', scan, body)[0], 409)
                    self.assertEqual(len(req('GET', history)[1]['records']), 1)
                    self.assertTrue(server.serial_lock.acquire(blocking=False))
                    server.serial_lock.release()
                    self.assertEqual(termios.tcgetattr(slave), original)
            finally:
                server.shutdown()
                server.server_close()
                worker.join(5)
            from openrf.vehicle_diagnostics import history as archive
            reopened = Repository(db)
            self.assertEqual(archive.operate(reopened, dict(action='read', id=ident, confirm=True))['result'], result)
        self.assertFalse(errors)

    def test_restore_failure_still_releases_terminal_exclusivity(self):
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        path = os.ttyname(slave)
        real_set = termios.tcsetattr
        calls = 0

        def set_attrs(fd, when, attrs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise termios.error('synthetic restore failure')
            return real_set(fd, when, attrs)

        with patch.object(usb, 'eligible_port', return_value=Path(path)), \
                patch.object(usb, '_session', return_value={'synthetic': True}), \
                patch.object(usb.termios, 'tcsetattr', side_effect=set_attrs):
            usb.query_usb_port('ttyUSB0', ['ttyUSB0'], baud=38400, protocol=6)
        self.assertEqual(calls, 2)
        # Slave stays open, so close alone cannot clear TIOCEXCL.
        fd = os.open(path, os.O_RDWR | os.O_NOCTTY)
        os.close(fd)
