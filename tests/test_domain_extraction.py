"""Phase 0C exit gates: route imports, dispatch and library contracts."""
import ast
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock
from openrf.routes import library
from openrf.server import Handler, ROUTER
ROOT = Path(__file__).resolve().parents[1] / 'openrf'

class DomainExtractionTests(unittest.TestCase):
    def test_route_modules_do_not_import_server(self):
        for source in (ROOT / 'routes').glob('*.py'):
            for node in ast.walk(ast.parse(source.read_text())):
                if isinstance(node, ast.ImportFrom):
                    self.assertNotIn(node.module, ('server', 'openrf.server'), source.name)
                    if node.module in (None, 'openrf'):
                        self.assertNotIn('server', [a.name for a in node.names], source.name)
                if isinstance(node, ast.Import):
                    self.assertNotIn('openrf.server', [a.name for a in node.names], source.name)
        names = [f'openrf.routes.{p.stem}' for p in (ROOT / 'routes').glob('*.py') if p.stem != '__init__']
        script = f'import importlib, sys\nfor name in {names!r}: importlib.import_module(name)\nassert "openrf.server" not in sys.modules'
        subprocess.run([sys.executable, '-c', script], cwd=ROOT.parent, check=True, timeout=10)

    def test_no_inline_api_path_branches(self):
        tree = ast.parse((ROOT / 'server.py').read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in ('do_GET', 'do_POST', 'do_DELETE'):
                paths = [n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.startswith('/api/')]
                self.assertTrue(all(path == '/api/' for path in paths), paths)

    def test_library_routes_registered_with_original_body_mode(self):
        self.assertEqual(len(library.ROUTES), 57)  # C3 added the stopped-only sharing recovery route.
        recovery = ROUTER.match('POST', '/api/emergency/survival-library/sharing/recover', 'early')
        self.assertIsNotNone(recovery)
        self.assertIs(recovery.handler, library.library_post_sharing_recover)
        self.assertIn(recovery, library.ROUTES)
        for route in library.ROUTES:
            stage = 'early' if route.method == 'POST' else 'normal'
            self.assertIs(ROUTER.match(route.method, route.path, stage), route)
            self.assertIsNone(ROUTER.match(route.method, route.path + '/', stage))
            if stage == 'early':
                self.assertIsNone(ROUTER.match(route.method, route.path))

    def test_legacy_library_error_and_confirmation_contracts(self):
        request = Mock(spec=Handler)
        request.path = '/api/emergency/survival-library/reader/search'
        request.headers = {'Content-Type': 'text/plain'}
        request.server = Mock()
        self.assertTrue(ROUTER.dispatch('POST', request.path, request, stage='early'))
        request._error.assert_called_once_with(415, 'JSON required')
        request._decode_body.assert_not_called()
        request._error.reset_mock()
        request.headers = {'Content-Type': 'application/json'}
        request._decode_body.return_value = {'query': 'knots', 'offset': 0}
        ROUTER.dispatch('POST', request.path, request, stage='early')
        request._error.assert_called_once_with(400, 'Explicit confirmation and valid reader parameters required')
        request.server.survival_reader.search.assert_not_called()
        request._decode_body.return_value['confirm'] = True
        request.server.survival_reader.search.return_value = {'results': []}
        ROUTER.dispatch('POST', request.path, request, stage='early')
        request.server.survival_reader.search.assert_called_once_with('knots', 0)
        request._json.assert_called_once_with(200, {'results': []})
