import json
import subprocess
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from openrf.network_inventory import snapshot
from openrf.server import create_server
from openrf.storage import Repository


class NetworkInventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.net = self.root / 'net'
        self.net.mkdir()
        for name in ('lo', 'wlan0', 'eth0'):
            p = self.net / name
            p.mkdir()
            (p / 'operstate').write_text('up')
            (p / 'carrier').write_text('1')
        (self.net / 'wlan0/wireless').mkdir()
        self.resolver = self.root / 'resolv.conf'
        self.resolver.write_text('search PRIVATE.example\nnameserver 127.0.0.53\nnameserver 2001:db8::53\nnameserver bad\n')
        self.kernel = self.root / 'release'
        self.kernel.write_text('5.15-microsoft-standard-WSL2')
        self.calls = []

    def report(self, lookup=lambda _: '/usr/bin/ip', runner=None):
        return snapshot(net_root=self.net, resolver=self.resolver, kernel_release=self.kernel,
                        lookup=lookup, runner=runner or self.runner)

    def runner(self, args, **kwargs):
        self.calls.append(args)
        self.assertEqual(kwargs['timeout'], 2)
        self.assertEqual(kwargs['stderr'], subprocess.DEVNULL)
        rows = {
            ('address', 'show'): [{'ifname': 'eth0', 'address': 'PRIVATE_MAC', 'addr_info': [
                {'family': 'inet', 'local': '192.0.2.2', 'prefixlen': 24},
                {'family': 'inet6', 'local': '2001:db8::2', 'prefixlen': 64},
                {'family': 'inet', 'local': 'bad', 'prefixlen': 24},
                {'family': 'inet', 'local': '192.0.2.3', 'prefixlen': True}]},
                {'ifname': '..', 'addr_info': []}],
            ('-4', 'route', 'show', 'default'): [{'dst': 'default', 'gateway': '192.0.2.1', 'dev': 'eth0', 'metric': 100}],
            ('-6', 'route', 'show', 'default'): [{'dst': 'default', 'nexthops': []}],
        }[tuple(args[2:])]
        return subprocess.CompletedProcess(args, 0, json.dumps(rows).encode())

    def test_passive_projection(self):
        data = self.report()
        self.assertEqual(data['platform'], 'wsl_hint')
        self.assertEqual(len(self.calls), 3)
        self.assertEqual([i['name'] for i in data['interfaces']], ['eth0','lo','wlan0'])
        self.assertEqual(len(data['interfaces'][0]['addresses']), 2)
        self.assertEqual(data['interfaces'][2]['kind'], 'wireless_hint')
        self.assertFalse(data['interfaces'][2]['address_reported'])
        self.assertEqual(data['default_routes'][0]['gateway'], '192.0.2.1')
        self.assertEqual(data['route_status']['6'], 'partial')
        self.assertEqual(data['resolver_addresses'], ['127.0.0.53','2001:db8::53'])
        self.assertNotIn('PRIVATE', json.dumps(data))
        self.assertTrue(data['read_only'])
        self.assertFalse(data['external_requests'])
        self.assertFalse(data['connectivity_verified'])

    def test_no_ip_and_missing_files(self):
        self.resolver.unlink()
        data = self.report(lookup=lambda _: None, runner=lambda *a, **k: self.fail('no command'))
        self.assertEqual(data['address_status'], 'tool_unavailable')
        self.assertEqual(data['resolver_status'], 'unavailable')
        self.assertEqual(len(data['interfaces']), 3)
        self.assertFalse(any(i['address_reported'] for i in data['interfaces']))

    def test_timeout_and_invalid_json(self):
        def runner(args, **kwargs):
            if args[2] == 'address':
                raise subprocess.TimeoutExpired(args, 2)
            return subprocess.CompletedProcess(args, 0, b'not-json')
        data = self.report(runner=runner)
        self.assertEqual(data['address_status'], 'timeout')
        self.assertEqual(data['route_status'], {'4':'query_failed','6':'query_failed'})

    def test_http_auth_before_inventory_and_query_validation(self):
        server = create_server(Repository(self.root / 'db.sqlite3'), port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        def get(path, headers=None, method='GET'):
            conn = HTTPConnection('127.0.0.1', server.server_port, timeout=5)
            try:
                conn.request(method, path, headers=headers or {})
                response = conn.getresponse()
                return response.status, response.read(), response.getheader('Cache-Control')
            finally:
                conn.close()
        try:
            auth = {'Authorization': 'Bearer ' + server.admin_token}
            with patch('openrf.network_inventory.snapshot', return_value={'read_only':True}) as read:
                self.assertEqual(get('/api/network/inventory')[0], 401)
                self.assertEqual(get('/api/network/inventory', {**auth, 'Origin':'https://evil.example'})[0], 403)
                self.assertEqual(get('/api/network/inventory?target=example.com', auth)[0], 400)
                read.assert_not_called()
                status, body, cache = get('/api/network/inventory', auth)
                self.assertEqual(status, 200)
                self.assertEqual(json.loads(body), {'read_only':True})
                self.assertEqual(cache, 'no-store')
                read.assert_called_once()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(5)
