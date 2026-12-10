"""Local drafts are durable, bounded, and never claim delivery."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor

from openrf.request_errors import RequestValidationError
from openrf.satellite_queue import LIMIT, change, listing
from openrf.satellite_text import PROFILE
from openrf.server import create_server
from openrf.storage import Repository


def queue(text='test draft'):
    return {'action':'queue','profile':PROFILE,'text':text,'local_only_confirmed':True}


def action(name, ident):
    return {'action':name,'id':ident,'local_only_confirmed':True}


class SatelliteQueueTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(); self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/'db'
        self.repo = Repository(self.path)

    def test_restart_and_cancel_delete(self):
        self.assertEqual(listing(self.repo)['messages'], [])
        row = change(self.repo, queue('é'*170))['messages'][0]
        self.assertEqual(row['payload_bytes'], 340)
        self.assertEqual(row['state'], 'queued_not_sent')
        self.assertFalse(row['delivery_verified'])
        reopened = Repository(self.path)
        self.assertEqual(listing(reopened)['messages'], [row])
        with self.assertRaises(RequestValidationError): change(reopened, action('delete', row['id']))
        canceled = change(reopened, action('cancel', row['id']))['messages'][0]
        self.assertEqual(canceled['state'], 'canceled_not_sent')
        self.assertEqual(change(reopened, action('cancel', row['id']))['messages'], [canceled])
        self.assertEqual(listing(Repository(self.path))['messages'], [canceled])
        self.assertEqual(change(reopened, action('delete', row['id']))['messages'], [])
        self.assertGreater(change(reopened, queue())['messages'][0]['id'], row['id'])

    def test_reject_bad_requests_and_forged_delivery(self):
        for bad in (None, {}, queue('é'*171), queue(''), queue('\x00'),
                    {**queue(),'local_only_confirmed':1}, {**queue(),'profile':'unknown'},
                    {**queue(),'state':'delivered'}, {**queue(),'recipient':'unknown'},
                    action('send',1), action('cancel',True), action('cancel',2**63),
                    action('cancel',1), action([],1)):
            with self.subTest(bad=str(bad)[:100]), self.assertRaises(RequestValidationError): change(self.repo,bad)
        self.assertEqual(listing(self.repo)['messages'], [])

    def test_capacity_concurrent_writers_no_eviction(self):
        for i in range(LIMIT-1): change(self.repo, queue(str(i)))
        other = Repository(self.path)
        def attempt(repo):
            try: change(repo,queue('last')); return True
            except RequestValidationError: return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(attempt,(self.repo,other))),[False,True])
        rows = listing(other)['messages']; self.assertEqual(len(rows),LIMIT)
        self.assertEqual(rows[-1]['text'],'0')
        with self.assertRaises(RequestValidationError): change(other,queue())
        change(other,action('cancel',rows[-1]['id'])); change(other,action('delete',rows[-1]['id']))
        self.assertEqual(len(change(other,queue())['messages']),LIMIT)

    def test_additive_schema_preserves_existing_table(self):
        with self.repo._connect() as db:
            db.execute('DROP TABLE satellite_outbox')
            db.execute('CREATE TABLE legacy_marker (value TEXT)')
            db.execute("INSERT INTO legacy_marker VALUES ('preserve')")
        reopened=Repository(self.path)
        with reopened._connect() as db:
            self.assertEqual(db.execute('SELECT value FROM legacy_marker').fetchone()[0],'preserve')
        self.assertEqual(listing(reopened)['messages'],[])

    def test_private_http_no_store_and_no_delivery(self):
        server=create_server(self.repo,port=0,require_auth=True)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def req(method='GET',body=None,auth=True,cross=False,query=''):
            c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            h={'Content-Type':'application/json'}
            if auth:h['Authorization']='Bearer '+server.admin_token
            if cross:h['Sec-Fetch-Site']='cross-site'
            try:
                c.request(method,'/api/satellite/outbox'+query,json.dumps(body) if body is not None else None,h)
                r=c.getresponse();raw=r.read();return r.status,r.getheader('Cache-Control'),json.loads(raw) if r.status==200 else None
            finally:c.close()
        try:
            self.assertEqual(req(auth=False)[0],401)
            self.assertEqual(req('POST',queue(),auth=False)[0],401)
            self.assertEqual(req('POST',queue(),cross=True)[0],403)
            self.assertEqual(req('POST',queue(),query='?send=1')[0],400)
            self.assertEqual(req(query='?send=1')[0],400)
            self.assertEqual(req()[2]['messages'],[])
            status,cache,report=req('POST',queue())
            self.assertEqual((status,cache),(200,'no-store'))
            for flag in ('live','performs_transmission','contacts_provider','delivery_verified','encrypted'):
                self.assertIs(report[flag],False)
            self.assertEqual(req()[2],report)
            self.assertEqual(req('POST',{**queue(),'delivery_verified':True})[0],400)
        finally:server.shutdown();server.server_close();thread.join(5)
