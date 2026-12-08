"""Private bounded media tests, using generated PNG and PCM audio fixtures."""
import base64
from contextlib import closing
import io
import json
import sqlite3
import unittest
import wave
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from openrf import field_journal as j, emergency_backup
from openrf.request_errors import RequestValidationError
from openrf.server import create_server
from openrf.storage import Repository

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jR2QAAAAASUVORK5CYII=')
with io.BytesIO() as out:
    with wave.open(out,'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(b'\0'*1600)
    WAV=out.getvalue()


def note():
    return {'title':'Fixture', 'note':'Private local note', 'category':'General','tags':[]}


def upload(entry, raw=PNG, **overrides):
    return {'id':entry['id'],'revision':entry['revision'],'name':'photo.png','mime':'image/png',
            'data':base64.b64encode(raw).decode('ascii'),**overrides}


class MediaStorageTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'db.sqlite3';self.repo=Repository(self.path)
        self.saved=j.create(self.repo,note())

    def test_additive_migration_restart_conflict_cascade(self):
        with self.repo._connect() as db:
            db.execute('DROP TABLE field_journal_media')
        self.repo=Repository(self.path)
        self.assertEqual(j.list_entries(self.repo)['entries'],[self.saved])
        code,result=j.media_add(self.repo,upload(self.saved));self.assertEqual(code,201)
        attachment=result['attachment'];self.assertEqual(result['revision'],2)
        self.assertNotIn('data',attachment)
        self.assertEqual(j.media_add(self.repo,upload(self.saved))[0],409)
        self.repo=Repository(self.path)
        self.assertEqual(j.media_read(self.repo,self.saved['id'],attachment['id']),('image/png',PNG))
        self.assertEqual(j.media_list(self.repo,self.saved['id'])[1]['attachments'],[attachment])
        self.assertEqual(j.change(self.repo,{'id':self.saved['id'],'revision':1},delete=True)[0],409)
        self.assertEqual(j.change(self.repo,{'id':self.saved['id'],'revision':2},delete=True)[0],200)
        self.assertIsNone(j.media_read(self.repo,self.saved['id'],attachment['id']))
        self.assertEqual(j.media_list(self.repo,self.saved['id'])[0],404)
        with self.repo._connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM field_journal_media').fetchone()[0],0)
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_reject_invalid_media_and_bound_storage(self):
        for body in (upload(self.saved,mime='image/svg+xml'),upload(self.saved,b'<html>bad</html>'),
                     upload(self.saved,name='../secret'),upload(self.saved,name='bad\nname'),
                     upload(self.saved,data='!!!!'),upload(self.saved,b''),upload(self.saved,mime=[]),
                     upload(self.saved,data='A'*(4*((j.MAX_MEDIA_BYTES+2)//3)+4))):
            with self.subTest(name=str(body.get('mime'))):
                with self.assertRaises(RequestValidationError): j.media_add(self.repo,body)
        with patch.object(j,'MAX_MEDIA_TOTAL',len(PNG)):
            self.assertEqual(j.media_add(self.repo,upload(self.saved))[0],201)
            with self.assertRaises(RequestValidationError):j.media_add(self.repo,upload({**self.saved,'revision':2}))
        with patch.object(j,'MAX_MEDIA_PER_ENTRY',1):
            with self.assertRaises(RequestValidationError):j.media_add(self.repo,upload({**self.saved,'revision':2}))
        self.assertEqual(j.media_list(self.repo,self.saved['id'])[1]['used_bytes'],len(PNG))

    def test_audio_remove_entry_scope_and_revision(self):
        other=j.create(self.repo,note())
        code,result=j.media_add(self.repo,upload(self.saved,WAV,mime='audio/wav',name='voice.wav'))
        self.assertEqual(code,201);mid=result['attachment']['id']
        self.assertEqual(j.media_read(self.repo,self.saved['id'],mid),('audio/wav',WAV))
        self.assertIsNone(j.media_read(self.repo,other['id'],mid))
        self.assertEqual(j.media_remove(self.repo,{'id':other['id'],'revision':1,'attachment_id':mid})[0],404)
        self.assertEqual(j.media_remove(self.repo,{'id':self.saved['id'],'revision':1,'attachment_id':mid})[0],409)
        self.assertEqual(j.media_remove(self.repo,{'id':self.saved['id'],'revision':2,'attachment_id':mid}), (200,{'deleted':True,'revision':3}))
        self.assertEqual(j.media_list(self.repo,self.saved['id'])[1]['used_bytes'],0)

    def test_encrypted_snapshot_includes_attachment(self):
        if not emergency_backup.available():self.skipTest('optional cryptography unavailable')
        # The emergency backup requires the existing emergency tables; initialize
        # through the real application before creating a snapshot.
        server=create_server(self.repo,port=0);self.addCleanup(server.server_close)
        _,result=j.media_add(self.repo,upload(self.saved))
        password='synthetic-backup-passphrase'
        snapshot=emergency_backup.create(self.path,password)
        _,plain=emergency_backup.decrypt_preview(snapshot,password)
        path=self.path.parent/'restored.sqlite3';path.write_bytes(plain)
        restored=Repository(path)
        self.assertEqual(j.media_read(restored,self.saved['id'],result['attachment']['id']),('image/png',PNG))
        with closing(sqlite3.connect(path)) as db:self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')


class MediaHTTPTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.repo=Repository(Path(tmp.name)/'db.sqlite3');self.saved=j.create(self.repo,note())
        self.server=create_server(self.repo,port=0)
        thread=Thread(target=self.server.serve_forever,daemon=True);thread.start()
        self.addCleanup(self.server.server_close);self.addCleanup(thread.join,5);self.addCleanup(self.server.shutdown)

    def call(self, method, path, body=None, auth=True, extra=None):
        conn=HTTPConnection('127.0.0.1',self.server.server_port,timeout=8)
        try:
            headers={'Content-Type':'application/json'}
            if auth:headers['Authorization']='Bearer '+self.server.admin_token
            headers.update(extra or {})
            conn.request(method,path,None if body is None else json.dumps(body),headers)
            res=conn.getresponse(); raw=res.read(); h=dict(res.getheaders())
            return res.status,h,json.loads(raw) if 'application/json' in h.get('Content-Type','') else raw
        finally:conn.close()

    def test_auth_content_headers_scope_and_remove(self):
        base='/api/journal/media';ident=self.saved['id'];query=f'?id={ident}'
        for method,path,body in [('GET',base+query,None),('GET',base+'/content'+query+'&attachment_id=1',None),('POST',base,upload(self.saved)),('POST',base+'/remove',{})]:
            self.assertEqual(self.call(method,path,body,auth=False)[0],401)
            self.assertEqual(self.call(method,path,body,extra={'Origin':'https://hostile.example'})[0],403)
        status,_,result=self.call('POST',base,upload(self.saved));self.assertEqual(status,201)
        mid=result['attachment']['id'];path=base+'/content'+query+f'&attachment_id={mid}'
        code,h,raw=self.call('GET',path);self.assertEqual((code,raw),(200,PNG))
        self.assertEqual(h['Cache-Control'],'no-store');self.assertEqual(h['Content-Type'],'image/png')
        self.assertEqual(h['X-Content-Type-Options'],'nosniff');self.assertIn('attachment;',h['Content-Disposition'])
        self.assertEqual(self.call('GET',base+query)[2]['attachments'],[result['attachment']])
        for bad in ('?id=1&id=1','?id=0','?id=+1','?id=../../','?id=1&attachment_id=1'):
            self.assertEqual(self.call('GET',base+bad)[0],400)
        self.assertEqual(self.call('POST',base+'/remove',{'id':ident,'revision':2,'attachment_id':mid})[0],200)
        self.assertEqual(self.call('GET',path)[0],404)
        self.assertIn("media-src 'self' blob:",self.call('GET','/')[1]['Content-Security-Policy'])
