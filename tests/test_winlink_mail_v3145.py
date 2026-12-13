import json
import tempfile
import unittest
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from unittest.mock import patch
from openrf import winlink_mail as mail
from openrf.storage import Repository
from openrf.server import create_server


class MailTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/'local.sqlite3'; self.repo = Repository(self.path)
        self.body = dict(action='create', confirmed=True, address='TEST', subject='Fixture', message='Synthetic only\nSecond line', gateway='AX.25 planned')

    def change(self, **kw):
        return mail.change(self.repo, kw)

    def action(self, item, action):
        return self.change(action=action, confirmed=True, id=item['id'], revision=item['revision'])

    def test_lifecycle_restart(self):
        item = self.change(**self.body)['items'][0]
        self.assertEqual(item['state'], 'draft')
        updated = self.change(**dict(self.body, action='update', id=item['id'],revision=1,subject='Edited'))['items'][0]
        with self.assertRaises(ValueError): self.action(item,'queue')
        queued = self.action(updated,'queue')['items'][0]
        self.assertEqual(queued['state'],'queued_not_sent')
        draft = self.action(queued,'unqueue')['items'][0]
        queued = self.action(draft,'queue')['items'][0]
        result = self.action(queued,'handoff'); handed=result['items'][0]
        self.assertEqual(handed['state'],'handed_off_unverified'); self.assertFalse(result['delivery_verified']); self.assertFalse(result['transmission_enabled'])
        self.repo = Repository(self.path)
        self.assertEqual(mail.listing(self.repo)['items'],[handed])
        with self.assertRaises(ValueError): self.action(handed,'queue')
        self.assertEqual(self.action(handed,'delete')['items'],[])

    def test_incoming_cannot_queue(self):
        item = self.change(**dict(self.body,action='record_incoming'))['items'][0]
        self.assertEqual(item['state'],'received_operator_reported')
        for action in ['queue','handoff','unqueue']:
            with self.subTest(action=action), self.assertRaises(ValueError): self.action(item,action)

    def test_invalid_and_capacity(self):
        for bad in [{'confirmed':1},{'address':'a\nb'},{'subject':'\x00'},{'message':'é'*4001},{'message':' '},{'message':'\ud800'},{'gateway':None},{'extra':1},{'action':'send'}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError): self.change(**dict(self.body,**bad))
        with patch.object(mail,'LIMIT',1):
            self.change(**self.body)
            with self.assertRaises(ValueError): self.change(**self.body)

    def test_path_detection_only(self):
        with patch.object(mail.shutil,'which',return_value='/fixture/pat') as which:
            result=mail.listing(self.repo)
            self.assertTrue(result['pat_executable_found']);self.assertFalse(result['gateway_verified']);which.assert_called_once_with('pat')
        with patch.object(mail.shutil,'which',return_value=None):
            self.assertFalse(mail.listing(self.repo)['pat_executable_found'])

    def test_backup_recovery(self):
        from openrf.local_backup import create
        from openrf.local_recovery import CONFIRMATION, recover, verify
        base=Path(self.temp.name); source=base/'source'; source.mkdir()
        self.repo=Repository(source/'main.sqlite3')
        item=self.change(**self.body)['items'][0]
        expected=self.action(item,'queue')['items']
        archive=base/'backup.zip'; target=base/'recovered'
        create(self.repo.path,archive,('records',),confirmation='CREATE PRIVATE BACKUP')
        recover(archive,target,confirmation=CONFIRMATION,expected_review=verify(archive)['review_id'])
        self.assertEqual(mail.listing(Repository(target/'data/main.sqlite3'))['items'],expected)
        self.assertEqual(mail.listing(self.repo)['items'],expected)

    def test_http_private(self):
        server=create_server(self.repo,port=0);worker=Thread(target=server.serve_forever,daemon=True);worker.start()
        try:
            def req(method,path,body=None,auth=False):
                conn=HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                headers={'Content-Type':'application/json'}
                if auth:headers['Authorization']='Bearer '+server.admin_token
                try:
                    conn.request(method,path,body=None if body is None else json.dumps(body),headers=headers)
                    response=conn.getresponse(); raw=response.read(); return response.status,json.loads(raw) if response.status==200 else raw
                finally:conn.close()
            path='/api/radio/winlink'
            self.assertEqual(req('GET',path)[0],401)
            self.assertEqual(req('POST',path,self.body)[0],401)
            self.assertEqual(req('GET',path+'?x=1',auth=True)[0],400)
            self.assertEqual(req('POST',path,self.body,True)[0],200)
            self.assertEqual(req('GET',path,auth=True)[1]['items'][0]['subject'],'Fixture')
        finally:server.shutdown();server.server_close();worker.join(5)
