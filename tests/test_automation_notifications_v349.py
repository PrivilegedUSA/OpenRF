"""Private in-app delivery, explicit simulation and acknowledgement."""
import json
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from openrf import automation as rules, automation_notifications as inbox
from openrf.server import create_server
from openrf.storage import Repository


class InboxTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'db.sqlite'
        self.repo = Repository(self.path)
        self.notice = dict(action='create_notice', confirmed=True, title='Local reminder', message='Check equipment', severity='warning')

    def test_persist_ack_delete(self):
        result = inbox.change(self.repo, self.notice)
        row = result['notifications'][0]
        self.assertEqual(result['unacknowledged'], 1)
        self.assertEqual(row['source'], 'operator')
        self.repo = Repository(self.path)
        self.assertEqual(inbox.listing(self.repo), result)
        with self.assertRaises(ValueError):
            inbox.change(self.repo, dict(action='delete',confirmed=True,id=row['id']))
        body = dict(action='acknowledge',confirmed=True,id=row['id'])
        ack = inbox.change(self.repo, body)
        self.assertEqual(ack['unacknowledged'], 0)
        self.assertEqual(ack, inbox.change(self.repo, body))
        self.assertEqual(inbox.change(self.repo, dict(body,action='delete'))['notifications'], [])
        self.assertGreater(inbox.change(self.repo,self.notice)['notifications'][0]['id'],row['id'])

    def test_preview_never_delivers_and_test_is_labeled(self):
        rule = rules.change(self.repo, dict(action='create',confirmed=True,name='Power',event_type='device.battery_low',message='Check battery',threshold_percent=20))['rules'][0]
        rules.change(self.repo, dict(action='set_enabled',confirmed=True,id=rule['id'],enabled=True))
        before = rules.listing(self.repo)
        self.assertEqual(len(rules.preview(self.repo,'device.battery_low',10)['matches']),1)
        self.assertEqual(inbox.listing(self.repo)['notifications'],[])
        row = inbox.change(self.repo,dict(action='test_rule',confirmed=True,id=rule['id'],severity='critical'))['notifications'][0]
        self.assertEqual((row['source'],row['title'],row['message'],row['rule_id']),('rule_test','Power','Check battery',rule['id']))
        self.assertEqual(rules.listing(self.repo),before)
        rules.change(self.repo,dict(action='delete',confirmed=True,id=rule['id']))
        self.assertEqual(inbox.listing(self.repo)['notifications'],[row])
        with self.assertRaises(ValueError):
            inbox.change(self.repo,dict(action='test_rule',confirmed=True,id=rule['id'],severity='info'))

    def test_bounds_and_strict_contract(self):
        for bad in ({'confirmed':1},{'title':' '},{'message':'x'*241},{'severity':[]},{'severity':'urgent'},{'source':'live'},{'rule_id':7},{'message':'bad\ntext'}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                inbox.change(self.repo,{**self.notice,**bad})
        with patch.object(inbox,'LIMIT',1):
            saved = inbox.change(self.repo,self.notice)
            with self.assertRaises(ValueError): inbox.change(self.repo,self.notice)
            self.assertEqual(inbox.listing(self.repo),saved)
        for ident in (True,0,999):
            with self.assertRaises(ValueError): inbox.change(self.repo,dict(action='acknowledge',confirmed=True,id=ident))

    def test_additive_upgrade(self):
        rules.change(self.repo,dict(action='create',confirmed=True,name='Old rule',event_type='weather.alert',message='Check forecast'))
        before=rules.listing(self.repo)
        with self.repo._connect() as db: db.execute('DROP TABLE automation_notifications')
        self.repo=Repository(self.path)
        self.assertEqual(rules.listing(self.repo),before)
        self.assertEqual(inbox.listing(self.repo)['notifications'],[])

    def test_private_http(self):
        server=create_server(self.repo,port=0)
        thread=Thread(target=server.serve_forever,daemon=True);thread.start()
        def call(method,body=None,auth=False,extra=None,suffix=''):
            c=HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                c.request(method,'/api/automation/notifications'+suffix,None if body is None else json.dumps(body),{'Content-Type':'application/json',**({'Authorization':'Bearer '+server.admin_token} if auth else {}),**(extra or {})})
                r=c.getresponse();return r.status,r.read()
            finally: c.close()
        try:
            self.assertEqual(call('GET')[0],401)
            self.assertEqual(call('POST',self.notice)[0],401)
            self.assertEqual(call('POST',self.notice,True,{'Origin':'https://example.org'})[0],403)
            self.assertEqual(call('GET',auth=True,suffix='?x=1')[0],400)
            self.assertEqual(call('POST',[],True)[0],400)
            self.assertEqual(call('POST',self.notice,True)[0],200)
            status,raw=call('GET',auth=True)
            self.assertEqual(status,200)
            self.assertEqual(json.loads(raw)['unacknowledged'],1)
        finally:
            server.shutdown();server.server_close();thread.join(timeout=5)
