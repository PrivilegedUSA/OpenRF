"""Synthetic sysfs fixtures only; no real radio or audio device is opened."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from test_radio_v053 import RadioApiTests
from openrf.ham_transceiver import inspect_interfaces, receive_inputs


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def usb(self, name, vid, pid):
        p = self.root/'bus/usb/devices'/name
        p.mkdir(parents=True)
        (p/'idVendor').write_text(vid)
        (p/'idProduct').write_text(pid)
        (p/'product').write_text('Fixture only')
        (p/'serial').write_text('PRIVATE')
        (p/'busnum').write_text('1')
        (p/'devnum').write_text(name.split('-')[-1])
        return p

    def endpoint(self, category, name, parent):
        p = self.root/'class'/category/name
        p.mkdir(parents=True)
        (p/'device').symlink_to(parent, target_is_directory=True)

    def test_aioc_association_and_no_unrelated_audio(self):
        a = self.usb('1-1', '1209', '7388')
        b = self.usb('1-2', '0d8c', '013c')
        c = self.usb('1-3', '10c4', 'ea60')
        self.endpoint('tty', 'ttyACM0', a)
        self.endpoint('hidraw', 'hidraw1', a)
        self.endpoint('sound', 'card2', a)
        self.endpoint('sound', 'card3', b)
        self.endpoint('tty', 'ttyUSB1', c)
        for name in ('pcmC2D0c','pcmC2D0p','pcmC3D1c'):
            (self.root/'class/sound'/name).mkdir()
        report = inspect_interfaces(self.root, lookup=lambda _: None)
        self.assertTrue(report['inventory_available'])
        first, second, third = report['interfaces']
        self.assertEqual(first['kind'], 'aioc_descriptor')
        self.assertEqual(receive_inputs(report)[0], {'driver':'aioc','usb_path':'1-1','connection':'1209:7388/1/1','card':2,'pcm':0})
        self.assertEqual(first['serial_ports'], ['ttyACM0'])
        self.assertEqual(first['hid_nodes'], ['hidraw1'])
        self.assertEqual(first['audio_cards'], [{'card':'card2','capture_devices':[0],'playback_devices':[0]}])
        self.assertEqual(second['kind'], 'generic_audio_candidate')
        self.assertEqual(third['kind'], 'generic_serial_candidate')
        self.assertFalse(first['radio_verified'])
        self.assertFalse(report['transmit_supported'])
        self.assertFalse(report['transmit_enabled'])
        self.assertNotIn('PRIVATE', json.dumps(report))

    def test_missing_sysfs_and_disappearing_endpoint(self):
        self.assertFalse(inspect_interfaces(self.root, lookup=lambda _:None)['inventory_available'])
        a = self.usb('1-1','1209','7388')
        self.endpoint('tty','ttyACM0',a/'missing')
        report = inspect_interfaces(self.root, lookup=lambda _:None)
        self.assertEqual(report['interfaces'][0]['serial_ports'], [])
        self.assertEqual(report['transmit_state'],'LOCKED')

class HamApiTests(RadioApiTests):
    def test_interfaces_is_read_only_and_local(self):
        report = inspect_interfaces(Path('/nonexistent'), lookup=lambda _:None)
        with patch('openrf.ham_transceiver.inspect_interfaces', return_value=report):
            status, raw, _ = self.http('GET','/api/radio/interfaces')
            self.assertEqual(status,200)
            self.assertFalse(json.loads(raw)['transmit_enabled'])
            status, _, _ = self.http('GET','/api/radio/interfaces',origin='http://untrusted.test')
            self.assertEqual(status,403)
            status, _, _ = self.http('POST','/api/radio/interfaces',{})
            self.assertIn(status,(400,404,405))
            status, _, _ = self.http('POST','/api/radio/ptt',{})
            self.assertIn(status,(400,404,405))
            status, _, _ = self.http('GET','/static/ham-transceiver.js')
            self.assertEqual(status,200)
