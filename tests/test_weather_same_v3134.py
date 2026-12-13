"""Synthetic PCM fixtures only; never transmitted or live weather data."""
from array import array
from datetime import datetime, timedelta, timezone
import json
import math
from pathlib import Path
import random
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from unittest.mock import patch

from openrf import automation_notifications as inbox, weather_same as same
from openrf.radio import pcm_to_wav
from openrf.storage import Repository
from openrf.server import create_server

NOW = datetime(2026, 12, 13, 16, 5, tzinfo=timezone.utc)
HEADER = b'ZCZC-WXR-SVR-006005+0030-3471600-KFIX/NWS-'
TEST = HEADER.replace(b'SVR', b'RWT')


def fixture(*headers, noise=0, offset=17):
    rng = random.Random(124)
    data = array('h', [0] * offset)
    for raw in headers:
        bits = [int(bit) for bit in same._bits(b'\xab'*16 + raw)]
        for i, bit in enumerate(bits):
            for j in range(round(i * same.PERIOD), round((i+1) * same.PERIOD)):
                # Continuous phase at exact symbol boundaries (3 or 4 cycles per bit).
                phase = (j-i*same.PERIOD) / same.PERIOD
                data.append(round(10000*math.sin(2*math.pi*(3+bit)*phase) + rng.uniform(-noise,noise)))
        data.extend(array('h', [0]) * (same.RATE + 13))
    return pcm_to_wav(data.tobytes(), same.RATE)


class FakeReceiver:
    def __init__(self, audio, end=NOW, frequency=162.55):
        self.lock = threading.RLock()
        self.record = {'id':'a'*16, 'state':'READY', 'finished_at_utc':end.isoformat(),
                       'settings':{'frequency_mhz':frequency,'mode':'nfm'}}
        self.clip = audio
    def status(self): return {'running':False,'current':self.record}
    def audio(self, ident): return self.clip


class SameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clip = fixture(HEADER, HEADER, HEADER, noise=800)
        cls.one = fixture(HEADER)
        cls.test = fixture(TEST, TEST)
        cls.headers = same.decode(cls.clip, NOW)

    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.repo = Repository(Path(temp.name)/'data.sqlite3')
        self.body = {'id':'a'*16,'counties':['006005'],'confirmed':True}

    def test_decode_three_and_no_duplicate_phases(self):
        self.assertEqual(len(self.headers),1)
        self.assertEqual(self.headers[0]['repeats'],3)
        self.assertEqual(self.headers[0]['event'],'SVR')
        self.assertEqual(same.decode(self.one,NOW)[0]['repeats'],1)
        self.assertEqual(same.decode(pcm_to_wav(bytes(24000),24000),NOW),[])
        self.assertEqual(same.decode(self.test,NOW)[0]['test'],True)

    def test_parse_and_rollover(self):
        h=same.parse_header(HEADER,NOW)
        self.assertTrue(h['active']);self.assertEqual(h['expires_utc'],'2026-12-13T16:30:00+00:00')
        self.assertTrue(same.parse_header(HEADER.replace(b'0030',b'9930'),NOW)['active'])
        self.assertFalse(same.parse_header(HEADER,NOW+timedelta(hours=1))['active'])
        self.assertFalse(same.parse_header(HEADER,NOW-timedelta(hours=1))['active'])
        rollover=HEADER.replace(b'3471600',b'3652350')
        self.assertTrue(same.parse_header(rollover,datetime(2027,1,1,0,5,tzinfo=timezone.utc))['active'])
        for b in (HEADER[:-1],HEADER.replace(b'0030',b'0011'),HEADER.replace(b'3471600',b'0001600'),HEADER.replace(b'3471600',b'3472460'),HEADER.replace(b'WXR',b'BAD')):
            with self.assertRaises(ValueError):same.parse_header(b,NOW)

    def test_counties(self):
        self.assertTrue(same.matches(['106005'],['006005']))
        self.assertTrue(same.matches(['006005'],['106005']))
        self.assertFalse(same.matches(['106005'],['206005']))
        self.assertTrue(same.matches(['006000'],['006005']))
        self.assertTrue(same.matches(['000000'],['006005']))
        self.assertFalse(same.matches(['004005'],['006005']))
        for codes in ([],['6005'],[6005],['006005']*2,['006005']*32,'006005'):
            with self.assertRaises(ValueError):same.counties(codes)

    def analyze(self, clip=None, end=NOW, **changes):
        return same.analyze(self.repo, FakeReceiver(clip or self.clip,end),dict(self.body,**changes),now=NOW)

    def test_notice_and_restart_dedup(self):
        first=self.analyze()['headers'][0]
        self.assertEqual(first['notice'],'recorded')
        note=inbox.listing(self.repo)['notifications'][0]
        self.assertEqual(note['source'],'weather_same');self.assertIn('not an all-clear',note['message'])
        self.repo=Repository(self.repo.path)
        self.assertEqual(self.analyze()['headers'][0]['notice'],'already_recorded')
        self.assertEqual(len(inbox.listing(self.repo)['notifications']),1)

    def test_no_notice_when_ineligible(self):
        for kw in ({'clip':self.one},{'clip':self.test},{'end':NOW-timedelta(minutes=3)},{'counties':['004005']},{'end':NOW+timedelta(seconds=1)}):
            with self.subTest(kw=list(kw)):
                self.assertEqual(self.analyze(**kw)['headers'][0]['notice'],'not_eligible')
        self.assertEqual(inbox.listing(self.repo)['notifications'],[])

    def test_conflicting_headers(self):
        clip=fixture(HEADER, HEADER, HEADER.replace(b'SVR',b'TOR'))
        r=self.analyze(clip=clip)
        self.assertEqual(len(r['headers']),2)
        self.assertTrue(all(h['notice']=='not_eligible' for h in r['headers']))

    def test_full_inbox_retry_and_bounded_lock(self):
        with patch.object(inbox,'LIMIT',0):self.assertEqual(self.analyze()['headers'][0]['notice'],'inbox_full')
        with same.DECODE_LOCK:
            with self.assertRaisesRegex(ValueError,'busy'):self.analyze()
        self.assertEqual(self.analyze()['headers'][0]['notice'],'recorded')

    def test_bad_clip_and_request(self):
        for audio in (b'x',pcm_to_wav(bytes(2400),16000),pcm_to_wav(bytes((same.MAX_FRAMES+1)*2),24000)):
            with self.assertRaises(ValueError):same.decode(audio,NOW)
        for change in ({'confirmed':False},{'id':'b'*16},{'counties':['foo']},{'raw_header':HEADER.decode()}):
            with self.assertRaises(ValueError):self.analyze(**change)
        with self.assertRaises(ValueError):same.analyze(self.repo,FakeReceiver(self.clip,frequency=100),self.body,now=NOW)

    def test_migration_from_trip_notice(self):
        with self.repo._connect() as db:
            db.execute('DROP TABLE automation_notifications')
            db.execute("CREATE TABLE automation_notifications(id INTEGER PRIMARY KEY AUTOINCREMENT,source TEXT CHECK(source IN ('trip_plan')),severity TEXT,title TEXT,message TEXT,rule_id INTEGER,created_at_utc TEXT,acknowledged_at_utc TEXT)")
            db.execute("INSERT INTO automation_notifications VALUES(42,'trip_plan','warning','old','old',NULL,'date',NULL)")
            db.execute("INSERT INTO automation_notifications VALUES(52,'trip_plan','warning','old','old',NULL,'date',NULL)")
            db.execute('DELETE FROM automation_notifications WHERE id=52')
        self.repo=Repository(self.repo.path)
        self.assertEqual(self.analyze()['headers'][0]['notice'],'recorded')
        self.assertEqual([n['id'] for n in inbox.listing(self.repo)['notifications']],[53,42])

    def test_max_header_and_noise(self):
        # All 31 area codes, two complete bursts, a different symbol offset.
        areas=b'-'.join(f'006{i:03d}'.encode() for i in range(1,32))
        raw=HEADER.replace(b'006005',areas)
        decoded=same.decode(fixture(raw,raw,noise=1000,offset=39),NOW)
        self.assertEqual(len(decoded),1)
        self.assertEqual(decoded[0]['repeats'],2)
        self.assertEqual(len(decoded[0]['locations']),31)
        rng=random.Random(99)
        noise=array('h',(rng.randrange(-16000,16001) for _ in range(24000)))
        self.assertEqual(same.decode(pcm_to_wav(noise.tobytes(),24000),NOW),[])

    def test_backup_and_recovery_preserve_notice(self):
        from openrf.local_backup import create
        from openrf.local_recovery import recover, verify, CONFIRMATION
        self.assertEqual(self.analyze()['headers'][0]['notice'],'recorded')
        output=tempfile.TemporaryDirectory();self.addCleanup(output.cleanup)
        archive=Path(output.name)/'backup.zip'
        create(self.repo.path,archive,confirmation='CREATE PRIVATE BACKUP')
        report=verify(archive)
        dest=Path(output.name)/'recovered'
        receipt=recover(archive,dest,confirmation=CONFIRMATION,expected_review=report['review_id'])
        self.assertGreaterEqual(receipt['sqlite_files_checked'],1)
        restored=Repository(dest/'data'/self.repo.path.name)
        self.assertEqual(inbox.listing(restored),inbox.listing(self.repo))
        self.repo=restored
        self.assertEqual(self.analyze()['headers'][0]['notice'],'already_recorded')

    def test_authenticated_http_and_static(self):
        server=create_server(self.repo,port=0)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def call(path,body=None,auth=False,extra=None):
            c=HTTPConnection('127.0.0.1',server.server_port,timeout=8)
            try:
                c.request('POST' if body is not None else 'GET',path,None if body is None else json.dumps(body),{'Content-Type':'application/json',**({'Authorization':'Bearer '+server.admin_token} if auth else {}),**(extra or {})})
                r=c.getresponse();return r.status,r.read()
            finally:c.close()
        try:
            path='/api/weather/same/analyze'
            self.assertEqual(call(path,self.body)[0],401)
            self.assertEqual(call(path,self.body,True,{'Origin':'https://example.org'})[0],403)
            self.assertEqual(call(path+'?x=1',self.body,True)[0],400)
            self.assertEqual(call(path,self.body,True)[0],400)  # no capture
            self.assertEqual(call('/static/weather-same.js',auth=True)[0],200)
            # Stub only decoder input; never attach hardware or claim actual broadcast.
            with patch.object(server.radio_receiver,'status',return_value={'running':False,'current':FakeReceiver(self.clip,datetime.now(timezone.utc)).record}),patch.object(server.radio_receiver,'audio',return_value=self.clip):
                status, raw=call(path,self.body,True)
                self.assertEqual(status,200);self.assertEqual(json.loads(raw)['headers'][0]['repeats'],3)
        finally:server.shutdown();server.server_close();thread.join(timeout=5)
