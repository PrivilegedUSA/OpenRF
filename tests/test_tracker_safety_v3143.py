"""Synthetic BlueZ property-event fixtures; no receiver is required."""
import subprocess
import tempfile
import unittest
from pathlib import Path

from openrf.drivers.ble_bluez import scan_once, tracker_marker_report

ADDRESS = 'AA:BB:CC:DD:EE:FF'
MARKER = f'[CHG] Device {ADDRESS} ServiceData Key: 0000fcb2-0000-1000-8000-00805f9b34fb'


class TrackerMarkerTests(unittest.TestCase):
    def test_exact_marker_and_no_identifier_output(self):
        result = tracker_marker_report('Discovery started\n' + MARKER + '\n' + MARKER)
        self.assertTrue(result['reported'])
        self.assertNotIn(ADDRESS, str(result))
        self.assertEqual(set(result), {'schema', 'marker', 'reported', 'freshness'})

    def test_no_name_manufacturer_uuid_or_partial_match(self):
        for line in [MARKER.replace('[CHG]', '[NEW]'), MARKER.replace('ServiceData Key:', 'Name:'),
                     MARKER.replace('ServiceData Key:', 'UUID:'), MARKER + '0',
                     MARKER.replace('fcb2', 'fcb3'), MARKER.replace('ServiceData Key:', 'ManufacturerData Key:'),
                     'prefix ' + MARKER, MARKER + ' unrelated']:
            with self.subTest(line=line):
                self.assertFalse(tracker_marker_report('Discovery started\n' + line)['reported'])

    def test_requires_active_discovery(self):
        for output in [MARKER, MARKER + '\nDiscovery started', 'Discovery started\nDiscovery stopped\n' + MARKER]:
            self.assertFalse(tracker_marker_report(output)['reported'])

    def test_short_key_and_controller_event(self):
        self.assertTrue(tracker_marker_report(f'[CHG] Controller {ADDRESS} Discovering: yes\n[CHG] Device {ADDRESS} ServiceData.Key: 0xFCB2')['reported'])

    def test_scan_includes_only_aggregate_marker_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'hci0').mkdir()
            def run(args, **kwargs):
                if args[-1] == 'list':
                    return subprocess.CompletedProcess(args, 0, 'Controller ' + ADDRESS, '')
                return subprocess.CompletedProcess(args, 0, 'Discovery started\n' + MARKER, '')
            result = scan_once(root=root, which=lambda _: '/usr/bin/bluetoothctl', run=run)
            self.assertTrue(result['tracker_safety']['reported'])
            self.assertNotIn(ADDRESS, str(result['tracker_safety']))
            self.assertEqual(result['source'], 'BLUEZ_BLE')
