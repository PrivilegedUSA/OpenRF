"""Expansion metadata does not open a device or confer authority."""
import importlib.util
import json
import unittest
from unittest.mock import patch

from openrf.drivers.expansion import DRIVERS, expansion_report
from openrf.hardware_manager import manager_report
from test_hardware_manager_v044 import sample_hardware, NOW
from test_optional_features_v314 import OptionalHTTPTests as _HTTP


class ExpansionTests(unittest.TestCase):
    def test_registry_contract(self):
        self.assertEqual(len({d.key for d in DRIVERS}), len(DRIVERS))
        for d in DRIVERS:
            if d.adapter_module:
                self.assertIsNotNone(importlib.util.find_spec(d.adapter_module))
                self.assertIn(d.operation, ('explicit_read', 'explicit_receive', 'explicit_control'))
            else:
                self.assertEqual(d.prerequisite, 'future')
                self.assertIn(d.operation, ('planned_read', 'planned_control'))

    def test_no_io_and_no_inferred_hardware(self):
        hw = sample_hardware(ports=['ttyUSB0'], tools={'rtl_433': True})
        hw['usb_devices'][0]['product'] = 'Private thermal camera claim'
        with patch('socket.create_connection', side_effect=AssertionError('network')), patch('os.open', side_effect=AssertionError('device')), patch('subprocess.Popen', side_effect=AssertionError('process')):
            report = expansion_report(hw)
        entries = {e['key']: e for e in report['entries']}
        self.assertEqual(entries['weather_serial']['state'], 'candidate_visible_unverified')
        self.assertEqual(entries['weather_rtl433']['state'], 'tool_visible_unverified')
        self.assertEqual(entries['weather_ecowitt']['state'], 'manual_setup_required')
        self.assertEqual(entries['thermal']['state'], 'candidate_visible_unverified')
        self.assertTrue(all(not e['hardware_verified'] and not e['control_authorized'] for e in entries.values()))
        self.assertNotIn('ttyUSB0', json.dumps(report)); self.assertNotIn('Private', json.dumps(report))
        self.assertFalse(report['hardware_probed'])
        self.assertFalse(report['control_authorized'])

    def test_missing_permission_unknown_and_integration(self):
        def states(hw):
            return {e['key']: e['state'] for e in expansion_report(hw)['entries']}
        self.assertEqual(states({})['weather_serial'], 'inventory_unknown')
        self.assertEqual(states({})['weather_rtl433'], 'inventory_unknown')
        hw = sample_hardware(ports=['ttyUSB0'], access='permission_denied', tools={'rtl_433': False})
        self.assertEqual(states(hw)['weather_serial'], 'permission_denied')
        self.assertEqual(states(hw)['weather_rtl433'], 'missing_prerequisites')
        self.assertEqual(states(sample_hardware())['weather_serial'], 'missing_prerequisites')
        self.assertEqual(manager_report(hw, now=NOW)['expansion'], expansion_report(hw))


class ExpansionHTTPTests(unittest.TestCase):
    setUp = _HTTP.setUp
    launch = _HTTP.launch
    request = _HTTP.request

    def test_existing_private_manager_route(self):
        self.launch('weather_receiver')
        with patch('openrf.hardware.status_report', return_value=sample_hardware(tools={'rtl_433':True})) as inventory:
            self.assertEqual(self.request('/api/hardware/manager', authenticated=False)[0],401)
            inventory.assert_not_called()
            status, body = self.request('/api/hardware/manager')
            self.assertEqual(status,200)
            self.assertTrue(body['expansion']['metadata_only'])
            self.assertFalse(body['expansion']['control_authorized'])
            self.assertEqual(body['expansion']['sdk']['sdk_version'], 1)
            self.assertFalse(body['expansion']['sdk']['third_party_loading'])
            self.assertFalse(body['expansion']['sdk']['hardware_access'])
            inventory.assert_called_once()
