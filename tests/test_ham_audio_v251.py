import json
import time
import unittest
from unittest.mock import patch
from openrf.ham_audio import HamAudioReceiver, RATE
from openrf.ham_transceiver import receive_inputs
from openrf.radio import RadioError
from test_radio_v053 import RadioApiTests

ITEM = {'driver':'aioc','usb_path':'1-1','connection':'1209:7388/1/2','card':2,'pcm':0}
REPORT = {'interfaces':[{'kind':'aioc_descriptor','usb_path':'1-1','connection':ITEM['connection'],'audio_cards':[{'card':'card2','capture_devices':[0],'playback_devices':[0]}]}]}
SETTINGS = {'selection':ITEM,'duration_seconds':5,'receive_only_confirmed':True}

class Process:
    returncode=0
    def communicate(self, timeout): return b'\x00\x00'*(5*RATE), None
    def kill(self): pass
    def terminate(self): pass
    def wait(self, timeout): pass

class HamAudioTests(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        self.manager=HamAudioReceiver(inventory=lambda:REPORT, lookup=lambda _: '/stub/arecord', popen=self.open)
        self.addCleanup(self.manager.close)
    def open(self, argv, **kw):
        self.calls.append(argv); return Process()
    def wait(self):
        deadline=time.monotonic()+2
        while self.manager.status()['running'] and time.monotonic()<deadline: time.sleep(.01)
        return self.manager.status()['current']
    def test_capture_exact_selected_input_and_discard(self):
        self.assertEqual(receive_inputs(REPORT),[ITEM]); rec=self.manager.start(SETTINGS)
        self.assertEqual(self.wait()['state'],'READY'); self.assertEqual(self.calls[0], ['/stub/arecord','-q','-D','plughw:2,0','-t','raw','-f','S16_LE','-c','1','-r','16000','-d','5'])
        self.assertTrue(self.manager.audio(rec['id']).startswith(b'RIFF')); self.manager.discard()
        with self.assertRaises(RadioError): self.manager.audio(rec['id'])
    def test_invalid_and_stale_selections_never_open(self):
        for bad in [dict(SETTINGS,receive_only_confirmed=False),dict(SETTINGS,selection=dict(ITEM,card=True)),dict(SETTINGS,selection=dict(ITEM,connection='stale')),dict(SETTINGS,selection=dict(ITEM,pcm=1)),dict(SETTINGS,duration_seconds=100)]:
            with self.assertRaises(RadioError): self.manager.start(bad)
        self.assertEqual(self.calls,[])
    def test_changed_during_capture(self):
        reports=iter([REPORT,{'interfaces':[]}]); self.manager.inventory=lambda: next(reports)
        self.manager.start(SETTINGS); self.assertEqual(self.wait()['state'],'FAILED')
    def test_generic_not_automatic_serial_pairing(self):
        candidate=dict(REPORT['interfaces'][0],kind='generic_audio_candidate'); self.assertEqual(receive_inputs({'interfaces':[candidate]})[0]['driver'],'digirig')
        self.assertEqual(receive_inputs({'interfaces':[dict(candidate,kind='other_usb')]}),[])
    def test_short_capture_rejected(self):
        class Short(Process):
            def communicate(self, timeout): return b'\0\0',None
        self.manager.popen=lambda *a,**k:Short(); self.manager.start(SETTINGS); self.assertEqual(self.wait()['state'],'FAILED')

class HamAudioApiTests(RadioApiTests):
    def test_external_audio_api(self):
        m=self.server.ham_audio; m.inventory=lambda:REPORT; m.lookup=lambda _: '/stub/arecord'; m.popen=lambda *a,**k:Process()
        with patch('openrf.ham_transceiver.inspect_interfaces',return_value=REPORT):
            code,data,_=self.http('GET','/api/radio/interfaces'); self.assertEqual(code,200); self.assertEqual(json.loads(data)['receive_inputs'],[ITEM])
        path='/api/radio/ham-audio/'
        self.assertEqual(self.http('POST',path+'start',SETTINGS,origin='http://untrusted.test')[0],403)
        self.assertEqual(self.http('POST',path+'start',dict(SETTINGS,receive_only_confirmed=False))[0],400)
        code,data,_=self.http('POST',path+'start',SETTINGS); self.assertEqual(code,202,data)
        ident=json.loads(data)['radio']['id']; deadline=time.monotonic()+2
        while m.status()['running'] and time.monotonic()<deadline: time.sleep(.01)
        code,data,kind=self.http('GET',path+'clip/'+ident+'.wav'); self.assertEqual((code,kind),(200,'audio/wav')); self.assertTrue(data.startswith(b'RIFF'))
        self.assertEqual(self.http('POST',path+'discard',{})[0],200)
        self.assertEqual(self.http('GET',path+'clip/'+ident+'.wav')[0],404)
        self.assertIn(self.http('POST','/api/radio/ptt',{})[0],(400,404,405))
        self.assertEqual(self.http('GET','/static/ham-audio.js')[0],200)
