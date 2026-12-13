"""Synthetic Remote ID fixtures, no radio or real aircraft data."""
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openrf.drivers.drone_remote_id import decode_location, location_report
from openrf.drivers.ble_bluez import scan_once
from openrf.routes.hardware import ble_scan

ADDR = 'AA:BB:CC:DD:EE:FF'
KEY = f'[CHG] Device {ADDR} ServiceData Key: 0000fffa-0000-1000-8000-00805f9b34fb'
VALUE = f'[CHG] Device {ADDR} ServiceData Value:'


def payload():
    m = bytearray(25)
    m[0:5] = bytes([0x12, 2, 40, 48, 0])
    struct.pack_into('<iiHHH', m, 5, 123456789, -234567890, 2200, 2400, 0)
    struct.pack_into('<H', m, 21, 1234)
    return bytes([13, 99]) + m


def sample(data=None):
    return 'Discovery started\n' + KEY + '\n' + VALUE + ' ' + (payload() if data is None else data).hex(' ')


class DroneRemoteIDTests(unittest.TestCase):
    def test_location_fields(self):
        self.assertEqual(decode_location(payload()), {'latitude':12.3456789,'longitude':-23.456789,
            'geodetic_altitude_m':200., 'barometric_altitude_m':100., 'ground_track_deg':220,
            'ground_speed_mps':12., 'seconds_into_hour':123.4})

    def test_unknowns(self):
        data = bytearray(payload()); data[3] = 3; data[4] = 181; data[5] = 255
        struct.pack_into('<HH', data, 15, 0, 0); struct.pack_into('<H', data, 23, 65535)
        row = decode_location(data)
        for name in ('geodetic_altitude_m','barometric_altitude_m','ground_track_deg','ground_speed_mps','seconds_into_hour'):
            self.assertIsNone(row[name])

    def test_invalid_types_lengths_coordinates(self):
        for header in (0x02, 0x22, 0x42, 0x52, 0xf2, 0x13):
            bad=bytearray(payload()); bad[2]=header; self.assertIsNone(decode_location(bad))
        for coords in ((0,0),(900000001,0),(0,1800000001)):
            bad=bytearray(payload()); struct.pack_into('<ii',bad,7,*coords); self.assertIsNone(decode_location(bad))
        self.assertIsNone(decode_location(payload()[:-1])); self.assertIsNone(decode_location(b'\x00'+payload()[1:]))

    def test_report_no_identity_and_dedup(self):
        result=location_report(sample()+'\n'+sample())
        self.assertEqual(len(result['aircraft_location_reports']),1)
        self.assertNotIn(ADDR,str(result)); self.assertNotIn(payload().hex(),str(result))
        self.assertEqual(result['freshness'],'UNVERIFIED_CACHED_PROPERTIES_POSSIBLE')

    def test_mismatched_inactive_and_wrong_key(self):
        for text in (sample().replace('Discovery started','Discovery stopped'),sample().replace('fffa','fffb'),sample().replace(VALUE,VALUE.replace(ADDR,'AA:BB:CC:DD:EE:00')),sample().replace(VALUE,'noise\n'+VALUE)):
            self.assertEqual(location_report(text)['aircraft_location_reports'],[])

    def test_multiline(self):
        raw=payload(); text='Discovery started\n'+KEY+'\n'+VALUE+'\n  '+raw[:16].hex(' ')+'  ...............\n  '+raw[16:].hex(' ')+'  ...........'
        self.assertEqual(location_report(text)['aircraft_location_reports'],[decode_location(raw)])

    def test_separate_driver_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'hci0').mkdir()
            def run(args,**kwargs):
                return subprocess.CompletedProcess(args,0,'Controller '+ADDR if args[-1]=='list' else sample(),'')
            result=scan_once(root=root,which=lambda _: '/usr/bin/bluetoothctl',run=run,remote_id=True)
            self.assertEqual(result['source'],'BLUEZ_REMOTE_ID_SAMPLE'); self.assertNotIn('records',result); self.assertNotIn(ADDR,str(result))
            self.assertEqual(len(result['aircraft_location_reports']),1)
            self.assertIn('records',scan_once(root=root,which=lambda _: '/usr/bin/bluetoothctl',run=run))

    def test_mode_no_receipt_and_no_browser_data(self):
        from unittest.mock import MagicMock
        from openrf.request_errors import RequestValidationError
        handler=MagicMock();handler.server.ble_scan_last=float('-inf')
        with patch('openrf.drivers.ble_bluez.scan_once',return_value={'source':'BLUEZ_REMOTE_ID_SAMPLE'}) as driver:
            ble_scan(handler,{'remote_id':True});driver.assert_called_once_with(remote_id=True)
            handler.server.ble_receipts.remember.assert_not_called()
            for bad in ({'remote_id':1},{'remote_id':False},{'remote_id':True,'latitude':0}):
                with self.assertRaises(RequestValidationError): ble_scan(handler,bad)
