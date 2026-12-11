import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from openrf.storage import Repository
from openrf.animal_tracking import profiles
from openrf.request_errors import RequestValidationError
from openrf.server import create_server


class AnimalProfilesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'db'
        self.repo = Repository(self.path)
        self.body = dict(action='create', confirm=True, name='Dog', species='Dog', notes='', receiver_scope='Ranch', collar_id='!ABCDEF12')

    def create(self, **kw):
        return profiles.change(self.repo, dict(self.body, **kw))['profiles'][0]

    def update(self, row, **kw):
        return profiles.change(self.repo, dict(self.body, action='update', id=row['id'], revision=row['revision'], **kw))['profiles'][0]

    def test_lifecycle(self):
        self.assertEqual(profiles.listing(self.repo)['profiles'], [])
        a = self.create()
        self.assertEqual(a['receiver_scope'], 'ranch')
        self.assertEqual(a['collar_id'], '!abcdef12')
        self.assertEqual(profiles.listing(Repository(self.path))['profiles'][0], a)
        b = self.update(a, name='Renamed')
        self.assertEqual(b['assignment_id'], a['assignment_id'])
        with self.assertRaises(RequestValidationError): self.update(a)
        c = self.update(b, receiver_scope='', collar_id='')
        self.assertIsNone(c['assignment_id'])
        d = self.update(c)
        self.assertNotEqual(d['assignment_id'], a['assignment_id'])
        with self.repo._connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM animal_collar_assignments WHERE retired_at_utc IS NOT NULL').fetchone()[0], 1)
        self.assertEqual(profiles.change(self.repo, dict(action='delete', confirm=True, id=d['id'], revision=d['revision']))['profiles'], [])
        with self.repo._connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM animal_collar_assignments').fetchone()[0], 0)

    def test_conflicts_and_rollback(self):
        a = self.create()
        with self.assertRaises(RequestValidationError): self.create(receiver_scope='ranch', collar_id='!abcdef12')
        b = self.create(receiver_scope='Other')
        with self.assertRaises(RequestValidationError): self.update(b, name='Must roll back')
        self.assertEqual(profiles.listing(self.repo)['profiles'], [b, a])
        self.assertFalse(profiles.listing(self.repo)['tracking_available'])

    def test_validation(self):
        for bad in [dict(confirm=1), dict(name=' '), dict(notes='\x00'), dict(species=[]), dict(receiver_scope=''), dict(receiver_scope='a/b'), dict(collar_id=''), dict(collar_id='!ffffffff'), dict(collar_id='!00000000'), dict(collar_id='!abcd'), dict(lat=1), dict(notes='x'*501)]:
            with self.subTest(bad=bad), self.assertRaises(RequestValidationError): self.create(**bad)
        self.assertEqual(profiles.listing(self.repo)['profiles'], [])
        for _ in range(profiles.LIMIT): self.create(receiver_scope='', collar_id='')
        with self.assertRaises(RequestValidationError): self.create(receiver_scope='', collar_id='')

    def test_http(self):
        server = create_server(self.repo, port=0, require_auth=True)
        worker = threading.Thread(target=server.serve_forever, daemon=True); worker.start()
        def req(method, body=None, auth=True, cross=False, query=''):
            c = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
            h = {'Content-Type':'application/json'}
            if auth: h['Authorization'] = 'Bearer '+server.admin_token
            if cross: h['Sec-Fetch-Site'] = 'cross-site'
            try:
                c.request(method, '/api/animals/profiles'+query, json.dumps(body) if body is not None else None, h)
                r = c.getresponse(); r.read(); return r.status
            finally: c.close()
        try:
            self.assertEqual(req('GET', auth=False), 401)
            self.assertEqual(req('POST', self.body, cross=True), 403)
            self.assertEqual(req('GET', query='?x=1'), 400)
            self.assertEqual(req('POST', self.body), 200)
            self.assertEqual(req('GET'), 200)
        finally: server.shutdown(); server.server_close(); worker.join(5)
