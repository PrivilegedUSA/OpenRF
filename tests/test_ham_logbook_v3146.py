import json
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from openrf import ham_logbook as log
from openrf.storage import Repository
from openrf.server import create_server


class HamLogTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/'main.sqlite3';self.repo=Repository(self.path)
        self.qso=dict(call='TEST1',date='20261213',time='0345',freq='146.52',mode='FM',rst_sent='59',rst_rcvd='57',comment='Fixture')

    def add(self,kind='qso',content=None):
        return log.change(self.repo,dict(action='create',confirmed=True,kind=kind,content=self.qso if content is None else content))['items'][0]

    def test_lifecycle(self):
        i=self.add();self.repo=Repository(self.path)
        self.assertEqual(log.listing(self.repo)['items'][0],i)
        body=dict(action='update',confirmed=True,id=i['id'],revision=i['revision'],kind='qso',content=dict(self.qso,comment='Changed'))
        self.assertEqual(log.change(self.repo,body)['items'][0]['revision'],2)
        with self.assertRaises(ValueError):log.change(self.repo,body)
        self.assertEqual(log.change(self.repo,dict(action='delete',confirmed=True,id=i['id'],revision=2))['items'],[])

    def test_roundtrip(self):
        self.add(); data=log.listing(self.repo)['adif'];self.assertEqual(log.parse_adif(data),[self.qso])
        self.assertEqual(len(log.change(self.repo,dict(action='import',confirmed=True,adif=data))['items']),2)
        self.assertEqual(log.parse_adif(data.split('<EOH>')[1]),[self.qso])

    def test_bad_import_atomic(self):
        self.add(); data=log.listing(self.repo)['adif']; old=log.listing(self.repo)
        for bad in [data+'<CALL:4>ABC',data.replace('<EOR>','<BAND:2>2m <EOR>'),data.replace('<EOR>','<CALL:1>X <EOR>'),data.replace('<EOR>','<EOH>'),data.replace('20261213','20260230'),data.replace('0345','0360'),data.replace('146.52','-46.52'),data+'☀']:
            with self.subTest(bad=bad),self.assertRaises(ValueError):log.change(self.repo,dict(action='import',confirmed=True,adif=bad))
            self.assertEqual(log.listing(self.repo),old)

    def test_validation_and_other_kinds(self):
        for bad in [dict(time='2400'),dict(date='20261301'),dict(freq='NaN'),dict(call='foo bar'),dict(comment='é'),dict(comment='<EOR>')]:
            with self.subTest(bad=bad),self.assertRaises(ValueError): self.add(content=dict(self.qso,**bad))
        net={k:self.qso[k] for k in ('call','date','time','freq','mode','comment')};net.update(net='Exercise',status='checked_in')
        self.add('net',net)
        msg={k:'' for k in log.FIELDS['message']};msg.update(incident='Exercise',to='Control',sender='Station',subject='Test',date='20261213',time='0345',message='Literal <b>\nLine two')
        self.add('message',msg);self.assertEqual(len(log.listing(self.repo)['items']),2);self.assertNotIn('<EOR>',log.listing(self.repo)['adif'])
        with self.assertRaises(ValueError):log.change(self.repo,dict(action='create',confirmed=1,kind='qso',content=self.qso))

    def test_backup_recovery(self):
        from openrf.local_backup import create
        from openrf.local_recovery import CONFIRMATION,recover,verify
        base=self.path.parent;source=base/'source';source.mkdir();self.repo=Repository(source/'main.sqlite3')
        self.add();expected=log.listing(self.repo);archive=base/'backup.zip';target=base/'recovered'
        create(self.repo.path,archive,('records',),confirmation='CREATE PRIVATE BACKUP')
        recover(archive,target,confirmation=CONFIRMATION,expected_review=verify(archive)['review_id'])
        self.assertEqual(log.listing(Repository(target/'data/main.sqlite3')),expected)
        self.assertEqual(log.listing(self.repo),expected)

    def test_http(self):
        server=create_server(self.repo,port=0);worker=Thread(target=server.serve_forever,daemon=True);worker.start()
        try:
            def req(method,path,body=None,auth=False):
                c=HTTPConnection('127.0.0.1',server.server_port,timeout=10);h={'Content-Type':'application/json'}
                if auth:h['Authorization']='Bearer '+server.admin_token
                try:
                    c.request(method,path,body=None if body is None else json.dumps(body),headers=h);r=c.getresponse();raw=r.read();return r.status,json.loads(raw) if r.status==200 else raw
                finally:c.close()
            path='/api/radio/ham-logbook';body=dict(action='create',confirmed=True,kind='qso',content=self.qso)
            self.assertEqual(req('GET',path)[0],401);self.assertEqual(req('POST',path,body)[0],401)
            self.assertEqual(req('GET',path+'?x=1',auth=True)[0],400);self.assertEqual(req('POST',path,body,True)[0],200)
            self.assertEqual(req('GET',path,auth=True)[1]['items'][0]['content'],self.qso)
        finally:server.shutdown();server.server_close();worker.join(5)
