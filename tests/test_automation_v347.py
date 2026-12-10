"""Local automation definitions: persistence, bounds, preview and private API."""
import json
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from openrf import automation as a
from openrf.server import create_server
from openrf.storage import Repository


class AutomationTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'db.sqlite'
        self.repo = Repository(self.path)
        self.body = {'action':'create','confirmed':True,'name':'Battery warning',
                     'event_type':'device.battery_low','message':'Check power'}

    def create(self, **updates):
        return a.change(self.repo, {**self.body, **updates})['rules'][0]

    def test_persistent_disabled_default_and_preview(self):
        rule = self.create()
        self.assertFalse(rule['enabled'])
        self.assertEqual(a.preview(self.repo, rule['event_type'])['matches'], [])
        a.change(self.repo, {'action':'set_enabled','confirmed':True,'id':rule['id'],'enabled':True})
        reopened = Repository(self.path)
        self.assertTrue(a.listing(reopened)['rules'][0]['enabled'])
        self.create(event_type='weather.alert')
        before = a.listing(self.repo)
        result = a.preview(self.repo, rule['event_type'])
        self.assertEqual(result['event']['evidence'], 'SIMULATED')
        self.assertEqual(result['actions_executed'], 0)
        self.assertEqual([r['id'] for r in result['matches']], [rule['id']])
        self.assertEqual(before, a.listing(self.repo))
        a.change(self.repo, {'action':'delete','confirmed':True,'id':rule['id']})
        self.assertEqual(a.preview(self.repo, rule['event_type'])['matches'], [])
        self.assertGreater(self.create()['id'], rule['id'])

    def test_validation_and_limit(self):
        for bad in [{'confirmed':1}, {'name':' '}, {'name':'x'*81}, {'message':'x'*241},
                    {'message':'bad\ntext'}, {'event_type':'exec.command'}, {'event_type':[]}, {'enabled':True}, {'script':'echo hi'}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError): self.create(**bad)
        self.assertEqual(a.listing(self.repo)['rules'], [])
        rule = self.create()
        for body in [{'action':'set_enabled','confirmed':True,'id':rule['id'],'enabled':1},
                     {'action':'delete','confirmed':True,'id':True},
                     {'action':'delete','confirmed':False,'id':rule['id']},
                     {'action':'delete','confirmed':True,'id':999},
                     {'action':'preview','event_type':'weather.alert','message':'injected'}]:
            with self.assertRaises(ValueError): a.change(self.repo, body)
        with patch.object(a, 'LIMIT', 1):
            with self.assertRaises(ValueError): self.create()
        self.assertEqual(a.listing(self.repo)['rules'], [rule])

    def test_existing_data_and_additive_table(self):
        with self.repo._connect() as db:
            db.execute("INSERT INTO sessions(name, started_at) VALUES('prior','2026-01-01')")
            db.execute('DROP TABLE automation_rules')
        self.repo = Repository(self.path)
        self.assertEqual(a.listing(self.repo)['rules'], [])
        self.create()
        with self.repo._connect() as db:
            self.assertEqual(db.execute('SELECT name FROM sessions').fetchone()[0], 'prior')

    def test_private_http(self):
        server = create_server(self.repo, port=0)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        def call(method, body=None, auth=False, extra=None, suffix=''):
            c = HTTPConnection('127.0.0.1', server.server_port, timeout=5)
            try:
                c.request(method, '/api/automation/rules'+suffix, None if body is None else json.dumps(body),
                          {'Content-Type':'application/json', **({'Authorization':'Bearer '+server.admin_token} if auth else {}), **(extra or {})})
                r = c.getresponse(); return r.status, r.read()
            finally: c.close()
        try:
            self.assertEqual(call('GET')[0],401)
            self.assertEqual(call('POST',self.body)[0],401)
            self.assertEqual(call('POST',self.body,True,{'Origin':'https://example.org'})[0],403)
            self.assertEqual(call('POST',[],True)[0],400)
            self.assertEqual(call('POST',dict(self.body,confirmed=False),True)[0],400)
            self.assertEqual(call('GET',auth=True,suffix='?x=1')[0],400)
            self.assertEqual(call('POST',self.body,True)[0],200)
            status, raw = call('GET',auth=True)
            self.assertEqual(status,200)
            self.assertEqual(len(json.loads(raw)['rules']),1)
            status, raw = call('POST',{'action':'preview','event_type':'device.battery_low'},True)
            self.assertEqual(status,200)
            self.assertEqual(json.loads(raw)['actions_executed'],0)
        finally:
            server.shutdown(); thread.join(5); server.server_close()
