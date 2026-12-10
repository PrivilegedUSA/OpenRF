import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from openrf.thermal_serial import PROTOCOL, parse_frame, query_thermal_port
from openrf.request_errors import RequestValidationError
from openrf.drivers.serial_openrf import SerialSensorError
from test_optional_features_v314 import OptionalHTTPTests as _HTTP

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)

def packet(**kw):
    return dict(protocol=PROTOCOL, type='frame', hardware_id='test', width=2, height=2,
                unit='C', pixels=[0, 10, None, 20], captured_at_utc='2026-01-01T00:00:00Z', **{}) | kw

class ThermalTests(unittest.TestCase):
    def test_summary_and_freshness(self):
        f = parse_frame(packet(), now=NOW)
        self.assertEqual((f['minimum'], f['maximum'], f['mean'], f['valid_pixels']), (0,20,10,3))
        self.assertEqual(f['freshness'],'HISTORICAL_IMPORT')
        for stamp, state in [(None,'TIME_UNKNOWN'), ('2025-12-31T23:58:59Z','STALE'), ('2026-01-01T00:00:06Z','CLOCK_SKEW'), ('2026-01-01T00:00:00Z','DEVICE_TIME_UNVERIFIED')]:
            self.assertEqual(parse_frame(packet(captured_at_utc=stamp), hardware_id='test', now=NOW)['freshness'],state)
        self.assertFalse(f['calibration_verified'])
    def test_rejections(self):
        for change in [dict(width=True),dict(width=64,height=64),dict(pixels=[None]*4),dict(pixels=[0,1,2,True]),dict(pixels=[0,1,2,float('nan')]),dict(pixels=[0,1,2,10**400]),dict(pixels=[0]),dict(unit='F'),dict(captured_at_utc='2026-02-30T00:00:00Z'),dict(hardware_id='\n'),dict(extra=1)]:
            with self.subTest(change=change), self.assertRaises(RequestValidationError): parse_frame(packet(**change),now=NOW)
        with self.assertRaises(RequestValidationError): parse_frame(packet(),hardware_id='other',now=NOW)
    def test_exchange_closes_and_requires_handshake(self):
        hello=dict(protocol=PROTOCOL,type='hello',hardware_id='test',capabilities=['THERMAL_C_GRID'])
        with patch('openrf.thermal_serial.os.open',return_value=9) as op, patch('openrf.thermal_serial.os.close') as close, patch('openrf.thermal_serial._configure'), patch('openrf.thermal_serial._exchange',side_effect=[hello,packet()]) as exchange:
            self.assertEqual(query_thermal_port('ttyUSB0',['ttyUSB0'])['source'],'USB_SNAPSHOT')
            self.assertEqual([c.args[1] for c in exchange.call_args_list],[b'OPENRF THERMAL HELLO 1\n',b'OPENRF THERMAL FRAME 1\n'])
            close.assert_called_once_with(9)
            with self.assertRaises(SerialSensorError): query_thermal_port('/etc/passwd',['/etc/passwd'])
            op.assert_called_once()
        with patch('openrf.thermal_serial.os.open',return_value=9),patch('openrf.thermal_serial.os.close') as close,patch('openrf.thermal_serial._configure'),patch('openrf.thermal_serial._exchange',return_value={} ) as exchange:
            with self.assertRaises(SerialSensorError): query_thermal_port('ttyUSB0',['ttyUSB0'])
            exchange.assert_called_once();close.assert_called_once_with(9)

class ThermalHTTPTests(unittest.TestCase):
    setUp=_HTTP.setUp
    launch=_HTTP.launch
    request=_HTTP.request
    def test_private_preview_and_read(self):
        self.launch('weather_receiver')
        preview='/api/hardware/thermal/preview'; read='/api/hardware/thermal/read'
        with patch('openrf.thermal_serial.query_thermal_port') as query:
            self.assertEqual(self.request(preview,'POST',{'confirm':True,'frame':packet()},authenticated=False)[0],401)
            self.assertEqual(self.request(read,'POST',{'confirm':True,'port':'ttyUSB0'},headers={'Origin':'https://evil.invalid'})[0],403)
            self.assertEqual(self.request(read,'POST',{'confirm':False,'port':'ttyUSB0'})[0],400)
            self.assertEqual(self.request(preview+'?x=1','POST',{'confirm':True,'frame':packet()})[0],400)
            status, result=self.request(preview,'POST',{'confirm':True,'frame':packet()})
            self.assertEqual(status,200);self.assertEqual(result['source'],'HISTORICAL_IMPORT');query.assert_not_called()
            large=packet(width=64,height=32,pixels=[123.123456789]*2048)
            self.assertEqual(self.request(preview,'POST',{'confirm':True,'frame':large})[0],200)
            self.assertEqual(self.request(preview,'POST',{'confirm':True,'frame':packet(),'oversize':'x'*65536})[0],400)
            self.server.serial_lock.acquire()
            try:
                self.assertEqual(self.request(read,'POST',{'confirm':True,'port':'ttyUSB0'})[0],409)
            finally: self.server.serial_lock.release()
            query.assert_not_called()
            query.return_value=parse_frame(packet(),hardware_id='test')
            with patch('openrf.hardware.enumerate_serial_ports',return_value=['ttyUSB0']):
                self.assertEqual(self.request(read,'POST',{'confirm':True,'port':'ttyUSB0'})[0],200)
            query.assert_called_once_with('ttyUSB0',['ttyUSB0'])
            self.assertFalse(self.server.serial_lock.locked())
