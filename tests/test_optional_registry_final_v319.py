"""Final startup-only registry contracts, with no physical device operations."""
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from openrf.optional_features import DISABLEABLE, OptionalFeatures
from openrf.server import create_server
from openrf.storage import Repository


class RegistryOwnershipTests(unittest.TestCase):
    def test_conflicting_claim_is_atomic(self):
        owner = SimpleNamespace(core=object())
        registry = OptionalFeatures(owner, ())
        registry.initialize('one', lambda: object())
        previous = owner.one
        for attrs in (('fresh', 'one'), ('fresh', 'core'), ('fresh', 'fresh'), ()):
            factory = Mock()
            with self.assertRaises(RuntimeError):
                registry.initialize('two', factory, attributes=attrs)
            factory.assert_not_called()
            self.assertFalse(hasattr(owner, 'fresh'))
            self.assertIs(owner.one, previous)

    def test_missing_allowlist_entry_and_sealed_registry(self):
        owner = SimpleNamespace()
        registry = OptionalFeatures(owner, ())
        with patch('openrf.optional_features.DISABLEABLE', {'one'}):
            with self.assertRaisesRegex(RuntimeError, 'unregistered'):
                registry.seal()
            registry.initialize('one', lambda: object())
            registry.seal()
        with self.assertRaisesRegex(RuntimeError, 'sealed'):
            registry.initialize('late', Mock())
        self.assertFalse(hasattr(owner, 'late'))

    def test_every_disable_id_in_real_startup(self):
        # Separate databases, no HTTP traffic or hardware calls. Each option
        # must affect exactly its explicit ID and transitive dependents.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.dict(os.environ, {'OPENRF_DISABLED_FEATURES': ''}):
                server = create_server(Repository(root / 'default' / 'app.sqlite3'), 0)
            try:
                baseline = server.optional_features.snapshot()
                self.assertEqual(len(baseline), 34)
                self.assertTrue(all(s['state'] == 'initialized' for s in baseline.values()))
            finally:
                self.assertTrue(server.server_close())
            for name in sorted(DISABLEABLE):
                with self.subTest(disabled=name):
                    with patch.dict(os.environ, {'OPENRF_DISABLED_FEATURES': name}):
                        server = create_server(Repository(root / name / 'app.sqlite3'), 0)
                    try:
                        states = server.optional_features.snapshot()
                        self.assertEqual(states.keys(), baseline.keys())
                        expected = {}
                        for key, entry in baseline.items():
                            blocked = [dep for dep in entry['dependencies'] if expected[dep] != 'initialized']
                            expected[key] = 'disabled' if key == name else 'dependency_unavailable' if blocked else 'initialized'
                            self.assertEqual(states[key]['state'], expected[key], key)
                            if expected[key] == 'dependency_unavailable':
                                self.assertEqual(states[key]['blocked_by'], blocked)
                            if expected[key] != 'initialized':
                                self.assertIsNone(getattr(server, key))
                        self.assertIsNotNone(server.repository)
                        self.assertIsNotNone(server.emergency_store)
                        self.assertIsNotNone(server.weather_store)
                        self.assertIsNotNone(server.admin_token)
                    finally:
                        self.assertTrue(server.server_close())
