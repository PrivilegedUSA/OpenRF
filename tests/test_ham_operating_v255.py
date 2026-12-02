import json
import tempfile
import unittest
from pathlib import Path
from openrf import ham_operating as op, chirp_channels
from openrf.storage import Repository
from test_radio_v053 import RadioApiTests

class OperatingTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'local.sqlite'; self.repo=Repository(self.path)
    def test_repeater_arithmetic_and_lock(self):
        for c, expected in [(dict(op.DEFAULT,duplex='-',offset_hz=600000),145920000),
                            (dict(op.DEFAULT,frequency_hz=440000000,duplex='+',offset_hz=5000000),445000000),
                            (dict(op.DEFAULT,duplex='rx_only',offset_hz=600000),None),
                            (dict(op.DEFAULT,duplex='simplex',offset_hz=600000),146520000)]:
            d=op.save_vfo(self.repo,c); self.assertEqual(d['planned_tx_hz'],expected); self.assertFalse(d['transmit_enabled']); self.assertFalse(d['hardware_tuned'])
        d=op.save_vfo(self.repo,dict(op.DEFAULT,frequency_hz=162550000)); self.assertFalse(d['within_reference_us_vhf_uhf_range'])
    def test_durable_vfo_and_memory_update(self):
        c=dict(op.DEFAULT,frequency_hz=146625000,duplex='-',offset_hz=600000,tx_tone='ctcss',tx_ctcss_tenths=1000,rx_tone='dcs',rx_dcs='025',rx_polarity='R')
        op.save_vfo(self.repo,c)
        m=op.save_memory(self.repo,dict(id=None,name='Repeater',config=c,scan=True)); ident=m['id']
        repo=Repository(self.path); d=op.status(repo)
        self.assertEqual(d['vfo']['config'],c); self.assertEqual(d['memories'][0]['config'],c)
        op.save_memory(repo,dict(id=ident,name='Edited',config=c,scan=False)); d=op.status(repo)
        self.assertFalse(d['memories'][0]['scan']); self.assertEqual(d['memories'][0]['name'],'Edited')
        self.assertTrue(op.delete(repo,ident)); self.assertFalse(op.delete(repo,ident)); self.assertEqual(op.status(repo)['memories'],[])
    def test_invalid_config_does_not_mutate(self):
        for bad in [dict(frequency_hz=True),dict(frequency_hz=146520000.0),dict(step_hz=12345),dict(duplex='-',offset_hz=0),dict(tx_dcs='089'),dict(tx_polarity='bad'),dict(rx_ctcss_tenths=99999),dict(squelch=9),dict(transmit_enabled=True),dict(frequency_hz=24000000,duplex='-',offset_hz=1)]:
            with self.subTest(bad=bad),self.assertRaises(ValueError): op.save_vfo(self.repo,dict(op.DEFAULT,**bad))
        self.assertEqual(op.status(self.repo)['vfo']['config'],op.DEFAULT)
        for data in [dict(id=True,name='X',config=op.DEFAULT,scan=True),dict(id=None,name='',config=op.DEFAULT,scan=True),dict(id=None,name='X',config=op.DEFAULT,scan=1),dict(id=999,name='X',config=op.DEFAULT,scan=True)]:
            with self.assertRaises(ValueError):op.save_memory(self.repo,data)
    def test_chirp_preserved(self):
        chirp_channels.import_csv(self.repo,'Original','UV-5R','Location,Name,Frequency\n1,CH1,146.520\n')
        before=chirp_channels.profiles(self.repo)
        op.save_vfo(self.repo,dict(op.DEFAULT,duplex='rx_only'))
        op.save_memory(self.repo,dict(id=None,name='Another',config=op.DEFAULT,scan=True))
        self.assertEqual(chirp_channels.profiles(Repository(self.path)),before)

class OperatingApiTests(RadioApiTests):
    def test_operating_api(self):
        base='/api/radio/operating'; c=dict(op.DEFAULT,duplex='-',offset_hz=600000)
        self.assertEqual(self.http('GET',base)[0],200)
        self.assertEqual(self.http('POST',base+'/vfo',c,origin='http://untrusted.test')[0],403)
        self.assertEqual(self.http('POST',base+'/vfo',dict(c,squelch=99))[0],400)
        code,raw,_=self.http('POST',base+'/vfo',c); self.assertEqual(code,200,raw); self.assertFalse(json.loads(raw)['transmit_enabled'])
        code,raw,_=self.http('POST',base+'/memories',dict(id=None,name='Test',config=c,scan=True)); self.assertEqual(code,200,raw)
        ident=json.loads(raw)['id']; self.assertEqual(self.http('DELETE',base+'/memories/'+str(ident),origin='http://untrusted.test')[0],403)
        self.assertEqual(self.http('DELETE',base+'/memories/'+str(ident))[0],200)
        self.assertEqual(json.loads(self.http('GET',base)[1])['memories'],[])
        self.assertEqual(self.http('GET','/static/ham-operating.js')[0],200)
        self.assertFalse(self.server.radio_receiver.status()['running'])
        self.assertFalse(self.server.ham_live.status()['running'])
        self.assertIn(self.http('POST','/api/radio/ptt',{})[0],(400,404,405))
