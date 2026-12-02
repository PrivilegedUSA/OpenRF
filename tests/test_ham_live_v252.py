import base64
import subprocess
import sys
import time
import unittest
from unittest.mock import patch
from openrf.ham_live import HamLiveReceiver, CHUNK, RING
from openrf.radio import RadioError
from test_ham_audio_v251 import ITEM, REPORT

SETTINGS = {'selection':ITEM, 'receive_only_confirmed':True}

class LiveTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.report = REPORT
        self.m = HamLiveReceiver(inventory=lambda:self.report, lookup=lambda _: 'arecord', popen=self.fake)
        self.addCleanup(self.m.close)
    def fake(self, argv, **kwargs):
        self.calls.append(argv)
        # Real pipe/process semantics, synthetic bytes, no audio hardware.
        return subprocess.Popen([sys.executable, '-u', '-c', 'import os,time\nwhile True:\n os.write(1,b"\\x01\\x00"*4000); time.sleep(.02)'], **kwargs)
    def wait(self, predicate):
        deadline=time.monotonic()+3
        while not predicate() and time.monotonic()<deadline: time.sleep(.02)
        self.assertTrue(predicate())
    def test_frames_token_and_stop(self):
        r=self.m.start(SETTINGS); token=r['token']
        self.assertEqual(self.calls[0],['arecord','-q','-D','plughw:2,0','-t','raw','-f','S16_LE','-c','1','-r','16000'])
        self.wait(lambda: self.m.seq>=2)
        with self.assertRaises(RadioError): self.m.poll({'token':'wrong','after':0})
        with self.assertRaises(RadioError): self.m.poll({'token':'é'*32,'after':0})
        with self.assertRaises(RadioError): self.m.start(SETTINGS)
        response=self.m.poll({'token':token,'after':0}); self.assertTrue(response['running']); self.assertEqual(len(base64.b64decode(response['frames'][0]['pcm'])),CHUNK)
        self.wait(lambda: self.m.seq>RING+1)
        response=self.m.poll({'token':token,'after':0});self.assertTrue(response['gap']);self.assertLessEqual(len(response['frames']),RING)
        self.m.stop_live({'token':token});self.wait(lambda:not self.m.status()['running']);self.assertEqual(self.m.status()['current']['state'],'STOPPED');self.assertEqual(self.m.poll({'token':token,'after':0})['frames'],[])
    def test_lease_expiry(self):
        with patch('openrf.ham_live.LEASE',.2):
            self.m.start(SETTINGS);self.wait(lambda:not self.m.status()['running']);self.assertEqual(self.m.status()['current']['state'],'EXPIRED')
    def test_hard_deadline(self):
        with patch('openrf.ham_live.MAX_SESSION',.2):
            self.m.start(SETTINGS);self.wait(lambda:not self.m.status()['running']);self.assertEqual(self.m.status()['current']['state'],'EXPIRED')
    def test_disconnect(self):
        self.m.start(SETTINGS);self.wait(lambda:self.m.seq>0);self.report={'interfaces':[]};self.wait(lambda:not self.m.status()['running']);self.assertEqual(self.m.status()['current']['state'],'FAILED')
    def test_reject_bad_selection(self):
        for bad in (dict(SETTINGS,receive_only_confirmed=False),dict(SETTINGS,selection=dict(ITEM,card=5)),dict(SETTINGS,transmit=True)):
            with self.assertRaises(RadioError): self.m.start(bad)
        self.assertFalse(self.calls)
    def test_close(self):
        self.m.start(SETTINGS);self.m.close();self.assertFalse(self.m.status()['running']);self.assertFalse(self.m.frames)

from test_radio_v053 import RadioApiTests
class LiveApiTests(RadioApiTests):
    def test_live_api_and_mutual_exclusion(self):
        import json
        m=self.server.ham_live
        m.inventory=lambda:REPORT; m.lookup=lambda _: 'arecord'
        m.popen=lambda argv,**kw: subprocess.Popen([sys.executable,'-u','-c','import os,time\nwhile True:\n os.write(1,b"\\x00"*8000); time.sleep(.1)'],**kw)
        path='/api/radio/ham-live/'
        self.assertEqual(self.http('POST',path+'start',SETTINGS,origin='http://untrusted.test')[0],403)
        code,raw,_=self.http('POST',path+'start',SETTINGS);self.assertEqual(code,202,raw)
        token=json.loads(raw)['token']
        self.assertEqual(self.http('POST','/api/radio/ham-audio/start',dict(SETTINGS,duration_seconds=5))[0],409)
        self.assertEqual(self.http('POST',path+'poll',{'token':'invalid','after':0})[0],403)
        self.assertEqual(self.http('POST',path+'poll',{'token':token,'after':0})[0],200)
        self.assertEqual(self.http('POST',path+'stop',{'token':token})[0],200)
        self.assertEqual(self.http('GET','/static/ham-live.js')[0],200)
