import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import time
from http.client import HTTPConnection
from unittest import TestCase, mock
from openrf import survival_education as education
from openrf.server import create_server
from openrf.storage import Repository

CID='a'*32

class EducationTests(TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.home=self.root/'home';self.home.mkdir();(self.home/'db.sqlite3').touch()
        self.media=self.root/'KOLIBRI_DATA';self.db=self.media/'content'/'databases';self.db.mkdir(parents=True)
        (self.db/(CID+'.sqlite3')).write_bytes(b'fixture')
        self.log=self.root/'commands.jsonl';self.cli=self.root/'kolibri'
        self.cli.write_text('#!/usr/bin/env python3\nimport json,os,sys\nwith open('+repr(str(self.log))+',"a") as f: f.write(json.dumps(sys.argv[1:])+"\\n")\nassert os.environ["KOLIBRI_HOME"]=='+repr(str(self.home))+'\nif sys.argv[2]=="listchannels": print("Pos       ID       Name\\n1       '+CID+'       Science <test>")\n')
        self.cli.chmod(0o700)
        self.config=mock.patch.object(education,'configuration',return_value=(str(self.cli),self.home,True));self.config.start();self.addCleanup(self.config.stop)
        self.manager=education.Education();self.addCleanup(self.manager.close)
        self.body={'confirm':True,'channel':CID,'path':str(self.media)}
    def wait(self):
        deadline=time.monotonic()+5
        while self.manager.operation.locked() and time.monotonic()<deadline:time.sleep(.01)
        self.assertFalse(self.manager.operation.locked())
        return self.manager.status()['job']
    def commands(self):return [json.loads(line) for line in self.log.read_text().splitlines()]
    def test_explicit_port(self):
        with mock.patch.dict(os.environ,{'KOLIBRI_HTTP_PORT':'8091'}), mock.patch.object(education.socket,'create_connection') as connect:
            status=self.manager.status()
            connect.assert_called_once_with(('127.0.0.1',8091),timeout=.3)
            self.assertEqual(status['url'],'http://127.0.0.1:8091/')
        with mock.patch.dict(os.environ,{'KOLIBRI_HTTP_PORT':'bad'}), mock.patch.object(education.socket,'create_connection') as connect:
            self.assertIsNone(self.manager.status()['port']);connect.assert_not_called()
    def test_scan(self):
        (self.db/'unrelated.sqlite3').touch();(self.db/('b'*32+'.sqlite3')).symlink_to(self.db/(CID+'.sqlite3'))
        self.assertEqual(education.scan(str(self.media))['channels'],[{'id':CID,'database_bytes':7}])
        with self.assertRaises(ValueError):education.scan(str(self.root))
        self.assertFalse(self.log.exists())
    def test_inventory_real_cli_fixture(self):
        self.assertEqual(self.manager.inventory()['channels'],[{'position':1,'id':CID,'name':'Science <test>'}])
        self.assertEqual(self.commands(),[['manage','listchannels']])
    def test_import_two_stages(self):
        self.manager.start(self.body);self.assertEqual(self.wait()['state'],'complete')
        self.assertEqual(self.commands(),[['manage','importchannel','disk',CID,str(self.media)],['manage','importcontent','disk',CID,str(self.media)]])
    def test_confirmation_and_id_validation(self):
        for body in ({**self.body,'confirm':1},{**self.body,'channel':'--help'},{**self.body,'path':str(self.root)}, {**self.body,'channel':'b'*32}):
            with self.assertRaises(ValueError):self.manager.start(body)
        self.assertFalse(self.log.exists())
    def test_missing_cli_or_home(self):
        self.config.stop()
        try:
            with mock.patch.object(education,'configuration',return_value=(None,self.home,False)):
                self.assertFalse(self.manager.status()['cli_available'])
                with self.assertRaises(ValueError):self.manager.start(self.body)
        finally:self.config.start()
    def test_stage_failure_and_media_change(self):
        with mock.patch.object(self.manager,'_run',side_effect=OSError('failed')) as run:
            self.manager.start(self.body);self.assertEqual(self.wait()['state'],'failed');self.assertEqual(run.call_count,1)
        def mutate(*args): (self.db/(CID+'.sqlite3')).write_bytes(b'new fixture')
        with mock.patch.object(self.manager,'_run',side_effect=mutate) as run:
            self.manager.start(self.body);self.assertEqual(self.wait()['state'],'failed');self.assertEqual(run.call_count,1)
    def test_busy_and_parse_failure(self):
        self.manager.operation.acquire()
        try:
            with self.assertRaises(ValueError):self.manager.start(self.body)
            with self.assertRaises(ValueError):self.manager.inventory()
        finally:self.manager.operation.release()
        with self.assertRaises(OSError):education.parse_inventory(b'not a channel list')
    def test_shutdown_terminates_child(self):
        self.cli.write_text('#!/usr/bin/env python3\nimport time\ntime.sleep(100)\n');self.cli.chmod(0o700)
        self.manager.start(self.body);deadline=time.monotonic()+3
        while self.manager.process is None and time.monotonic()<deadline:time.sleep(.01)
        self.assertIsNotNone(self.manager.process);self.manager.close();self.assertEqual(self.wait()['state'],'failed')
    def test_http_security_and_status(self):
        server=create_server(Repository(self.root/'openrf.sqlite3'),port=0, require_auth=False);worker=Thread(target=server.serve_forever,daemon=True);worker.start()
        def req(path='',body=None,headers=None):
            conn=HTTPConnection('127.0.0.1',server.server_port,timeout=10)
            try:
                conn.request('GET' if body is None else 'POST','/api/emergency/survival-library/education'+path,body=None if body is None else json.dumps(body),headers={'Content-Type':'application/json',**(headers or {})});r=conn.getresponse();return r.status,r.read()
            finally:conn.close()
        try:
            self.assertEqual(req(headers={'Sec-Fetch-Site':'same-site'})[0],403)
            self.assertEqual(req('/import',self.body,{'Origin':'https://evil.example'})[0],403)
            self.assertEqual(req('/inventory',{'confirm':1})[0],400)
            self.assertEqual(req()[0],200)
            self.assertEqual(req('/scan',{'path':str(self.media)})[0],200)
            self.assertEqual(req('/inventory',{'confirm':True})[0],200)
        finally:server.shutdown();server.server_close();worker.join(3)
