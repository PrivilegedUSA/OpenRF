"""The browser smoke test must permit only its own explicit network fixtures."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

SPEC = importlib.util.spec_from_file_location('browser_guard', Path(__file__).resolve().parents[1] / 'tools/check_browser.py')
assert SPEC and SPEC.loader
smoke = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(smoke)


class BrowserNetworkGuardTests(unittest.TestCase):
    def test_exact_one_shot_network_posts(self):
        base = 'http://127.0.0.1:8765'
        queue = [('/api/network/inventory', {'save_history': True}),
                 ('/api/network/history/remove', {'id': 1, 'confirmed': True}),
                 ('/api/network/diagnostic', {'kind': 'ping', 'target': '127.0.0.1', 'authorized': True})]
        blocked = []

        def check(url, method, body, allowed):
            route = Mock()
            route.request = SimpleNamespace(url=url, method=method, post_data_json=body)
            smoke.guard_fixture_request(route, base, queue, blocked)
            self.assertEqual(route.continue_.call_count, int(allowed))
            self.assertEqual(route.abort.call_count, int(not allowed))

        inventory, removal, diagnostic = [item[0] for item in queue]
        check(base + inventory, 'GET', None, True)
        check('https://example.com' + inventory, 'POST', {'save_history': True}, False)
        check(base + inventory + '?unexpected=1', 'POST', {'save_history': True}, False)
        check(base + inventory, 'POST', {'save_history': 1}, False)
        check(base + removal, 'POST', {'id': 1, 'confirmed': True}, False)
        check(base + inventory, 'POST', {'save_history': True}, True)
        check(base + inventory, 'POST', {'save_history': True}, False)
        check(base + removal, 'POST', {'all': True, 'confirmed': True}, False)
        check(base + removal, 'POST', {'id': 1, 'confirmed': True}, True)
        check(base + diagnostic, 'POST', {'kind': 'ping', 'target': '192.0.2.1', 'authorized': True}, False)
        check(base + diagnostic, 'POST', {'authorized': True, 'target': '127.0.0.1', 'kind': 'ping'}, True)
        check(base + diagnostic, 'POST', {'kind': 'ping', 'target': '127.0.0.1', 'authorized': True}, False)
        self.assertFalse(queue)
        self.assertEqual(len(blocked), 7)

    def test_existing_journal_fixture_remains_path_scoped(self):
        base = 'http://127.0.0.1:8765'
        queue = [('/api/journal/media', None)]
        route = Mock()
        route.request = SimpleNamespace(url=base + '/api/journal/media', method='POST')
        smoke.guard_fixture_request(route, base, queue, [])
        route.continue_.assert_called_once()
        self.assertFalse(queue)
