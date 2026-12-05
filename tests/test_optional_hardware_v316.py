import unittest
from unittest.mock import patch
from pathlib import Path
from test_optional_features_v314 import OptionalHTTPTests as _HTTP
from openrf.server import ROUTER
from openrf.optional_features import service_running


class HardwareOptionalTests(unittest.TestCase):
    setUp = _HTTP.setUp
    launch = _HTTP.launch
    request = _HTTP.request
    ids = ('sdr_captures', 'weather_receiver', 'radio_receiver', 'ham_scan',
           'ham_aprs', 'ham_audio', 'ham_live', 'bluetooth_file_manager')

    def test_all_disabled_preserves_core_and_saved_data(self):
        folder = Path(self.tmp.name) / 'sdr-captures'
        folder.mkdir()
        marker = folder / 'existing.json'
        marker.write_bytes(b'prior capture')
        from contextlib import ExitStack
        names = ('SdrCaptureManager', 'WeatherRtl433Manager', 'RadioReceiver', 'HamScan',
                 'AprsReceiver', 'HamAudioReceiver', 'HamLiveReceiver', 'BluetoothFileManager')
        with ExitStack() as stack:
            factories = [stack.enter_context(patch('openrf.server.' + n)) for n in names]
            self.launch(','.join(self.ids))
        for factory in factories:
            factory.assert_not_called()
        states = self.request('/api/device/features')[1]['features']
        for name in self.ids:
            self.assertEqual(states[name]['state'], 'disabled')
        for method, path in ROUTER.routes:
            if (path.startswith(('/api/sdr/', '/api/weather/rtl433/', '/api/radio/ham-scan/',
                                '/api/radio/ham-audio/', '/api/radio/ham-live/')) or path in
                    ('/api/radio/status', '/api/radio/start', '/api/radio/stop',
                     '/api/radio/aprs/status', '/api/bluetooth/status')):
                status, data = self.request(path, method, {} if method == 'POST' else None)
                self.assertEqual((status, data['error_code']), (503, 'feature_unavailable'), path)
        for method, path in [('GET','/api/sdr/captures/test.csv'),('DELETE','/api/sdr/captures/test'),
                             ('GET','/api/radio/audio/test.wav'),('GET','/api/radio/ham-audio/clip/test.wav'),
                             ('POST','/api/radio/aprs/start'),('GET','/api/bluetooth/download/test'),
                             ('POST','/api/bluetooth/send')]:
            self.assertEqual(self.request(path, method, {} if method=='POST' else None)[0],503)
        for path in ('/api/health','/api/meta','/api/radio/profiles','/api/radio/operating',
                     '/api/radio/aprs/plan','/api/weather/status','/api/weather/stations','/'):
            self.assertEqual(self.request(path)[0],200,path)
        self.assertFalse(self.request('/api/meta')[1]['scan_active'])
        self.assertEqual(self.request('/api/sdr/status',authenticated=False)[0],401)
        self.assertEqual(self.request('/api/sdr/capture/start','POST',{},headers={'Origin':'https://evil.invalid'})[0],403)
        self.assertEqual(marker.read_bytes(),b'prior capture')

    def test_radio_failure_blocks_scan_but_not_other_receivers(self):
        with patch('openrf.server.RadioReceiver',side_effect=OSError('PRIVATE PATH')), patch('openrf.server.HamScan') as scan, self.assertLogs(level='WARNING') as logs:
            self.launch()
        scan.assert_not_called()
        self.assertNotIn('PRIVATE PATH',' '.join(logs.output))
        states = self.request('/api/device/features')[1]['features']
        self.assertEqual(states['radio_receiver']['state'],'unavailable')
        self.assertEqual(states['ham_scan']['blocked_by'],['radio_receiver'])
        self.assertEqual(self.request('/api/radio/ham-scan/status')[0],503)
        for path in ('/api/sdr/status','/api/weather/rtl433/status','/api/radio/ham-audio/status','/api/bluetooth/status'):
            self.assertEqual(self.request(path)[0],200)
        # No physical receiver operations: stub only the owned start method.
        with patch.object(self.server.sdr_captures,'start',return_value={'id':'synthetic'}) as start:
            self.assertEqual(self.request('/api/sdr/capture/start','POST',{})[0],202)
            start.assert_called_once()
            with patch.object(self.server.weather_receiver,'status',return_value={'running':True}):
                self.assertEqual(self.request('/api/sdr/capture/start','POST',{})[0],409)
            start.assert_called_once()

    def test_independent_audio_and_radio_start_with_disabled_peers(self):
        self.launch('ham_scan,sdr_captures,weather_receiver,ham_audio')
        with patch.object(self.server.radio_receiver,'start',return_value={'id':'synthetic'}) as start:
            self.assertEqual(self.request('/api/radio/start','POST',{'frequency_mhz':145,'mode':'FM','duration_seconds':2})[0],202)
            start.assert_called_once()
        with patch.object(self.server.ham_live,'start',return_value={'id':'synthetic'}) as start:
            self.assertEqual(self.request('/api/radio/ham-live/start','POST',{})[0],202)
            start.assert_called_once()
        self.assertFalse(service_running(None))
        self.assertEqual(self.request('/api/radio/ham-scan/status')[0],503)

del _HTTP

if __name__ == '__main__':
    unittest.main()
