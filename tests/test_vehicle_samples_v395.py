"""Bounded sensor-series regression, with synthetic adapter replies only."""
import threading
import unittest
from unittest.mock import patch
from openrf.vehicle_diagnostics import usb
from openrf.vehicle_diagnostics.protocol import NUMERIC_PIDS
from openrf.drivers.serial_openrf import SerialSensorError
from test_vehicle_usb_v392 import FakeAdapter

class SensorSamples(unittest.TestCase):
    def test_fixed_allowlist(self):
        self.assertEqual(set(usb.SAMPLE_REQUESTS), {f'sample-{pid:02X}' for pid in NUMERIC_PIDS})
        for kind in ('sample-00', 'sample-04\r04', 'sample-ff', 'sample-0c', 'sample-03'):
            with self.assertRaises(SerialSensorError): usb.validate_scan(kind)

    def test_series_preserves_gaps_and_zero(self):
        a = FakeAdapter()
        responses = iter(('410C0000>', 'NO DATA>', '410C1AF8\r410C1000>'))
        def exchange(cmd, timeout):
            result = a.exchange(cmd, timeout)
            return next(responses) if cmd == '010C' else result
        with patch.object(usb.time, 'sleep') as sleep:
            d = usb.scan_session(exchange, protocol=6, kind='sample-0C')
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(sleep.call_args.args, (1.0,))
        self.assertEqual(d['source'], 'USB_SENSOR_SERIES')
        self.assertFalse(d['ecu_identity_available'])
        self.assertFalse(d['vehicle_identity_verified'])
        self.assertEqual([c['outcome'] for c in d['captures']], ['valid', 'no_data', 'valid'])
        self.assertEqual(d['captures'][0]['replies'][0]['value']['value'], 0)
        self.assertEqual(len(d['captures'][2]['replies']), 2)
        self.assertEqual(a.commands[-7:], ['010C','ATDPN','010C','ATDPN','010C','ATDPN','ATPC'])
        self.assertTrue(all(c['captured_at_utc'] for c in d['captures']))

    def test_voltage_not_battery(self):
        a=FakeAdapter(overrides={'0142':'41423520>'})
        with patch.object(usb.time,'sleep'):
            d=usb.scan_session(a.exchange,protocol=6,kind='sample-42')
        self.assertEqual(d['captures'][0]['replies'][0]['value'], {'name':'ECU supply voltage','value':13.6,'unit':'V'})

    def test_cancel_between_samples(self):
        a=FakeAdapter(overrides={'010D':'410D00>'}); cancel=threading.Event()
        def wait(seconds):
            self.assertEqual(seconds,1.0); cancel.set(); return True
        with patch.object(cancel,'wait',side_effect=wait):
            with self.assertRaises(SerialSensorError) as ctx:
                usb.scan_session(a.exchange,protocol=6,kind='sample-0D',cancel=cancel)
        self.assertEqual(ctx.exception.code,'cancelled')
        self.assertEqual(a.commands.count('010D'),1)

    def test_transport_failure_not_retried(self):
        a=FakeAdapter(overrides={'010D':'410D00>'})
        def exchange(cmd,timeout):
            if cmd=='010D' and a.commands.count(cmd): raise SerialSensorError('timeout','timeout')
            return a.exchange(cmd,timeout)
        with patch.object(usb.time,'sleep'):
            with self.assertRaises(SerialSensorError): usb.scan_session(exchange,protocol=6,kind='sample-0D')
        self.assertEqual(a.commands.count('010D'),1)
