"""Local review is an explicit separate operation, not forwarding."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from openrf.request_errors import RequestValidationError
from openrf.satellite_gateway import candidates, validate_request
from openrf.satellite_queue import listing, change
from openrf.satellite_text import PROFILE
from openrf.server import create_server
from openrf.storage import Repository


def row(**updates):
    return {'direction':'IN', 'status':'RECEIVED_VALID_SIGNATURE', 'destination':'a'*32,
            'utc':'2026-01-01T00:00:00+00:00', 'text':'Test message', **updates}


class GatewayTests(unittest.TestCase):
    def test_review_contract_and_filter(self):
        report=candidates({'messages':[row(direction='OUT'), row(status='DELIVERED_LXMF'),
            row(attachment={'id':'x'}), row(text='é'*171), row(text='\x00'), row(text=' '),
            row(destination='bad'), row(utc='bad'), row(utc='2026-01-01'), None,
            row(text='é'*170, id=42, worker_id='private', destination='B'*32)]})
        self.assertEqual(report['messages'],[{'sender':'b'*32,'received_at':'2026-01-01T00:00:00+00:00','text':'é'*170,'payload_bytes':340}])
        for key in ('live_forwarding','queues_messages','contacts_provider','performs_transmission','delivery_verified','pocket_identity_verified'):
            self.assertIs(report[key],False)
        for bad in (None,{}, {'review_confirmed':1},{'review_confirmed':True,'send':True}):
            with self.assertRaises(RequestValidationError): validate_request(bad)
        for bad in (None,{}, {'messages':None}):
            with self.assertRaises(RequestValidationError): candidates(bad)
        validate_request({'review_confirmed':True})

    def test_bounded_newest_and_offset_order(self):
        rows=[row(text=str(i),utc=f'2026-01-01T00:00:{i:02d}Z') for i in range(30)]
        rows.append(row(text='older offset',utc='2026-01-01T01:00:00+02:00'))
        report=candidates({'messages':rows})
        self.assertEqual([r['text'] for r in report['messages']],[str(i) for i in range(29,9,-1)])
        self.assertEqual(candidates({'messages':[]})['messages'],[])

    def test_real_opt_in_history_with_stopped_manager(self):
        from openrf.reticulum_lan import ReticulumManager
        with tempfile.TemporaryDirectory() as root:
            manager=ReticulumManager(Path(root)/'reticulum')
            try:
                self.assertEqual(candidates(manager.messages())['messages'],[])
                manager.set_history({'enabled':True})
                self.assertEqual(manager._store.save_events('b'*32,[row(event_id=1)]),1)
                self.assertEqual(candidates(manager.messages())['messages'][0]['text'],'Test message')
                self.assertEqual(manager.history_status()['saved_count'],1)
                manager.set_history({'enabled':False})
                self.assertEqual(candidates(manager.messages())['messages'],[])
            finally:manager.close()

    def test_http_private_review_and_separate_queue(self):
        with tempfile.TemporaryDirectory() as root:
            repo=Repository(Path(root)/'db')
            server=create_server(repo,port=0,require_auth=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            def req(body,auth=True,cross=False,query=''):
                c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                headers={'Content-Type':'application/json'}
                if auth:headers['Authorization']='Bearer '+server.admin_token
                if cross:headers['Sec-Fetch-Site']='cross-site'
                try:
                    c.request('POST','/api/satellite/gateway-review'+query,json.dumps(body),headers)
                    r=c.getresponse();raw=r.read();return r.status,r.getheader('Cache-Control'),json.loads(raw) if r.status==200 else None
                finally:c.close()
            try:
                body={'review_confirmed':True}
                with patch.object(server.reticulum_manager,'messages',return_value={'messages':[row()]}) as inbox:
                    self.assertEqual(req(body,auth=False)[0],401)
                    self.assertEqual(req(body,cross=True)[0],403)
                    self.assertEqual(req(body,query='?forward=1')[0],400)
                    self.assertEqual(req({'review_confirmed':False})[0],400)
                    inbox.assert_not_called()
                    code,cache,report=req(body)
                    self.assertEqual((code,cache),(200,'no-store'));inbox.assert_called_once_with()
                self.assertEqual(listing(repo)['messages'],[])
                text=report['messages'][0]['text']
                saved=change(repo,{'action':'queue','profile':PROFILE,'text':text,'local_only_confirmed':True})['messages'][0]
                self.assertEqual(saved['state'],'queued_not_sent');self.assertEqual(saved['text'],text)
                self.assertFalse(saved['delivery_verified'])
                with patch.object(server,'reticulum_manager',None):self.assertEqual(req(body)[0],503)
            finally:server.shutdown();server.server_close();thread.join(5)
