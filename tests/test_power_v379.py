from datetime import datetime, timezone
import unittest
from unittest.mock import patch
from openrf.power_serial import PROTOCOL, parse_snapshot, query_power_port
from openrf.request_errors import RequestValidationError
from openrf.drivers.serial_openrf import SerialSensorError
from test_optional_features_v314 import OptionalHTTPTests as _HTTP

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def packet(**kw):
    return dict(protocol=PROTOCOL, type='snapshot', hardware_id='demo', captured_at_utc='2026-01-01T00:00:00Z',
                measurements=dict(battery_percent=60, remaining_wh=60, full_wh=100, battery_voltage_v=12,
                                  battery_power_w=-10, usb_input_w=0, solar_input_w=None, usb_output_w=5,
                                  battery_temperature_c=22),
                ports=dict(usb_input='inactive', solar_input='unsupported', usb_output='active')) | kw


class PowerTests(unittest.TestCase):
    def test_estimates_and_no_control(self):
        p=packet(); result=parse_snapshot(p,now=NOW)
        self.assertEqual(result['estimates'],dict(available_above_reserve_wh=40,hours_to_reserve=4,hours_to_full=None,reserve_status='above'))
        self.assertEqual(result['source'],'HISTORICAL_IMPORT')
        self.assertFalse(result['control_authorized']); self.assertFalse(result['reserve_enforced'])
        self.assertEqual(parse_snapshot(p,reserve_percent=70)['estimates']['hours_to_reserve'],0)
        p['measurements']['battery_power_w']=10
        self.assertEqual(parse_snapshot(p)['estimates']['hours_to_full'],4)
        p['measurements']['battery_power_w']=0
        self.assertIsNone(parse_snapshot(p)['estimates']['hours_to_full'])
        p['measurements']['remaining_wh']=None
        self.assertIsNone(parse_snapshot(p)['estimates']['available_above_reserve_wh'])

    def test_quality(self):
        for stamp, state in [(None,'TIME_UNKNOWN'),('2025-12-31T23:58:59Z','STALE'),('2026-01-01T00:00:06Z','CLOCK_SKEW'),('2026-01-01T00:00:00Z','DEVICE_TIME_UNVERIFIED')]:
            result=parse_snapshot(packet(captured_at_utc=stamp),hardware_id='demo',now=NOW)
            self.assertEqual(result['freshness'],state)
            self.assertEqual(result['estimates']['hours_to_reserve'],4 if state=='DEVICE_TIME_UNVERIFIED' else None)

    def test_bad_values(self):
        for field,value in [('battery_percent',101),('battery_power_w',True),('remaining_wh',101),('full_wh',0),('battery_voltage_v',float('nan')),('usb_output_w',-1),('usb_input_w',2),('solar_input_w',0),('battery_temperature_c',10**400)]:
            p=packet();p['measurements'][field]=value
            with self.subTest(field=field),self.assertRaises(RequestValidationError): parse_snapshot(p)
        for v in (True,-1,101,20.0,'20'):
            with self.assertRaises(RequestValidationError):parse_snapshot(packet(),reserve_percent=v)
        for changes in [dict(extra=1),dict(hardware_id='\n'),dict(captured_at_utc='2026-02-30T00:00:00Z'),dict(ports={}),dict(measurements={})]:
            with self.assertRaises(RequestValidationError):parse_snapshot(packet(**changes))
        with self.assertRaises(RequestValidationError):parse_snapshot(packet(),hardware_id='other')

    def test_serial_read_only(self):
        hello=dict(protocol=PROTOCOL,type='hello',hardware_id='demo',capabilities=['snapshot'])
        with patch('openrf.power_serial.os.open',return_value=9),patch('openrf.power_serial.os.close') as close,patch('openrf.power_serial._configure'),patch('openrf.power_serial._exchange',side_effect=[hello,packet()]) as exchange:
            self.assertEqual(query_power_port('ttyUSB0',['ttyUSB0'],reserve_percent=30)['reserve_percent'],30)
            self.assertEqual([c.args[1] for c in exchange.call_args_list],[b'OPENRF POWER HELLO 1\n',b'OPENRF POWER SNAPSHOT 1\n']);close.assert_called_once_with(9)
        with patch('openrf.power_serial.os.open',return_value=9),patch('openrf.power_serial.os.close') as close,patch('openrf.power_serial._configure'),patch('openrf.power_serial._exchange',return_value=hello|{'capabilities':['control']}) as exchange:
            with self.assertRaises(SerialSensorError):query_power_port('ttyUSB0',['ttyUSB0'])
            exchange.assert_called_once();close.assert_called_once_with(9)


class PowerHTTPTests(unittest.TestCase):
    setUp=_HTTP.setUp
    launch=_HTTP.launch
    request=_HTTP.request

    def test_private_read_preview(self):
        self.launch('weather_receiver');read='/api/hardware/power/read';preview='/api/hardware/power/preview'
        body=dict(confirm=True,port='ttyUSB0',reserve_percent=20)
        historical=dict(confirm=True,snapshot=packet(),reserve_percent=20)
        with patch('openrf.power_serial.query_power_port') as query:
            self.assertEqual(self.request(preview,'POST',historical,authenticated=False)[0],401)
            self.assertEqual(self.request(read,'POST',body,headers={'Origin':'https://evil.invalid'})[0],403)
            for bad in [body|{'confirm':False},body|{'reserve_percent':True},body|{'output_enabled':True},body|{'extra':'x'*4096}]:
                self.assertEqual(self.request(read,'POST',bad)[0],400)
            self.assertEqual(self.request(preview+'?x=1','POST',historical)[0],400)
            self.assertEqual(self.request(preview,'POST',historical|{'extra':'x'*16384})[0],400)
            status,result=self.request(preview,'POST',historical);self.assertEqual(status,200);self.assertEqual(result['source'],'HISTORICAL_IMPORT');query.assert_not_called()
            self.server.serial_lock.acquire()
            try:self.assertEqual(self.request(read,'POST',body)[0],409)
            finally:self.server.serial_lock.release()
            query.assert_not_called();query.return_value=parse_snapshot(packet(),hardware_id='demo')
            with patch('openrf.hardware.enumerate_serial_ports',return_value=['ttyUSB0']):self.assertEqual(self.request(read,'POST',body)[0],200)
            query.assert_called_once_with('ttyUSB0',['ttyUSB0'],reserve_percent=20);self.assertFalse(self.server.serial_lock.locked())
