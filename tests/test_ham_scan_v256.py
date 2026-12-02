import json
import struct
import tempfile
import time
import unittest
from pathlib import Path
from openrf import ham_operating as op
from openrf.ham_scan import HamScan, plan, audio_activity
from openrf.radio import RadioReceiver, pcm_to_wav, RadioError
from openrf.storage import Repository
from test_radio_v053 import RadioApiTests, SyntheticPcmProcess, WaitProcess

BASE=dict(source='memories',dwell_seconds=5,activity_threshold=None,priority_id=None)

def wait_for(predicate):
    deadline=time.monotonic()+3
    while not predicate() and time.monotonic()<deadline: time.sleep(.01)
    if not predicate(): raise AssertionError('Timed out')

class ScanTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.repo=Repository(Path(tmp.name)/'private.sqlite')
        for n, freq, include in [('One',146520000,True),('Skip',146550000,False),('Two',440000000,True)]:
            op.save_memory(self.repo,dict(id=None,name=n,scan=include,config=dict(op.DEFAULT,frequency_hz=freq)))
    def test_plan_priority_and_exclusions(self):
        channels,dwell,threshold=plan(self.repo,dict(BASE,priority_id=3))
        self.assertEqual([c['name'] for c in channels],['Two','One'])
        self.assertEqual(dwell,5);self.assertIsNone(threshold)
        for overrides in [dict(priority_id=2),dict(dwell_seconds=True),dict(activity_threshold=0),dict(source='bad'),dict(extra=True)]:
            with self.assertRaises(ValueError): plan(self.repo,dict(BASE,**overrides))
        self.assertEqual(plan(self.repo,dict(BASE,source='vfo'))[0][0]['frequency_hz'],146520000)
    def test_audio_measurement_and_scan(self):
        self.assertEqual(audio_activity(pcm_to_wav(struct.pack('<hh',16384,-16384),24000)),50)
        calls=[]
        radio=RadioReceiver(lookup=lambda _:'stub',popen=lambda argv,**kw:calls.append(argv) or SyntheticPcmProcess(argv,**kw))
        scan=HamScan(radio);self.addCleanup(radio.close);self.addCleanup(scan.close)
        scan.start(self.repo,dict(BASE,priority_id=3));wait_for(lambda:not scan.status()['running'])
        d=scan.status();self.assertEqual(d['state'],'COMPLETE');self.assertEqual([r['name'] for r in d['results']],['Two','One']);self.assertFalse(d['transmit_enabled']);self.assertFalse(d['results'][0]['receiver_verified']);self.assertIn('440000000',calls[0]);self.assertIn('146520000',calls[1]);self.assertEqual(d['available_sample_id'],d['results'][-1]['sample_id'])
    def test_hold_and_stop(self):
        class Loud(SyntheticPcmProcess):
            def communicate(self,timeout=None):
                self.returncode=0;return struct.pack('<hh',16384,-16384)*1200,b''
        radio=RadioReceiver(lookup=lambda _:'stub',popen=Loud);scan=HamScan(radio);self.addCleanup(radio.close);self.addCleanup(scan.close)
        scan.start(self.repo,dict(BASE,activity_threshold=20));wait_for(lambda:scan.status()['state']=='HOLD')
        self.assertTrue(scan.status()['results'][0]['activity_candidate'])
        scan.stop();wait_for(lambda:not scan.status()['running']);self.assertEqual(scan.status()['state'],'STOPPED');self.assertEqual(len(scan.status()['results']),1)
    def test_cancel_active_and_missing_receiver(self):
        radio=RadioReceiver(lookup=lambda _:None);scan=HamScan(radio);self.addCleanup(radio.close);self.addCleanup(scan.close)
        with self.assertRaises(RadioError):scan.start(self.repo,BASE)
        radio.lookup=lambda _:'stub';radio.popen=WaitProcess
        scan.start(self.repo,BASE);wait_for(lambda:radio.status()['running']);scan.stop();wait_for(lambda:not scan.status()['running']);wait_for(lambda:not radio.status()['running']);self.assertEqual(scan.status()['state'],'STOPPED')

class ScanApiTests(RadioApiTests):
    def test_scan_endpoints_and_reservation(self):
        self.server.radio_receiver.popen=WaitProcess
        base='/api/radio/ham-scan';body=dict(BASE,source='vfo')
        self.assertEqual(self.http('GET',base+'/status')[0],200)
        self.assertEqual(self.http('POST',base+'/start',body,origin='http://untrusted.test')[0],403)
        self.assertEqual(self.http('POST',base+'/start',dict(body,dwell_seconds=0))[0],400)
        self.assertEqual(self.http('POST',base+'/start',body)[0],202)
        wait_for(lambda:self.server.radio_receiver.status()['running'])
        self.assertEqual(self.http('POST','/api/radio/start',dict(frequency_mhz=146.52,mode='nfm',duration_seconds=5))[0],409)
        self.assertEqual(self.http('POST','/api/radio/stop',{})[0],409)
        self.assertEqual(self.http('POST',base+'/stop',{})[0],200)
        wait_for(lambda:not self.server.ham_scan.status()['running'])
        for f in ['ham-tabs.js','ham-scan.js']:self.assertEqual(self.http('GET','/static/'+f)[0],200)
