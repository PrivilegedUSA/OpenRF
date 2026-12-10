import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from openrf.hazard_serial import PROTOCOL, parse_snapshot, query_hazard_port
from openrf.drivers.serial_openrf import SerialSensorError
from openrf.request_errors import RequestValidationError
from test_optional_features_v314 import OptionalHTTPTests as _HTTP

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def packet(kind='lightning', **kw):
    measures = ({'event': 'strike_reported', 'distance_km': 12} if kind == 'lightning' else
                {'counts': 30, 'window_seconds': 15, 'dose_rate_usv_h': None})
    return dict(protocol=PROTOCOL, type='snapshot', hardware_id='test', kind=kind,
                captured_at_utc='2026-01-01T00:00:00Z', measurements=measures) | kw


class HazardTests(unittest.TestCase):
    def test_lightning_and_quality(self):
        result = parse_snapshot(packet(), now=NOW)
        self.assertEqual(result['measurements']['distance_km'], 12)
        self.assertEqual(result['freshness'], 'HISTORICAL_IMPORT')
        self.assertFalse(result['safety_assessment'])
        self.assertFalse(result['identity_verified'])
        self.assertFalse(result['calibration_verified'])
        for stamp, state in [(None, 'TIME_UNKNOWN'), ('2025-12-31T23:58:59Z', 'STALE'),
                             ('2026-01-01T00:00:06Z', 'CLOCK_SKEW'), ('2026-01-01T00:00:00Z', 'DEVICE_TIME_UNVERIFIED')]:
            self.assertEqual(parse_snapshot(packet(captured_at_utc=stamp), hardware_id='test', now=NOW)['freshness'], state)
        for event in ('noise', 'disturber', 'no_event_reported', 'unknown'):
            self.assertEqual(parse_snapshot(packet(measurements={'event':event, 'distance_km':None}))['measurements']['event'], event)

    def test_counts_and_dose_are_separate(self):
        result = parse_snapshot(packet('radiation'))
        self.assertEqual(result['counts_per_minute'], 120)
        self.assertIsNone(result['measurements']['dose_rate_usv_h'])
        for m, cpm in [({'counts':0,'window_seconds':60,'dose_rate_usv_h':None},0),
                       ({'counts':None,'window_seconds':None,'dose_rate_usv_h':0.12},None)]:
            result = parse_snapshot(packet('radiation', measurements=m))
            self.assertEqual(result['counts_per_minute'], cpm)
            self.assertEqual(result['measurements'], m)

    def test_bad_fields(self):
        for changes in [dict(kind_override='x'),dict(hardware_id='\n'),dict(captured_at_utc='2026-02-30T00:00:00Z'),
                        dict(measurements={'event':'noise','distance_km':0}),dict(measurements={'event':'strike_reported','distance_km':True}),
                        dict(measurements={'event':'strike_reported','distance_km':float('nan')}),
                        dict(measurements={'event':'strike_reported','distance_km':10**400}),dict(measurements=[]),dict(extra=True)]:
            with self.subTest(changes=changes), self.assertRaises(RequestValidationError):
                parse_snapshot(packet(**changes))
        for counts, window, dose in [(None,1,None),(0,None,None),(1,0,None),(1,.1,None),(True,60,None),
                                     (1.5,60,None),(0,60,float('inf')),(None,None,None),(0,60,-1)]:
            with self.subTest(counts=counts,window=window,dose=dose), self.assertRaises(RequestValidationError):
                parse_snapshot(packet('radiation',measurements=dict(counts=counts,window_seconds=window,dose_rate_usv_h=dose)))
        with self.assertRaises(RequestValidationError): parse_snapshot(packet(),hardware_id='different')
        with self.assertRaises(RequestValidationError): parse_snapshot(packet(),expected_kind='radiation')

    def test_usb_handshake_and_close(self):
        hello=dict(protocol=PROTOCOL,type='hello',hardware_id='test',capabilities=['lightning','radiation'])
        with patch('openrf.hazard_serial.os.open',return_value=9) as op, patch('openrf.hazard_serial.os.close') as close, patch('openrf.hazard_serial._configure'), patch('openrf.hazard_serial._exchange',side_effect=[hello,packet('radiation')]) as exchange:
            self.assertEqual(query_hazard_port('ttyUSB0',['ttyUSB0'],'radiation')['source'],'USB_SNAPSHOT')
            self.assertEqual([c.args[1] for c in exchange.call_args_list],[b'OPENRF HAZARD HELLO 1\n',b'OPENRF HAZARD RADIATION 1\n'])
            close.assert_called_once_with(9)
            with self.assertRaises(SerialSensorError): query_hazard_port('/etc/passwd',['/etc/passwd'],'lightning')
            op.assert_called_once()
        for invalid in [{},hello|{'capabilities':['radiation']},hello|{'capabilities':['lightning','lightning']},hello|{'capabilities':[{}]}]:
            with patch('openrf.hazard_serial.os.open',return_value=9),patch('openrf.hazard_serial.os.close') as close,patch('openrf.hazard_serial._configure'),patch('openrf.hazard_serial._exchange',return_value=invalid) as exchange:
                with self.assertRaises(SerialSensorError): query_hazard_port('ttyUSB0',['ttyUSB0'],'lightning')
                exchange.assert_called_once(); close.assert_called_once_with(9)
        with patch('openrf.hazard_serial.os.open',return_value=9),patch('openrf.hazard_serial.os.close') as close,patch('openrf.hazard_serial._configure'),patch('openrf.hazard_serial._exchange',side_effect=[hello,SerialSensorError('timeout')]):
            with self.assertRaises(SerialSensorError): query_hazard_port('ttyUSB0',['ttyUSB0'],'lightning')
            close.assert_called_once_with(9)


class HazardHTTPTests(unittest.TestCase):
    setUp=_HTTP.setUp
    launch=_HTTP.launch
    request=_HTTP.request

    def test_private_preview_and_read(self):
        self.launch('weather_receiver')
        preview='/api/hardware/hazard/preview'; read='/api/hardware/hazard/read'
        body={'confirm':True,'port':'ttyUSB0','kind':'radiation'}
        with patch('openrf.hazard_serial.query_hazard_port') as query:
            self.assertEqual(self.request(preview,'POST',{'confirm':True,'snapshot':packet()},authenticated=False)[0],401)
            self.assertEqual(self.request(read,'POST',body,headers={'Origin':'https://evil.invalid'})[0],403)
            self.assertEqual(self.request(read,'POST',body|{'confirm':False})[0],400)
            self.assertEqual(self.request(read,'POST',body|{'kind':'unknown'})[0],400)
            self.assertEqual(self.request(read,'POST',body|{'extra':'x'*4096})[0],400)
            self.assertEqual(self.request(preview+'?x=1','POST',{'confirm':True,'snapshot':packet()})[0],400)
            self.assertEqual(self.request(preview,'POST',{'confirm':True,'snapshot':packet(),'extra':'x'*16384})[0],400)
            status,result=self.request(preview,'POST',{'confirm':True,'snapshot':packet('radiation')})
            self.assertEqual(status,200); self.assertEqual(result['source'],'HISTORICAL_IMPORT'); query.assert_not_called()
            self.server.serial_lock.acquire()
            try: self.assertEqual(self.request(read,'POST',body)[0],409)
            finally: self.server.serial_lock.release()
            query.assert_not_called()
            query.return_value=parse_snapshot(packet('radiation'),hardware_id='test')
            with patch('openrf.hardware.enumerate_serial_ports',return_value=['ttyUSB0']):
                self.assertEqual(self.request(read,'POST',body)[0],200)
            query.assert_called_once_with('ttyUSB0',['ttyUSB0'],'radiation')
            self.assertFalse(self.server.serial_lock.locked())
