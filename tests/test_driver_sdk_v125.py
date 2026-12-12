"""Inert descriptor validation and explicit demo lifecycle."""
import json
import unittest
from dataclasses import asdict, replace
from unittest.mock import patch

from openrf.drivers.expansion import expansion_report
from openrf.drivers.sdk import (FIXTURE_MANIFEST, SyntheticSession, capability_state,
                                parse_manifest, sdk_inventory)


def encoded(**changes):
    return json.dumps(dict(asdict(FIXTURE_MANIFEST), **changes)).encode()


class DriverSDKTests(unittest.TestCase):
    def test_manifest_roundtrip(self):
        self.assertEqual(parse_manifest(encoded()), FIXTURE_MANIFEST)

    def test_schema_rejects_unknown_fields_and_version(self):
        for changes in ({'sdk_version': True}, {'sdk_version': 2}, {'module': 'os'},
                        {'command': 'anything'}, {'capabilities': ['unknown']},
                        {'capabilities': ['synthetic_read'] * 2}, {'capabilities': [{}]},
                        {'capabilities': []}, {'driver_id': '../bad'}, {'title': '\nunsafe'}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                parse_manifest(encoded(**changes))

    def test_invalid_json(self):
        for raw in (b'', b' ' * 4097, b'\xff', b'[]', b'{"sdk_version":1,"sdk_version":1}',
                    b'[' * 1500 + b']' * 1500, b'null'):
            with self.subTest(raw=raw[:40]), self.assertRaises(ValueError):
                parse_manifest(raw)

    def test_other_valid_manifest_is_inert(self):
        manifest = parse_manifest(encoded(driver_id='vendor.sensor', capabilities=['device_read']))
        self.assertEqual(capability_state(manifest), 'not_allowlisted')
        with self.assertRaises(PermissionError):
            SyntheticSession(manifest, confirmed=True)

    def test_spoofed_builtin_cannot_run(self):
        for manifest in (replace(FIXTURE_MANIFEST, capabilities=('device_control',)),
                         replace(FIXTURE_MANIFEST, title='Other'),
                         replace(FIXTURE_MANIFEST, sdk_version=True)):
            with self.assertRaises(PermissionError):
                SyntheticSession(manifest, confirmed=True)

    def test_explicit_confirmation(self):
        for value in (False, 1, 'yes', None):
            with self.assertRaises(PermissionError):
                SyntheticSession(FIXTURE_MANIFEST, confirmed=value)

    def test_lifecycle(self):
        session = SyntheticSession(FIXTURE_MANIFEST, confirmed=True)
        self.assertEqual(session.state, 'disabled')
        with self.assertRaises(RuntimeError):
            session.read()
        with session:
            self.assertEqual(session.state, 'active')
            sample = session.read()
            self.assertEqual((sample.sequence, sample.value, sample.unit), (1, 1, 'count'))
            self.assertEqual(sample.provenance, 'DEMO')
            self.assertFalse(sample.hardware_verified)
            self.assertEqual(session.read().sequence, 2)
            with self.assertRaises(RuntimeError):
                session.start()
        self.assertEqual(session.state, 'closed')
        session.close()
        with self.assertRaises(RuntimeError):
            session.start()
        with self.assertRaises(RuntimeError):
            session.read()

    def test_context_cleanup_on_failure(self):
        session = SyntheticSession(FIXTURE_MANIFEST, confirmed=True)
        with self.assertRaisesRegex(ValueError, 'fixture error'):
            with session:
                raise ValueError('fixture error')
        self.assertEqual(session.state, 'closed')

    def test_bound_and_independence(self):
        with SyntheticSession(FIXTURE_MANIFEST, confirmed=True) as session:
            for n in range(1, 17):
                self.assertEqual(session.read().sequence, n)
            with self.assertRaises(RuntimeError):
                session.read()
            self.assertEqual(session.state, 'closed')
        with SyntheticSession(FIXTURE_MANIFEST, confirmed=True) as other:
            self.assertEqual(other.read().sequence, 1)

    def test_no_io_and_inventory(self):
        with patch('socket.create_connection', side_effect=AssertionError('network')), \
             patch('os.open', side_effect=AssertionError('device')), \
             patch('subprocess.Popen', side_effect=AssertionError('process')), \
             patch('builtins.open', side_effect=AssertionError('file')):
            self.assertEqual(expansion_report({})['sdk'], sdk_inventory())
            with SyntheticSession(parse_manifest(encoded()), confirmed=True) as session:
                self.assertEqual(session.read().provenance, 'DEMO')
        report = sdk_inventory()
        self.assertFalse(report['third_party_loading'])
        self.assertFalse(report['hardware_access'])
        self.assertFalse(report['control_authorized'])
