import json
import tempfile
import unittest
from pathlib import Path
from openrf import ham_aprs_plan as plan
from openrf.storage import Repository
from test_radio_v053 import RadioApiTests

class DraftTests(unittest.TestCase):
    def test_persistence_and_clear(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'private.sqlite'; repo=Repository(path)
            self.assertEqual(plan.status(repo)['plan'],plan.DEFAULT)
            draft=dict(callsign=' n0call-1 ',recipient='test',message='Synthetic draft',position_comment='Station test')
            saved=plan.save(repo,draft)
            self.assertEqual(saved['plan']['callsign'],'N0CALL-1'); self.assertFalse(saved['transmit_enabled'])
            self.assertEqual(plan.status(Repository(path)),saved)
            self.assertEqual(saved['position_mode'],'MANUAL_ONLY_DISABLED')
            self.assertEqual(plan.clear(repo,{})['plan'],plan.DEFAULT)
            self.assertIsNone(plan.status(Repository(path))['saved_utc'])
    def test_validation(self):
        for bad in ({'callsign':'N0CALL-16'},{'recipient':'a b'},{'message':'x'*68},{'message':'bad{1'},{'message':'é'},{'message':'a\nb'},{'position_comment':'~'},{'position_comment':True},{'lat':39},{'enabled':True}):
            with self.subTest(bad=bad),self.assertRaises(ValueError): plan.normalize(dict(plan.DEFAULT,**bad))
        self.assertEqual(plan.normalize(dict(plan.DEFAULT,message='x'*67))['message'],'x'*67)

class DraftApiTests(RadioApiTests):
    def test_draft_api_no_transmit(self):
        b='/api/radio/aprs'; draft=dict(plan.DEFAULT,callsign='N0CALL',recipient='TEST',message='Test')
        self.assertEqual(self.http('GET',b+'/plan')[0],200)
        self.assertEqual(self.http('POST',b+'/plan',draft,origin='http://untrusted.test')[0],403)
        self.assertEqual(self.http('POST',b+'/plan',dict(draft,send=True))[0],400)
        status,raw,_=self.http('POST',b+'/plan',draft);self.assertEqual(status,200,raw)
        self.assertFalse(json.loads(raw)['transmit_enabled']);self.assertEqual(json.loads(self.http('GET',b+'/plan')[1])['plan'],draft)
        for action in ('send','beacon','ack','ptt'):
            self.assertEqual(self.http('POST',b+'/'+action,{})[0],400)
        self.assertFalse(self.server.ham_aprs.status()['running'])
        self.assertEqual(self.http('POST',b+'/plan-clear',{'extra':1})[0],400)
        self.assertEqual(self.http('POST',b+'/plan-clear',{})[0],200)
        self.assertEqual(json.loads(self.http('GET',b+'/plan')[1])['plan'],plan.DEFAULT)
