"""Manifest allowlisting and descriptor-based file safety."""
import http.client
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from openrf.server import STATIC_DIR, create_server
from openrf.static_resources import STATIC_RESOURCES, load_manifest, read_resource
from openrf.storage import Repository
from test_frontend_bootstrap_contract import event_dependencies


class StaticResourcesTests(unittest.TestCase):
    def test_manifest_matches_startup_graph_and_shipped_assets(self):
        root = STATIC_DIR.parent.parent
        contract = json.loads((root / 'tools/frontend_html/script-order.json').read_text())
        expected = {item['path'] for item in contract['scripts']}
        expected.update('/static/' + name for name in contract['workspace_modules'] + event_dependencies() + ['navigation-workspaces.mjs'])
        # The owner lock clock is loaded by server-rendered login/session documents, not the static startup graph.
        self.assertIn('/static/owner-lock.js', (root / 'openrf/browser_sessions.py').read_text())
        self.assertIn('/static/owner-lock.js', (root / 'openrf/server.py').read_text())
        expected.add('/static/owner-lock.js')
        self.assertEqual(expected, {url for url in STATIC_RESOURCES if url.endswith(('.js', '.mjs'))})
        for resource in STATIC_RESOURCES.values():
            self.assertTrue(read_resource(STATIC_DIR, resource.file))
        self.assertNotIn('/static/resource-manifest.json', STATIC_RESOURCES)
        with self.assertRaises(TypeError):
            STATIC_RESOURCES['/other'] = None

    def test_invalid_registrations(self):
        base = {url: item.file for url, item in STATIC_RESOURCES.items()}
        for url, file in [('/static/../secret.js', '../secret.js'),
                          ('/static/assets//a.png', 'assets//a.png'),
                          ('/static/app.js', '/tmp/private.js'),
                          ('/static/local-data/a.js', 'local-data/a.js'),
                          ('/static/private.json', 'private.json'),
                          ('/static/private.html', 'private.html'),
                          ('/favicon.ico', 'app.js'),
                          ('/api/health', 'app.js')]:
            with self.subTest(url=url, file=file), self.assertRaises(ValueError):
                load_manifest(json.dumps({**base, url: file}))
        with self.assertRaises(ValueError):
            load_manifest('{"/":"index.html","/":"index.html"}')

    def test_symlink_directory_fifo_and_regular_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'secret').write_bytes(b'private')
            (root / 'assets').mkdir()
            (root / 'assets' / 'ok.png').write_bytes(b'approved')
            self.assertEqual(read_resource(root, 'assets/ok.png'), b'approved')
            (root / 'assets' / 'bad.png').symlink_to(root / 'secret')
            os.mkfifo(root / 'assets' / 'fifo.png')
            (root / 'other').symlink_to(root / 'assets', target_is_directory=True)
            for name in ('assets/bad.png', 'assets/fifo.png', 'other/ok.png'):
                with self.subTest(name=name), self.assertRaises(OSError):
                    read_resource(root, name)

    def test_every_registered_url_and_installed_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            server = create_server(Repository(root / 'local.sqlite3'), port=0)
            server.map_asset_directory = root / 'runtime'
            server.map_asset_directory.mkdir()
            worker = threading.Thread(target=server.serve_forever, daemon=True); worker.start()
            def get(url, auth=False):
                conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
                try:
                    conn.request('GET', url, headers={'Authorization': 'Bearer ' + server.admin_token} if auth else {})
                    response = conn.getresponse()
                    return response.status, response.getheader('Content-Type'), response.getheader('Cache-Control'), response.read()
                finally:
                    conn.close()
            try:
                for url, resource in STATIC_RESOURCES.items():
                    status, mime, cache, raw = get(url, auth=True)
                    self.assertEqual((status, mime, cache), (200, resource.mime, resource.cache_control), url)
                    self.assertEqual(raw, read_resource(STATIC_DIR, resource.file), url)
                self.assertEqual(get('/')[0], 401)
                self.assertEqual(get('/index.html')[0], 401)
                installed = server.map_asset_directory / 'maplibre-gl-5.24.0.js'
                installed.write_bytes(b'approved runtime test')
                url = '/static/vendor/maplibre-gl.js'
                self.assertEqual(get(url)[3], b'approved runtime test')
                installed.unlink()
                (root / 'private').write_bytes(b'private')
                installed.symlink_to(root / 'private')
                self.assertEqual(get(url)[3], read_resource(STATIC_DIR, STATIC_RESOURCES[url].file))
            finally:
                server.shutdown(); worker.join(5); server.server_close()

    def test_http_rejects_unregistered_and_symlinked_resources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            static = root / 'static'; static.mkdir()
            (static / 'unregistered.js').write_bytes(b'secret')
            (root / 'private').write_bytes(b'secret')
            (static / 'app.js').symlink_to(root / 'private')
            server = create_server(Repository(root / 'data.sqlite3'), port=0)
            worker = threading.Thread(target=server.serve_forever, daemon=True); worker.start()
            try:
                with patch('openrf.server.STATIC_DIR', static):
                    for url, expected in [('/static/unregistered.js',404), ('/static/app.js',500),
                                          ('/static/resource-manifest.json',404), ('/static/%61pp.js',404),
                                          ('/static/../app.js',404)]:
                        conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
                        try:
                            conn.request('GET',url); response=conn.getresponse()
                            self.assertEqual(response.status,expected,url)
                            self.assertNotIn(b'secret',response.read())
                        finally:
                            conn.close()
            finally:
                server.shutdown(); worker.join(5); server.server_close()
