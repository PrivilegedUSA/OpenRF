"""E1 integration checks on real loopback HTTPS."""
import json
import unittest
from urllib.parse import urlencode
from unittest.mock import patch
from openrf import survival_tls
import test_guest_security_v168 as fixture

@unittest.skipUnless(survival_tls.available(), 'OpenSSL required')
class CommunityTests(unittest.TestCase):
    setUp = fixture.GuestSecurityTests.setUp
    start = fixture.GuestSecurityTests.start
    request = fixture.GuestSecurityTests.request
    invite = fixture.GuestSecurityTests.invite
    pair = fixture.GuestSecurityTests.pair
    joined = fixture.GuestSecurityTests.joined
    action = fixture.GuestSecurityTests.action
    login = fixture.GuestSecurityTests.login
    me = fixture.GuestSecurityTests.me
    api_base = '/api/guest/v1/community/'

    def call(self, action, key=None, data=None):
        headers = {'Authorization':'Bearer '+key} if key else {}
        if data is not None: headers['Content-Type']='application/json'
        return self.request(self.api_base+action, 'POST' if data is not None else 'GET', json.dumps(data) if data is not None else None,headers)

    def people(self):
        self.start(); a=self.joined('Alice <host>'); b=self.joined('Bob')
        self.action('community_grant',a['participant']['id']); self.action('community_enable',True)
        return a,b

    def test_default_off_and_restart(self):
        self.start(); a=self.joined(); k=a['key']; ident=a['participant']['id']
        self.assertEqual(self.call('feed')[0],401)
        self.assertEqual(self.call('feed',k)[0],403)
        self.action('community_grant',ident); self.assertEqual(self.call('feed',k)[0],403)
        self.action('community_enable',True)
        self.assertIn('community:feed',json.loads(self.me(k)[1])['permissions'])
        self.assertEqual(self.call('post',k,{'text':'Hello'})[0],201)
        self.sharing.stop(); self.start(); self.assertEqual(self.call('feed',k)[0],403)
        self.action('community_enable',True)
        self.assertEqual(json.loads(self.call('feed',k)[1])['posts'][0]['text'],'Hello')
        self.action('community_ungrant',ident); self.assertEqual(self.call('feed',k)[0],403); self.assertEqual(self.me(k)[0],200)

    def test_author_and_delete(self):
        a,b=self.people(); k=a['key']; other=b['key']
        self.assertEqual(self.call('post',k,{'text':'a','author_id':b['participant']['id']})[0],400)
        status,raw,_=self.call('post',k,{'text':'Hello'}); self.assertEqual(status,201)
        p=json.loads(raw); self.assertEqual(p['author_id'],a['participant']['id']); self.assertEqual(p['author_name'],'Alice <host>')
        self.assertEqual(self.call('feed',other)[0],403)
        self.action('community_grant',b['participant']['id'])
        self.assertEqual(self.call('delete',other,{'id':p['id']})[0],400)
        self.assertEqual(self.call('delete',k,{'id':p['id']})[0],200)
        p=json.loads(self.call('post',other,{'text':'Second'})[1]);self.action('community_remove',p['id'])
        self.assertEqual(json.loads(self.call('feed',k)[1])['posts'],[])

    def test_browser_escaping_and_csrf(self):
        a,b=self.people(); cookie=self.login(a['key']); path=self.session.path
        headers={'Cookie':cookie,'Content-Type':'application/x-www-form-urlencoded'}
        body=urlencode({'text':'<script>alert(1)</script>\r\nHello'})
        self.assertEqual(self.request(path+'community/post','POST',body,headers)[0],403)
        self.assertEqual(self.request(path+'community/post','POST',body,{**headers,'Origin':self.origin})[0],303)
        status,raw,h=self.request(path,headers={'Cookie':cookie}); self.assertEqual(status,200)
        self.assertIn(b'&lt;script&gt;',raw);self.assertNotIn(b'<script>',raw);self.assertIn(b'Alice &lt;host&gt;',raw)
        self.assertIn('no-store',h['Cache-Control']); self.assertIn("default-src 'none'",h['Content-Security-Policy'])
        self.assertEqual(self.request(self.api_base+'feed',headers={'Cookie':cookie})[0],401)
        self.action('pair_suspend',a['participant']['id']); self.assertEqual(self.call('feed',a['key'])[0],401)
        self.assertNotIn(b'&lt;script&gt;',self.request(path,headers={'Cookie':cookie})[1])

    def test_limits_and_paging(self):
        a,b=self.people(); k=a['key']; ident=a['participant']['id']
        for text in ('','x'*1001,'x\x00y','\ud800'):
            self.assertEqual(self.call('post',k,{'text':text})[0],400)
        with patch('openrf.community.MAX_PER_AUTHOR',2):
            self.assertEqual(self.call('post',k,{'text':'one'})[0],201)
            self.assertEqual(self.call('post',k,{'text':'two'})[0],201)
            self.assertEqual(self.call('post',k,{'text':'three'})[0],400)
        with patch('openrf.community.MAX_POSTS',2):
            self.action('community_grant',b['participant']['id']);self.assertEqual(self.call('post',b['key'],{'text':'three'})[0],400)
        with patch('openrf.community.PAGE_SIZE',1):
            r=json.loads(self.call('feed',k)[1]);self.assertEqual(r['posts'][0]['text'],'two')
            r=json.loads(self.call('feed?before='+r['next_before'],k)[1]);self.assertEqual(r['posts'][0]['text'],'one');self.assertIsNone(r['next_before'])
        self.assertEqual(self.call('feed?before=0',k)[0],400)
        self.action('pair_revoke',ident); self.assertEqual(self.call('post',k,{'text':'no'})[0],401)

    def test_isolation_and_recovery(self):
        a,b=self.people(); key=a['key']; ident=a['participant']['id']
        self.assertEqual(self.request('/api/system/status',headers={'Authorization':'Bearer '+key})[0],404)
        self.assertEqual(self.call('post',key,{'text':'retained'})[0],201)
        invite=self.action('pair_recover',ident)['invitation']['code']; self.assertEqual(self.call('feed',key)[0],401)
        recovered=json.loads(self.pair(invite)[1]);self.assertEqual(recovered['participant']['id'],ident)
        self.assertEqual(json.loads(self.call('feed',recovered['key'])[1])['posts'][0]['text'],'retained')
        self.action('community_enable',False);self.assertEqual(self.call('feed',recovered['key'])[0],403)
