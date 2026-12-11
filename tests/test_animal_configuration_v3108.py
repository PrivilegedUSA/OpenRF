import http.client
import json
import threading
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from openrf.animal_tracking import profiles
from openrf.mesh import MeshManager, MeshtasticSerialBridge, MeshError
from openrf.server import create_server
from openrf.request_errors import RequestValidationError
from openrf.storage import Repository


class Section:
    position_broadcast_secs = 900
    other = 42
    def SerializeToString(self, deterministic=False):
        return repr((self.position_broadcast_secs, self.other)).encode()


class Bridge(MeshtasticSerialBridge):
    def __init__(self, port, callback):
        self.section = Section()
        self.writes = []
        self.fail = False
        self.interface = SimpleNamespace(myInfo=SimpleNamespace(my_node_num=0x12345678),
            localNode=SimpleNamespace(nodeNum=0x12345678, localConfig=SimpleNamespace(
                position=self.section, HasField=lambda k: k == 'position'), writeConfig=self.write))
    def write(self, kind):
        self.writes.append((kind, self.section.position_broadcast_secs, self.section.other))
        if self.fail:
            raise OSError('unknown')
    def close(self):
        return True


class ConfigurationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.repo = Repository(Path(tmp.name)/'db')
        self.profile = profiles.change(self.repo, dict(action='create', confirm=True, name='Dog', species='', notes='',
            receiver_scope='meshtastic-87654321', collar_id='!12345678'))['profiles'][0]
        self.manager = MeshManager(bridge_factory=Bridge, port_provider=lambda: ['ttyUSB0'])
        self.manager.connect({'port':'/dev/ttyUSB0'}); self.addCleanup(self.manager.close)
        self.control = self.manager.collar_configuration
    def call(self, action='read', **kw):
        return self.control.operate(self.manager,self.repo,dict(action=action,confirm=True,animal_id=self.profile['id'],
            assignment_id=self.profile['assignment_id'],revision=self.profile['revision'],**kw))
    def apply(self, ticket, seconds=300):
        return self.call('apply', ticket=ticket, interval_seconds=seconds)
    def reconnect(self, seconds):
        self.manager.disconnect(); self.manager.connect({'port':'/dev/ttyUSB0'})
        self.manager._bridge.section.position_broadcast_secs=seconds
    def test_write_and_reconnect(self):
        read=self.call(); self.assertEqual(read['interval_seconds'],900)
        result=self.apply(read['ticket']); self.assertEqual(result['state'],'REQUESTED_UNVERIFIED')
        self.assertEqual(result['interval_seconds'],900)
        self.assertEqual(self.manager._bridge.writes,[('position',300,42)])
        with self.assertRaises(RequestValidationError): self.call()
        self.reconnect(300); self.assertEqual(self.call()['state'],'RECONNECTED_MATCH')
    def test_mismatch_and_unknown(self):
        read=self.call(); self.manager._bridge.fail=True
        self.assertEqual(self.apply(read['ticket'])['state'],'WRITE_OUTCOME_UNKNOWN')
        self.reconnect(900); self.assertEqual(self.call()['state'],'RECONNECTED_MISMATCH')
    def test_bad_target_and_mode(self):
        self.manager._bridge.interface.myInfo.my_node_num=0x87654321
        with self.assertRaises(RequestValidationError): self.call()
        self.manager._bridge.interface.myInfo.my_node_num=0x12345678
        self.manager.set_mode({'mode':'relay_only'})
        with self.assertRaises(RequestValidationError): self.call()
        self.assertEqual(self.manager._bridge.writes,[])
    def test_stale_review(self):
        read=self.call(); self.manager._bridge.section.other=43
        with self.assertRaises(RequestValidationError): self.apply(read['ticket'])
        read=self.call()
        with patch('openrf.animal_tracking.configuration.time.monotonic',return_value=10**20):
            with self.assertRaises(RequestValidationError): self.apply(read['ticket'])
        read=self.call(); self.reconnect(900)
        with self.assertRaises(RequestValidationError): self.apply(read['ticket'])
        self.assertEqual(self.manager._bridge.writes,[])
    def test_unchanged_and_strict_input(self):
        read=self.call()
        for seconds in (True,0,119,86401,300.0):
            with self.assertRaises(RequestValidationError): self.apply(read['ticket'],seconds)
        with self.assertRaises(RequestValidationError): self.apply('é'*32)
        self.assertEqual(self.apply(read['ticket'],900)['state'],'UNCHANGED')
        with self.assertRaises(RequestValidationError): self.apply(read['ticket'])
        self.assertEqual(self.manager._bridge.writes,[])
    def test_reassignment(self):
        read=self.call()
        profiles.change(self.repo, dict(action='update', confirm=True, id=self.profile['id'],revision=self.profile['revision'],
            name='Dog',species='',notes='',receiver_scope='meshtastic-87654321',collar_id='!87654321'))
        with self.assertRaises(RequestValidationError): self.apply(read['ticket'])
        self.assertEqual(self.manager._bridge.writes,[])
    def test_local_node_mismatch_and_missing_config(self):
        bridge=self.manager._bridge; bridge.interface.localNode.nodeNum=0
        with self.assertRaises(RequestValidationError): self.call()
        bridge.interface.localNode.nodeNum=0x12345678
        bridge.interface.localNode.localConfig.HasField=lambda k:False
        with self.assertRaises(RequestValidationError): self.call()

    def test_busy_and_cleanup(self):
        self.manager._operation_lock.acquire()
        try:
            with self.assertRaises(RequestValidationError): self.call()
        finally:
            self.manager._operation_lock.release()
        read=self.call()
        original=self.manager._bridge.write_collar_interval
        def write(*args):
            with self.assertRaises(MeshError): self.manager.set_mode({'mode':'relay_only'})
            with self.assertRaises(MeshError): self.manager.send({'text':'test','destination':'^all','channel':0})
            original(*args)
        self.manager._bridge.write_collar_interval=write
        self.assertEqual(self.apply(read['ticket'])['state'],'REQUESTED_UNVERIFIED')
        self.assertFalse(self.manager._collar_config_busy)

    def test_authenticated_endpoint(self):
        server=create_server(self.repo,port=0,require_auth=True)
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        body=dict(action='read',confirm=True,animal_id=self.profile['id'],assignment_id=self.profile['assignment_id'],revision=self.profile['revision'])
        def req(auth=True,cross=False,query='',payload=body):
            headers={'Content-Type':'application/json'}
            if auth: headers['Authorization']='Bearer '+server.admin_token
            if cross: headers['Sec-Fetch-Site']='cross-site'
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            try:
                conn.request('POST','/api/animals/configuration'+query,json.dumps(payload),headers)
                r=conn.getresponse();r.read();return r.status
            finally: conn.close()
        try:
            self.assertEqual(req(auth=False),401)
            self.assertEqual(req(cross=True),403)
            self.assertEqual(req(query='?x=1'),400)
            self.assertEqual(req(payload=[]),400)
            self.assertEqual(req(),400)  # no attached collar on this server
        finally: server.shutdown();server.server_close();worker.join(5)
