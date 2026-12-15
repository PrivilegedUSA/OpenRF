"""Real local TLS guest listener; no physical device or certificate trust claim."""
import hashlib
from http.client import HTTPSConnection, HTTPConnection
import json
import ssl
import sqlite3
import unittest
from urllib.parse import urlencode, urlsplit
from unittest.mock import patch

from openrf.survival_tls import available
from openrf.survival_sharing import Sharing
import test_survival_sharing_v271 as fixture


@unittest.skipUnless(available(), 'OpenSSL required')
class PairingTests(unittest.TestCase):
    setUp = fixture.SharingTests.setUp
    def start(self):
        self.status = self.sharing.start('127.0.0.1', [], 15, pairing_only=True)
        self.session = self.sharing.session
        self.port = urlsplit(self.status['url']).port
        self.origin = self.status['url'].rstrip('/')
        self.assertNotIn('password', self.status)
    def request(self, path, method='GET', body=None, headers=None):
        # Pin the actual peer DER before sending any credentials (test-only context).
        c = HTTPSConnection('127.0.0.1', self.port, context=ssl._create_unverified_context(), timeout=4)
        try:
            c.connect()
            actual = hashlib.sha256(c.sock.getpeercert(binary_form=True)).hexdigest()
            self.assertEqual(actual, self.status['certificate_sha256'].replace(':','').lower())
            c.request(method,path,body=body,headers=headers or {})
            r=c.getresponse(); return r.status,r.read(),dict(r.getheaders())
        finally: c.close()
    def invite(self,name):
        return self.sharing.moderate(self.session.id,'pair_invite',name)['pairing']['invitation']['code']
    def pair(self,code):
        return self.request('/api/guest/v1/pair','POST',json.dumps({'code':code}),{'Content-Type':'application/json'})
    def me(self,key):
        return self.request('/api/guest/v1/me',headers={'Authorization':'Bearer '+key})
    def test_tls_pairing_restart_and_revocation(self):
        self.start(); code=self.invite('Alice')
        self.assertEqual(self.pair('x'*32)[0],401)
        status,body,headers=self.pair(code);self.assertEqual(status,201)
        self.assertEqual(headers['Cache-Control'],'no-store')
        data=json.loads(body); key=data['key']; ident=data['participant']['id']
        self.assertEqual(data['participant']['permissions'],['profile:read:self'])
        self.assertEqual(self.pair(code)[0],401)
        self.assertEqual(self.me(key)[0],200)
        self.assertNotIn(key.encode(),self.library.db_path.read_bytes())
        self.assertNotIn(key,json.dumps(self.sharing.status()))
        self.assertEqual(self.sharing.stop()['state'],'stopped')
        self.sharing=Sharing(self.library); self.addCleanup(self.sharing.stop); self.start()
        self.assertEqual(json.loads(self.me(key)[1])['id'],ident)
        self.sharing.moderate(self.session.id,'pair_revoke',ident)
        self.assertEqual(self.me(key)[0],401)
        self.sharing.stop();self.start();self.assertEqual(self.me(key)[0],401)
    def test_scope_and_invite_expiry(self):
        self.start(); code=self.invite('First'); code2=self.invite('Second')
        self.assertEqual(self.pair(code)[0],401)
        self.assertEqual(self.request('/api/guest/v1/pair','POST',json.dumps({'code':code2}),{'Content-Type':'application/json','Origin':'https://evil.invalid'})[0],403)
        self.assertEqual(self.request('/api/guest/v1/pair','POST','[["code","'+code2+'"]]',{'Content-Type':'application/json'})[0],400)
        self.assertEqual(self.request('/api/guest/v1/pair','POST','{"code":"'+code2+'","code":"'+code2+'"}',{'Content-Type':'application/json'})[0],400)
        with patch.object(self.session,'clock',return_value=self.session.invite[2]+1):
            self.assertEqual(self.pair(code2)[0],401)
        key=json.loads(self.pair(self.invite('Other'))[1])['key']
        for path in ('/api/health','/api/maps','/api/emergency/survival-library/sharing','/file/0','/messages','/api/guest/v1/participants','/account'):
            self.assertEqual(self.request(path,headers={'Authorization':'Bearer '+key})[0],404)
        self.assertEqual(self.request('/api/guest/v1/me',headers={'Authorization':'Basic abc'})[0],401)
        self.assertEqual(self.request('/api/guest/v1/me',headers={'Authorization':'Bearer '+key,'Host':'evil.invalid'})[0],403)
        self.assertEqual(self.request('/api/guest/v1/me',headers={'Authorization':'Bearer '+key,'Sec-Fetch-Site':'cross-site'})[0],403)
        self.sharing.moderate(self.session.id,'pair_cancel',None)
    def test_browser_cookie_and_escaping(self):
        self.start(); code=self.invite('<img src=x>')
        path=self.session.path
        self.assertEqual(self.request('/')[2]['Location'],path)
        self.assertEqual(self.request(path+'pair','POST',urlencode({'code':code}),{'Content-Type':'application/x-www-form-urlencoded'})[0],403)
        status,body,h=self.request(path+'pair','POST',urlencode({'code':code}),{'Content-Type':'application/x-www-form-urlencoded','Origin':self.origin})
        self.assertEqual(status,200);self.assertIn(b'&lt;img src=x&gt;',body);self.assertNotIn(b'<img src=x>',body)
        cookie=h['Set-Cookie'];self.assertIn('Secure; HttpOnly; SameSite=Strict',cookie);self.assertIn('Path='+path,cookie)
        self.assertIn(b'Signed in as',self.request(path,headers={'Cookie':cookie.split(';')[0]})[1])
        self.assertEqual(self.request('/api/guest/v1/me',headers={'Cookie':cookie.split(';')[0]})[0],401)
        ident=self.sharing.status()['pairing']['participants'][0]['id']
        self.sharing.moderate(self.session.id,'pair_revoke',ident)
        self.assertNotIn(b'Signed in as',self.request(path,headers={'Cookie':cookie.split(';')[0]})[1])
    def test_opt_in_and_storage_failure(self):
        for kwargs in ({'transport':'http','confirm_cleartext':True},{'enable_board':True}):
            with self.assertRaises(ValueError):self.sharing.start('127.0.0.1',[],15,pairing_only=True,**kwargs)
        self.start(); code=self.invite('Test')
        with patch.object(self.session.store,'create',side_effect=sqlite3.OperationalError('locked')):
            self.assertEqual(self.pair(code)[0],503)
        self.assertEqual(self.pair(code)[0],201)

    def test_private_owner_routes_and_cross_listener(self):
        from openrf.server import create_server
        from openrf.storage import Repository
        from threading import Thread
        server = create_server(Repository(self.base/'owner.sqlite3'), port=0)
        thread = Thread(target=server.serve_forever, daemon=True); thread.start()
        try:
            endpoint='/api/emergency/survival-library/sharing'
            def owner(path, method='GET', data=None, token=None):
                c=HTTPConnection('127.0.0.1',server.server_port,timeout=10)
                headers={'Content-Type':'application/json'}
                if token: headers['Authorization']='Bearer '+token
                try:
                    c.request(method,path,body=json.dumps(data) if data is not None else None,headers=headers)
                    r=c.getresponse();return r.status,r.read()
                finally:c.close()
            body={'confirm':True,'pairing_only':True,'address':'127.0.0.1','minutes':15,'files':[]}
            self.assertEqual(owner(endpoint+'/start','POST',body)[0],401)
            code,raw=owner(endpoint+'/start','POST',body,server.admin_token);self.assertEqual(code,200,raw)
            self.status=json.loads(raw);self.port=urlsplit(self.status['url']).port;self.origin=self.status['url'].rstrip('/')
            sid=self.status['pairing']['session_id']
            action={'confirm':True,'session_id':sid,'action':'pair_invite','value':'Phone'}
            code,raw=owner(endpoint+'/moderate','POST',action,server.admin_token);self.assertEqual(code,200,raw)
            invite=json.loads(raw)['pairing']['invitation']['code']
            key=json.loads(self.pair(invite)[1])['key']
            self.assertEqual(owner(endpoint,token=key)[0],401)
            # H2: the private owner route exports only public trust material.
            code, raw = owner(endpoint, token=server.admin_token)
            self.assertEqual(code, 200)
            profile = json.loads(raw)['companion_profile']
            self.assertEqual(set(profile), {'format','version','origin','certificate_sha256','certificate_pem'})
            self.assertNotIn(invite, json.dumps(profile))
            self.assertNotIn(key, json.dumps(profile))
            self.assertEqual(self.request(endpoint, headers={'Authorization':'Bearer '+key})[0],404)
            # H3: discovery is host-confirmed, pairing-session scoped, and default-off.
            import socket
            from openrf import companion_discovery
            discovery = {**action, 'action':'pair_discovery', 'value':True}
            self.assertEqual(owner(endpoint+'/moderate','POST',discovery,key)[0],401)
            self.assertEqual(owner(endpoint+'/moderate','POST',{**discovery,'confirm':False},server.admin_token)[0],400)
            with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as reservation:
                reservation.bind(('127.0.0.1',0))
                udp_port=reservation.getsockname()[1]
            with patch.object(companion_discovery,'DISCOVERY_PORT',udp_port):
                code,raw=owner(endpoint+'/moderate','POST',discovery,server.admin_token)
                self.assertEqual(code,200,raw)
                self.assertEqual(json.loads(raw)['pairing']['discovery']['state'],'running')
                self.assertEqual(companion_discovery.discover_port('127.0.0.1'),self.port)
                code,raw=owner(endpoint+'/moderate','POST',{**discovery,'value':False},server.admin_token)
                self.assertEqual(code,200,raw)
                self.assertEqual(json.loads(raw)['pairing']['discovery']['state'],'disabled')

            self.assertEqual(owner(endpoint+'/recover','POST',{'confirm':True,'address':'127.0.0.1'},key)[0],401)
            self.assertEqual(owner(endpoint+'/recover','POST',{'confirm':True,'address':'127.0.0.1'},server.admin_token)[0],400)
            self.assertEqual(owner(endpoint+'/moderate','POST',action,key)[0],401)
            self.assertEqual(self.me(server.admin_token)[0],401)
            ident=json.loads(self.me(key)[1])['id']
            # E1: owner-only Community grant and session opt-in on real private HTTP.
            grant={**action,'action':'community_grant','value':ident}
            enable={**action,'action':'community_enable','value':True}
            self.assertEqual(owner(endpoint+'/moderate','POST',grant,key)[0],401)
            self.assertEqual(owner(endpoint+'/moderate','POST',{**grant,'confirm':False},server.admin_token)[0],400)
            self.assertEqual(owner(endpoint+'/moderate','POST',grant,server.admin_token)[0],200)
            self.assertEqual(owner(endpoint+'/moderate','POST',enable,server.admin_token)[0],200)
            self.assertEqual(self.request('/api/guest/v1/community/feed',headers={'Authorization':'Bearer '+key})[0],200)
            headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'}
            post=json.loads(self.request('/api/guest/v1/community/post','POST',json.dumps({'text':'post'}),headers)[1])
            comment=json.loads(self.request('/api/guest/v1/community/comment','POST',json.dumps({'id':post['id'],'text':'comment'}),headers)[1])
            remove={**action,'action':'community_remove_comment','value':comment['id']}
            self.assertEqual(owner(endpoint+'/moderate','POST',remove,key)[0],401)
            self.assertEqual(owner(endpoint+'/moderate','POST',{**remove,'confirm':False},server.admin_token)[0],400)
            self.assertEqual(owner(endpoint+'/moderate','POST',remove,server.admin_token)[0],200)
            self.assertEqual(json.loads(self.request('/api/guest/v1/community/feed',headers=headers)[1])['posts'][0]['comments'],[])
            # F1 owner preview and approval on the real private listener.
            from openrf import community_media
            if community_media.available():
                from test_community_media_v178 import photo_bytes
                code,raw,_=self.request('/api/guest/v1/community/upload/'+post['id'],'POST',photo_bytes(),{'Authorization':'Bearer '+key,'Content-Type':'image/png'})
                self.assertEqual(code,201,raw)
                photo_id=json.loads(raw)['id']
                for name in ('community_photo_preview','community_photo_approve','community_photo_remove'):
                    photo_action={**action,'action':name,'value':photo_id}
                    self.assertEqual(owner(endpoint+'/moderate','POST',photo_action,key)[0],401)
                    self.assertEqual(owner(endpoint+'/moderate','POST',{**photo_action,'confirm':False},server.admin_token)[0],400)
                    code,raw=owner(endpoint+'/moderate','POST',photo_action,server.admin_token)
                    self.assertEqual(code,200,raw)
                    if name=='community_photo_preview':
                        self.assertEqual(json.loads(raw)['photo']['id'],photo_id)
                        self.assertTrue(json.loads(raw)['photo']['jpeg_base64'])
                self.assertEqual(self.request('/api/guest/v1/community/photo/'+photo_id,headers=headers)[0],404)
            poll_action={**action,'action':'community_poll_create','value':{'kind':'movie','title':'Movie night','choices':['A','B']}}
            self.assertEqual(owner(endpoint+'/moderate','POST',poll_action,key)[0],401)
            self.assertEqual(owner(endpoint+'/moderate','POST',{**poll_action,'confirm':False},server.admin_token)[0],400)
            code,raw=owner(endpoint+'/moderate','POST',poll_action,server.admin_token);self.assertEqual(code,200,raw)
            poll_id=json.loads(raw)['poll_id']
            self.assertEqual(self.request('/api/guest/v1/community/poll_vote','POST',json.dumps({'id':poll_id,'choice':'1'}),headers)[0],200)
            for name in ('community_poll_close','community_poll_remove'):
                command={**action,'action':name,'value':poll_id}
                self.assertEqual(owner(endpoint+'/moderate','POST',command,key)[0],401)
                self.assertEqual(owner(endpoint+'/moderate','POST',command,server.admin_token)[0],200)
            self.assertEqual(json.loads(self.request('/api/guest/v1/community/polls',headers=headers)[1])['polls'],[])
            event_action={**action,'action':'community_event_create','value':{'title':'Trail walk','kind':'hike','start':'2026-12-20T09:00-08:00','meeting':'Trailhead','details':''}}
            self.assertEqual(owner(endpoint+'/moderate','POST',event_action,key)[0],401)
            self.assertEqual(owner(endpoint+'/moderate','POST',{**event_action,'confirm':False},server.admin_token)[0],400)
            code,raw=owner(endpoint+'/moderate','POST',event_action,server.admin_token);self.assertEqual(code,200,raw)
            eid=json.loads(raw)['event_id']
            self.assertEqual(self.request('/api/guest/v1/community/event_rsvp','POST',json.dumps({'id':eid,'choice':'going'}),headers)[0],200)
            checkin_action={**action,'action':'community_event_checkins_open','value':eid}
            self.assertEqual(owner(endpoint+'/moderate','POST',checkin_action,key)[0],401)
            self.assertEqual(owner(endpoint+'/moderate','POST',{**checkin_action,'confirm':False},server.admin_token)[0],400)
            self.assertEqual(owner(endpoint+'/moderate','POST',checkin_action,server.admin_token)[0],200)
            self.assertEqual(self.request('/api/guest/v1/community/event_checkin','POST',json.dumps({'id':eid,'choice':'arrive'}),headers)[0],200)
            close_action={**checkin_action,'action':'community_event_checkins_close'}
            self.assertEqual(owner(endpoint+'/moderate','POST',close_action,server.admin_token)[0],200)
            self.assertEqual(self.request('/api/guest/v1/community/event_checkin','POST',json.dumps({'id':eid,'choice':'complete'}),headers)[0],400)
            trail=server.trail_store.import_gpx({'name':'Test route','attribution':'Test fixture','gpx':'<gpx><trk><trkseg><trkpt lat="38.5" lon="-120.5"/><trkpt lat="38.6" lon="-120.4"/></trkseg></trk></gpx>'})
            route_action={**action,'action':'community_event_route_set','value':{'id':eid,'trail_id':trail['id']}}
            self.assertEqual(owner(endpoint+'/moderate','POST',route_action,key)[0],401)
            self.assertEqual(owner(endpoint+'/moderate','POST',{**route_action,'confirm':False},server.admin_token)[0],400)
            self.assertEqual(owner(endpoint+'/moderate','POST',route_action,server.admin_token)[0],200)
            server.trail_store.delete(trail['id'])
            code,raw,_=self.request('/api/guest/v1/community/event_route/'+eid,headers=headers);self.assertEqual(code,200,raw)
            self.assertEqual(json.loads(raw)['route']['name'],'Test route')
            get_action={**action,'action':'community_event_route_get','value':eid}
            self.assertEqual(owner(endpoint+'/moderate','POST',get_action,key)[0],401)
            self.assertEqual(owner(endpoint+'/moderate','POST',get_action,server.admin_token)[0],200)
            self.assertEqual(owner(endpoint+'/moderate','POST',{**get_action,'action':'community_event_route_remove'},server.admin_token)[0],200)
            self.assertEqual(self.request('/api/guest/v1/community/event_route/'+eid,headers=headers)[0],404)
            for name in ('community_event_cancel','community_event_remove'):
                command={**action,'action':name,'value':eid}
                self.assertEqual(owner(endpoint+'/moderate','POST',command,key)[0],401)
                self.assertEqual(owner(endpoint+'/moderate','POST',command,server.admin_token)[0],200)
            self.assertEqual(json.loads(self.request('/api/guest/v1/community/events',headers=headers)[1])['events'],[])
            # E4 management uses the same authenticated owner route, not the guest listener.
            export={**action,'action':'community_export','value':True}
            self.assertEqual(owner(endpoint+'/moderate','POST',export,key)[0],401)
            self.assertEqual(owner(endpoint+'/moderate','POST',{**export,'confirm':False},server.admin_token)[0],400)
            code,raw=owner(endpoint+'/moderate','POST',export,server.admin_token)
            self.assertEqual(code,200,raw); self.assertEqual(json.loads(raw)['export']['posts'][0]['text'],'post')
            preview={**action,'action':'community_retention_preview','value':90}
            self.assertEqual(owner(endpoint+'/moderate','POST',preview,server.admin_token)[0],400)
            self.assertEqual(owner(endpoint+'/moderate','POST',{**enable,'value':False},server.admin_token)[0],200)
            code,raw=owner(endpoint+'/moderate','POST',preview,server.admin_token);self.assertEqual(code,200,raw)
            apply={**action,'action':'community_retention_apply','value':json.loads(raw)['preview']['token']}
            self.assertEqual(owner(endpoint+'/moderate','POST',apply,key)[0],401)
            code,raw=owner(endpoint+'/moderate','POST',apply,server.admin_token);self.assertEqual(code,200,raw)
            self.assertEqual(json.loads(raw)['removed']['posts'],0)
            self.assertEqual(owner(endpoint+'/moderate','POST',enable,server.admin_token)[0],200)
            suspend={**action,'action':'pair_suspend','value':ident}
            self.assertEqual(owner(endpoint+'/moderate','POST',suspend,key)[0],401)
            self.assertEqual(owner(endpoint+'/moderate','POST',suspend,server.admin_token)[0],200)
            self.assertEqual(self.me(key)[0],401)
            self.assertEqual(owner(endpoint+'/moderate','POST',{**suspend,'action':'pair_resume'},server.admin_token)[0],200)
            self.assertEqual(self.me(key)[0],200)
            revoke={'confirm':True,'session_id':sid,'action':'pair_revoke_all'}
            self.assertEqual(owner(endpoint+'/moderate','POST',revoke,server.admin_token)[0],200)
            self.assertEqual(self.me(key)[0],401)
            self.assertEqual(owner('/api/guest/v1/me',token=server.admin_token)[0],404)
            self.assertEqual(owner(endpoint+'/stop','POST',{'confirm':True},server.admin_token)[0],200)
        finally:
            server.shutdown();thread.join(5);server.server_close()
