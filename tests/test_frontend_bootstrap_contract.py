"""Verify the ordered HTML script inventory and all actual HTTP dependencies."""
import http.client
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import tempfile
import threading
import unittest

from openrf.server import STATIC_DIR, create_server
from openrf.storage import Repository

ROOT = Path(__file__).resolve().parents[1]


class Scripts(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.scripts = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        if tag != 'script':
            return
        attrs = dict(attrs)
        src = attrs.get('src')
        if not src or not src.startswith('/static/') or 'async' in attrs:
            raise ValueError('Unexpected inline, external or asynchronous script')
        mode = 'module' if attrs.get('type') == 'module' else 'classic-defer'
        if mode == 'classic-defer' and ('defer' not in attrs or attrs.get('type') not in (None, 'text/javascript')):
            raise ValueError('Classic scripts must defer')
        path = src.split('?', 1)[0]
        if not re.fullmatch(r'/static/(?:vendor/)?[\w-]+\.(?:m?js)', path):
            raise ValueError('Unexpected script path')
        self.scripts.append({'path': path, 'mode': mode})


def event_dependencies():
    """The event compatibility facade adds one explicit, versioned module layer."""
    from openrf import __version__
    imports = re.findall(r"from '\./([^?]+)\?v=([^']+)';", (STATIC_DIR/'event-bindings.mjs').read_text())
    if not imports or any(version != __version__ for _, version in imports):
        raise ValueError('Event dependency version mismatch')
    names = [name for name, _ in imports]
    if len(names) != len(set(names)) or any(not re.fullmatch(r'events-[a-z]+\.mjs', name) for name in names):
        raise ValueError('Invalid event dependencies')
    return names


class BootstrapContractTests(unittest.TestCase):
    def test_order_and_complete_local_graph(self):
        contract = json.loads((ROOT/'tools/frontend_html/script-order.json').read_text())
        scripts = Scripts((STATIC_DIR/'index.html').read_text()).scripts
        self.assertEqual(scripts, contract['scripts'])
        paths = [s['path'] for s in scripts]
        self.assertEqual(len(paths), len(set(paths)))
        self.assertEqual(paths[:2], ['/static/startup-guard.js', '/static/frontend-core.js'])
        self.assertTrue(all(s['mode'] == 'classic-defer' for s in scripts))
        self.assertLess(paths.index('/static/navigation-runtime.js'), paths.index('/static/app.js'))
        self.assertLess(paths.index('/static/field-calculations.js'), paths.index('/static/field-toolkit.js'))
        self.assertLess(paths.index('/static/breadcrumb_follow.js'), paths.index('/static/field-breadcrumbs.js'))
        for name in contract['dual_use_module_helpers']:
            self.assertIn({'path': '/static/'+name, 'mode': 'classic-defer'}, scripts)
        imports = re.findall(r"^import \* as \w+ from '\./([^?]+)\?v=([^']+)';$", (STATIC_DIR/'navigation-workspaces.mjs').read_text(), re.M)
        self.assertEqual([name for name, _ in imports], contract['workspace_modules'])
        self.assertEqual(len(imports), len({name for name, _ in imports}))
        from openrf import __version__
        self.assertTrue(all(version == __version__ for _, version in imports))
        module_paths = {name for name, _ in imports}
        self.assertEqual(module_paths | {'navigation-workspaces.mjs'} | set(event_dependencies()), {p.name for p in STATIC_DIR.glob('*.mjs')})
        # The owner lock script is injected by the server into authenticated
        # pages and login documents, not the static startup graph.
        for source in ('openrf/browser_sessions.py', 'openrf/server.py'):
            self.assertIn('/static/owner-lock.js', (ROOT/source).read_text())
        self.assertNotIn('/static/owner-lock.js', paths)
        self.assertEqual({p.name for p in STATIC_DIR.glob('*.js')}, {Path(x).name for x in paths if x.endswith('.js') and '/vendor/' not in x} | {'owner-lock.js'})
        for path in paths:
            self.assertTrue((STATIC_DIR/path.removeprefix('/static/')).is_file(), path)
        for name in module_paths | set(event_dependencies()):
            self.assertTrue((STATIC_DIR/name).is_file(), name)

    def test_all_startup_scripts_available_with_host_guard(self):
        contract = json.loads((ROOT/'tools/frontend_html/script-order.json').read_text())
        paths = [item['path'] for item in contract['scripts']] + ['/static/'+name for name in contract['workspace_modules'] + event_dependencies() + ['navigation-workspaces.mjs']]
        with tempfile.TemporaryDirectory() as tmp:
            server = create_server(Repository(Path(tmp)/'local.sqlite3'), port=0, require_auth=False)
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
                try:
                    for path in paths:
                        conn.request('GET', path)
                        response = conn.getresponse()
                        self.assertEqual(response.status, 200, path)
                        self.assertIn('javascript', response.getheader('Content-Type'), path)
                        self.assertEqual(response.read(), (STATIC_DIR/path.removeprefix('/static/')).read_bytes(), path)
                        conn.request('GET', path, headers={'Host':'evil.example'})
                        response = conn.getresponse()
                        self.assertEqual(response.status, 403, path)
                        response.read()
                finally:
                    conn.close()
            finally:
                server.shutdown(); worker.join(5); server.server_close()
