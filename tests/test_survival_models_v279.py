from unittest import TestCase, mock
from io import BytesIO
from threading import Thread
from tempfile import TemporaryDirectory
from pathlib import Path
from http.client import HTTPConnection
import json
import time
from openrf import survival_models as manager, survival_ai as ai
from openrf.server import create_server
from openrf.storage import Repository

NAME = 'qwen2.5:0.5b'
BODY = {'confirm': True, 'model': NAME}
INVENTORY = [{'name': NAME, 'size_bytes': 398000000}]

class ModelManagerTests(TestCase):
    def setUp(self):
        with manager.GUARD:
            manager.JOB.clear(); manager.JOB.update(state='idle')
    def wait(self):
        end = time.monotonic() + 3
        while ai.LOCK.locked() and time.monotonic() < end:
            time.sleep(.01)
        self.assertFalse(ai.LOCK.locked())
    @mock.patch.object(ai,'models',return_value=INVENTORY)
    @mock.patch.object(manager,'memory',return_value=8*1024**3)
    def test_presets_and_estimates(self,ram,models):
        data=manager.status(); self.assertTrue(data['ready']); self.assertFalse(data['storage_verified'])
        self.assertEqual([p['memory_fit'] for p in data['presets']],['planning_fit','planning_fit','below_planning_threshold'])
        self.assertTrue(data['presets'][0]['installed'])
    @mock.patch.object(manager,'_connection')
    def test_confirmation_and_allowlist(self,connection):
        for bad in ({'confirm':False,'model':NAME},{'confirm':True,'model':'https://evil.test/model'},{'confirm':True,'model':'cloud:latest'},{'confirm':1,'model':NAME},None):
            with self.assertRaises(ValueError):manager.start(bad)
        connection.assert_not_called()
    @mock.patch.object(ai,'models',return_value=INVENTORY)
    def test_duplicate_and_busy(self,models):
        with self.assertRaises(ValueError):manager.start(BODY)
        self.assertFalse(ai.LOCK.locked())
        ai.LOCK.acquire()
        try:
            with self.assertRaises(ValueError):manager.remove(BODY)
            with self.assertRaises(ValueError):manager.start(BODY)
        finally:ai.LOCK.release()
    @mock.patch.object(ai,'models',side_effect=[[],INVENTORY])
    @mock.patch.object(manager,'_connection')
    def test_pull_stream_and_inventory(self,connection,models):
        reply=BytesIO(b'{"status":"pulling blob","total":10,"completed":5}\n{"status":"success"}\n');reply.status=200
        connection.return_value.getresponse.return_value=reply
        with mock.patch.object(manager,'update',wraps=manager.update) as update:
            manager.start(BODY);self.wait();self.assertEqual(manager.snapshot()['state'],'complete')
            update.assert_any_call(phase='pulling blob',blob_total=10,blob_completed=5)
        call=connection.return_value.request.call_args
        self.assertEqual(call.args,('POST','/api/pull'));self.assertEqual(json.loads(call.kwargs['body']),{'model':NAME,'stream':True})
        connection.return_value.close.assert_called_once()
    @mock.patch.object(ai,'models',return_value=[])
    @mock.patch.object(manager,'_connection')
    def test_unconfirmed_or_truncated_pull(self,connection,models):
        for raw in (b'{"status":"success"}\n',b'{"status":"pulling"}\n',b'{"error":"registry failure"}\n',b'x'*65537):
            reply=BytesIO(raw);reply.status=200;connection.return_value.getresponse.return_value=reply
            manager.start(BODY);self.wait();self.assertEqual(manager.snapshot()['state'],'failed')
    @mock.patch.object(ai,'models',side_effect=[INVENTORY,[]])
    @mock.patch.object(manager,'_connection')
    def test_remove_verified(self,connection,models):
        connection.return_value.getresponse.return_value.status=200
        self.assertEqual(manager.remove(BODY),{'state':'removed','model':NAME})
        call=connection.return_value.request.call_args;self.assertEqual(call.args,('DELETE','/api/delete'));self.assertEqual(json.loads(call.kwargs['body']),{'model':NAME})
        self.assertFalse(ai.LOCK.locked())
    @mock.patch.object(ai,'models',return_value=[])
    @mock.patch.object(manager,'_connection')
    def test_remove_unknown(self,connection,models):
        with self.assertRaises(ValueError):manager.remove(BODY)
        connection.assert_not_called();self.assertFalse(ai.LOCK.locked())
    @mock.patch.object(manager,'HTTPConnection')
    def test_fixed_loopback(self,conn):
        manager._connection();conn.assert_called_once_with('127.0.0.1',11434,timeout=90)
    def test_http_security(self):
        with TemporaryDirectory() as tmp:
            server=create_server(Repository(Path(tmp)/'openrf.sqlite3'),port=0, require_auth=False)
            worker=Thread(target=server.serve_forever,daemon=True);worker.start()
            def req(path,body=None,headers=None):
                conn=HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                try:
                    conn.request('GET' if body is None else 'POST','/api/emergency/survival-library/ai/models'+path,body=None if body is None else json.dumps(body),headers={'Content-Type':'application/json',**(headers or {})})
                    r=conn.getresponse();return r.status,r.read()
                finally:conn.close()
            try:
                self.assertEqual(req('',headers={'Sec-Fetch-Site':'cross-site'})[0],403)
                self.assertEqual(req('/pull',BODY,{'Origin':'https://evil.example'})[0],403)
                self.assertEqual(req('/remove',BODY,{'Sec-Fetch-Site':'same-site'})[0],403)
                self.assertEqual(req('/pull',{})[0],400)
                self.assertEqual(req('/remove',{'confirm':False,'model':NAME})[0],400)
                with mock.patch.object(ai,'models',return_value=INVENTORY):self.assertEqual(req('')[0],200)
            finally:server.shutdown();server.server_close();worker.join(3)
