import json
import subprocess
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

from openrf.wireless_channels import aggregate, channel, parse_survey, report, utilization
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository


class WirelessChannelsTests(unittest.TestCase):
    def test_aggregate_distinct_bands_overlap_and_privacy(self):
        def ap(n, freq):
            return {'bssid': f'00:00:00:00:00:{n:02x}', 'frequency_mhz': freq, 'ssid': 'private', 'signal_quality_percent': 90}
        rows, excluded = aggregate([ap(1, 2412), ap(1, 2412), ap(2, 2417), ap(3, 2437), ap(4, 5180), ap(5, 5955), ap(6, None)])
        self.assertEqual(excluded, 1)
        self.assertEqual([(r['channel'],r['access_points'],r['nearby_center_count']) for r in rows], [(1,1,1),(2,1,1),(6,1,0),(36,1,None),(1,1,None)])
        self.assertNotIn('private', str(rows)); self.assertNotIn('bssid', str(rows))
        self.assertEqual(channel(2484), ('2.4 GHz',14)); self.assertEqual(channel(5935),('6 GHz',2)); self.assertIsNone(channel(2420))

    def test_report_consent_and_unavailable(self):
        for body in ({'mode':'scan','authorized':1}, {'mode':'scan','authorized':True,'interface':'wlan0'}, {'mode':'unknown','authorized':True}):
            with self.assertRaises(RequestValidationError):
                report(body,interfaces=lambda:self.fail('queried'))
        body={'mode':'scan','authorized':True}
        self.assertEqual(report(body,interfaces=lambda:[])['status'],'no_linux_wifi')
        data=report(body,interfaces=lambda:['wlan0'],scan=lambda:{'records':[],'interface':'wlan0'})
        self.assertEqual(data['status'],'reported'); self.assertEqual(data['freshness'],'UNVERIFIED_CACHED_POSSIBLE');self.assertIsNone(data['utilization']['busy_percent']);self.assertFalse(data['history_saved'])

    def test_survey_counter_delta_and_invalid(self):
        def sample(active,busy,freq=2412):
            return f'Survey data from wlan0\n frequency: {freq} MHz [in use]\n channel active time: {active} ms\n channel busy time: {busy} ms\n frequency: 2437 MHz\n channel active time: 9999 ms\n'
        self.assertEqual(parse_survey(sample(100,25)),{'frequency_mhz':2412,'active':100,'busy':25})
        self.assertIsNone(parse_survey(sample(100,101)));self.assertIsNone(parse_survey(sample(100,25)+sample(100,25)))
        def measure(a,b):
            samples=iter([a,b]);calls=[]
            def runner(args,**kw):
                calls.append(args);self.assertEqual(kw['timeout'],3)
                return subprocess.CompletedProcess(args,0,next(samples),'')
            result=utilization('wlan0',lookup=lambda _: 'iw',runner=runner,sleep=lambda _:None)
            self.assertTrue(all(x==['iw','dev','wlan0','survey','dump'] for x in calls));return result
        self.assertEqual(measure(sample(100,25),sample(1100,275))['busy_percent'],25)
        for b in (sample(99,24),sample(1100,275,2437),sample(1100,24),sample(1100,1099),sample(100,25)):
            self.assertIsNone(measure(sample(100,25),b)['busy_percent'])
        self.assertEqual(utilization('wlan0',lookup=lambda _:None)['status'],'tool_unavailable')

    def test_authenticated_route_shared_scan_lock_and_cooldown(self):
        with tempfile.TemporaryDirectory() as root:
            server=create_server(Repository(Path(root)/'local.sqlite3'),port=0)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            def post(body,headers=None,path='/api/network/wireless-channels'):
                conn=HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                try:
                    conn.request('POST',path,json.dumps(body),{'Content-Type':'application/json',**(headers or {})})
                    response=conn.getresponse();response.read();return response.status,response.getheader('Cache-Control')
                finally:conn.close()
            try:
                auth={'Authorization':'Bearer '+server.admin_token};body={'mode':'scan','authorized':True}
                with patch('openrf.wireless_channels.report',return_value={'status':'reported'}) as run:
                    self.assertEqual(post(body)[0],401);self.assertEqual(post(body,{**auth,'Origin':'https://evil.example'})[0],403)
                    self.assertEqual(post({**body,'authorized':False},auth)[0],400);self.assertEqual(post(body,auth,'/api/network/wireless-channels?x=1')[0],400)
                    server.wifi_scan_lock.acquire()
                    try:self.assertEqual(post(body,auth)[0],409)
                    finally:server.wifi_scan_lock.release()
                    run.assert_not_called();self.assertEqual(post(body,auth),(200,'no-store'))
                    # The handler sends the response before its finally block releases the
                    # shared lock. Wait for completion so the next request tests cooldown,
                    # not a still-running handler (already tested as 409 above).
                    self.assertTrue(server.wifi_scan_lock.acquire(timeout=5))
                    server.wifi_scan_lock.release()
                    self.assertEqual(post(body,auth)[0],429)
                    self.assertTrue(server.wifi_scan_lock.acquire(timeout=5))
                    server.wifi_scan_lock.release()
                    self.assertEqual(post({'mode':'utilization','authorized':True},auth)[0],200);self.assertEqual(run.call_count,2)
            finally:
                server.shutdown();server.server_close();thread.join(5)
