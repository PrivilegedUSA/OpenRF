import json
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from openrf.server import create_server
from openrf.storage import Repository

class LibraryHTTPTests(unittest.TestCase):
    def test_local_library_api_and_reference_preservation(self):
        with TemporaryDirectory() as temp:
            base=Path(temp)
            media=base/'library';media.mkdir()
            (media/'guide.pdf').write_bytes(b'fixture only')
            server=create_server(Repository(base/'openrf.sqlite3'), port=0, require_auth=False)
            worker=Thread(target=server.serve_forever, daemon=True);worker.start()
            def request(path, body=None, headers=None):
                conn=HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                try:
                    conn.request('GET' if body is None else 'POST',path,
                        body=None if body is None else json.dumps(body),
                        headers={'Content-Type':'application/json',**(headers or {})})
                    reply=conn.getresponse();raw=reply.read()
                    return reply.status,json.loads(raw) if 'json' in reply.getheader('Content-Type','') else raw
                finally:conn.close()
            prefix='/api/emergency/survival-library'
            try:
                self.assertEqual(request(prefix+'/downloads')[1]['jobs'],[])
                self.assertEqual(request(prefix+'/packs/preview',{'packs':['medical'],'profile':'compact'})[0],200)
                self.assertEqual(request(prefix+'/packs/stage',{'packs':['medical'],'profile':'compact','token':'invalid','confirm':True})[0],400)
                self.assertEqual(request(prefix+'/packs/stage',{'packs':['medical'],'profile':'compact','token':'invalid','confirm':True},{'Origin':'https://example.org'})[0],403)

                self.assertEqual(request(prefix+'/downloads/start',{'id':'x'})[0],400)
                self.assertEqual(request(prefix+'/downloads/start',{'confirm':True,'id':'x'},{'Origin':'https://example.org'})[0],403)
                self.assertEqual(request(prefix+'/catalog')[1]['state'],'empty')
                self.assertEqual(request(prefix+'/catalog?max_bytes=-1')[0],400)
                self.assertEqual(request(prefix+'/catalog/refresh',{})[0],400)
                self.assertEqual(request(prefix+'/catalog/refresh',{'confirm':True},{'Origin':'https://example.org'})[0],403)
                from test_survival_catalog_v266 import FEED
                server.survival_catalog.fetch=lambda:FEED
                self.assertEqual(request(prefix+'/catalog/refresh',{'confirm':True})[0],202)
                import time
                end=time.monotonic()+3
                while server.survival_catalog.running and time.monotonic()<end:time.sleep(.01)
                self.assertEqual(request(prefix+'/catalog?q=repair')[1]['matches'],1)
                self.assertEqual(request(prefix)[1]['status']['storage'],'not_configured')
                self.assertEqual(request(prefix)[1]['reader']['state'],'stopped')
                self.assertEqual(request(prefix+'/default-storage',{})[0],400)
                self.assertEqual(request(prefix+'/default-storage',{'confirm':True})[0],200)
                self.assertTrue((base/'survival-library').is_dir())
                self.assertEqual(request(prefix+'/reader/start',{'confirm':True,'archive':'../bad.zim'},{'Origin':'https://example.org'})[0],403)
                self.assertEqual(request(prefix+'/reader/stop',{'confirm':True})[1]['state'],'stopped')
                self.assertEqual(request(prefix+'/storage',{'path':str(media)})[0],400)
                self.assertEqual(request(prefix+'/storage',{'confirm':True,'path':str(media)}, {'Origin':'https://example.org'})[0],403)
                self.assertEqual(request(prefix+'/storage',{'confirm':True,'path':str(media)})[0],200)
                self.assertEqual(request(prefix)[1]['resources'],[])
                self.assertEqual(request(prefix+'/scan',{'confirm':True})[1]['indexed'],1)
                self.assertEqual(request(prefix+'?q=guide')[1]['resources'][0]['format'],'pdf')
                self.assertEqual(request(prefix+'/migration')[1]['state'],'idle')
                destination=base/'copy';destination.mkdir()
                payload={'confirm':True,'path':str(destination),'files':[],'all_files':True}
                self.assertEqual(request(prefix+'/migration/preview',payload,{'Origin':'https://example.org'})[0],403)
                self.assertEqual(request(prefix+'/migration',headers={'Sec-Fetch-Site':'cross-site'})[0],403)
                self.assertEqual(request(prefix+'/migration/preview',{**payload,'confirm':False})[0],400)
                plan=request(prefix+'/migration/preview',payload)[1]
                self.assertEqual(plan['file_count'],1)
                self.assertEqual(request(prefix+'/migration/start',{**payload,'token':'bad'})[0],400)
                self.assertEqual(request(prefix+'/migration/start',{**payload,'token':plan['token']})[0],202)
                server.survival_migration.worker.join(5)
                self.assertEqual(request(prefix+'/migration')[1]['state'],'complete')
                self.assertEqual((destination/'guide.pdf').read_bytes(),b'fixture only')
                self.assertEqual(request(prefix+'/sharing')[1]['state'],'stopped')
                self.assertEqual(request(prefix+'/sharing/start',{'confirm':True,'address':'127.0.0.1','files':[],'minutes':15},{'Origin':'https://example.org'})[0],403)
                self.assertEqual(request(prefix+'/sharing/start',{})[0],400)
                selected=request(prefix+'?q=guide')[1]['resources'][0]
                selection=[{'file':selected['relative_path'],'revision':selected['revision']}]
                self.assertEqual(request(prefix+'/portable/export',{'confirm':True,'files':selection})[1]['format'],'openrf-survival-portable-v1')
                payload={'confirm':True,'address':'127.0.0.1','files':selection,'minutes':15}
                for approval in ({}, {'confirm_cleartext':False}, {'confirm_cleartext':1}, {'confirm_cleartext':'true'}):
                    self.assertEqual(request(prefix+'/sharing/start',{**payload,'transport':'http',**approval})[0],400)
                self.assertEqual(request(prefix+'/sharing')[1]['state'],'stopped')
                from unittest.mock import patch
                with patch('openrf.survival_tls.shutil.which',return_value=None):
                    code,result=request(prefix+'/sharing/start',payload)
                    self.assertEqual(code,400)
                    self.assertIn('fallback',str(result).lower())
                    self.assertEqual(request(prefix+'/sharing')[1]['state'],'stopped')
                import shutil
                if shutil.which('openssl'):
                    code,result=request(prefix+'/sharing/start',payload)
                    self.assertEqual(code,200)
                    self.assertEqual(result['transport'],'https')
                    self.assertEqual(request(prefix+'/sharing/stop',{'confirm':True})[1]['state'],'stopped')
                self.assertEqual(request(prefix+'/sharing/start',{**payload,'transport':'http','confirm_cleartext':True})[1]['state'],'running')
                self.assertEqual(request(prefix+'/sharing/stop',{'confirm':True})[1]['state'],'stopped')
                self.assertEqual(request(prefix+'?offset=-1')[0],400)
                self.assertEqual(request(prefix,headers={'Host':'example.org'})[0],403)
                self.assertEqual(request('/static/survival-library.js')[0],200)
                self.assertIn(b'emergency-tab-library',request('/')[1])
                self.assertEqual(request('/api/emergency/library')[0],200)
                self.assertEqual((media/'guide.pdf').read_bytes(),b'fixture only')
            finally:
                server.shutdown();server.server_close();worker.join(timeout=3)
