"""Serve new frontend dependencies over the actual loopback HTTP handler."""
import http.client
import re
import tempfile
import threading
import unittest
from pathlib import Path
from openrf.server import create_server, STATIC_DIR
from openrf.storage import Repository

class FrontendAssetTests(unittest.TestCase):
    def test_shared_scripts_are_served_and_private_paths_stay_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = create_server(Repository(Path(tmp)/'local.sqlite3'), port=0, require_auth=False)
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                names = re.findall(r'^// Workspace declarations: ([a-z-]+\.mjs)$', (STATIC_DIR/'app.js').read_text(), re.M)
                self.assertEqual(len(names), 9)
                native = sorted({name for name in re.findall(r'^// Workspace function: ([a-z-]+\.mjs)#', (STATIC_DIR/'app.js').read_text(), re.M)})
                self.assertEqual(len(native), 11)
                events = re.findall(r"from '\./(events-[a-z-]+\.mjs)\?v=[\d.]+'", (STATIC_DIR/'event-bindings.mjs').read_text())
                self.assertEqual(len(set(events)), 9)
                for name in ('frontend-core.js','hardware-workspace.mjs','navigation-workspaces.mjs','event-bindings.mjs', *names, *native, *events):
                    conn = http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                    try:
                        conn.request('GET',f'/static/{name}?v=0.2.280')
                        response=conn.getresponse()
                        self.assertEqual(response.status,200)
                        self.assertIn('javascript',response.getheader('Content-Type'))
                        self.assertEqual(response.read(),(STATIC_DIR/name).read_bytes())
                        conn.request('GET',f'/static/{name}',headers={'Host':'evil.example'})
                        response=conn.getresponse();self.assertEqual(response.status,403);response.read()
                    finally:
                        conn.close()
            finally:
                server.shutdown(); worker.join(5); server.server_close()
