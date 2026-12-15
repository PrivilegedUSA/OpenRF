"""E3 direct-message authorization and reporting over loopback HTTPS."""
import json
import unittest
from urllib.parse import urlencode
from unittest.mock import patch
import test_community_v174 as fixture

@unittest.skipUnless(fixture.survival_tls.available(), 'OpenSSL required')
class MessageTests(unittest.TestCase):
    setUp = fixture.CommunityTests.setUp
    start = fixture.CommunityTests.start
    request = fixture.CommunityTests.request
    invite = fixture.CommunityTests.invite
    pair = fixture.CommunityTests.pair
    joined = fixture.CommunityTests.joined
    action = fixture.CommunityTests.action
    login = fixture.CommunityTests.login
    call = fixture.CommunityTests.call
    people = fixture.CommunityTests.people
    api_base = fixture.CommunityTests.api_base

    def setup_people(self):
        a,b=self.people(); c=self.joined('Third')
        self.a,self.b,self.c=[p['key'] for p in (a,b,c)]
        self.aid,self.bid,self.cid=[p['participant']['id'] for p in (a,b,c)]
        for ident in (self.bid,self.cid): self.action('community_grant',ident)

    def send(self,text='private marker'):
        status, raw,_=self.call('send_message',self.a,{'peer':self.bid,'text':text})
        self.assertEqual(status,201); return json.loads(raw)

    def inbox(self,key):
        status,raw,_=self.call('messages',key);self.assertEqual(status,200);return json.loads(raw)

    def test_isolation_and_identity(self):
        self.setup_people(); m=self.send(); self.assertEqual(m['sender'],self.aid)
        self.assertEqual(self.inbox(self.a)['messages'],[m]); self.assertEqual(self.inbox(self.b)['messages'],[m]);self.assertEqual(self.inbox(self.c)['messages'],[])
        self.assertNotIn('private marker',json.dumps(self.sharing.status())); self.assertNotIn(b'private marker',self.call('feed',self.b)[1])
        self.assertEqual(self.call('messages')[0],401)
        self.assertEqual(self.call('send_message',self.a,{'peer':self.bid,'text':'x','sender':self.cid})[0],400)
        self.assertEqual(self.call('send_message',self.a,{'peer':self.aid,'text':'x'})[0],400)

    def test_recipient_permissions_and_restart(self):
        self.setup_people();m=self.send();self.action('community_ungrant',self.bid)
        self.assertEqual(self.call('messages',self.b)[0],403)
        self.assertEqual(self.call('send_message',self.a,{'peer':self.bid,'text':'x'})[0],400)
        self.action('community_grant',self.bid);self.sharing.stop();self.start()
        self.assertEqual(self.call('messages',self.a)[0],403);self.action('community_enable',True)
        self.assertEqual(self.inbox(self.b)['messages'],[m]);self.action('pair_revoke',self.bid)
        self.assertEqual(self.call('messages',self.b)[0],401);self.assertEqual(self.call('send_message',self.a,{'peer':self.bid,'text':'x'})[0],400)

    def test_blocking(self):
        self.setup_people();self.send(); self.assertEqual(self.call('block',self.b,{'peer':self.aid})[0],200)
        for key,peer in ((self.a,self.bid),(self.b,self.aid)):self.assertEqual(self.call('send_message',key,{'peer':peer,'text':'x'})[0],400)
        self.assertEqual(self.inbox(self.a)['blocked'],[]);self.assertEqual(self.inbox(self.b)['blocked'],[self.aid])
        self.sharing.stop();self.start();self.action('community_enable',True)
        self.assertEqual(self.call('send_message',self.a,{'peer':self.bid,'text':'x'})[0],400)
        self.assertEqual(self.call('unblock',self.b,{'peer':self.aid})[0],200);self.send()

    def test_reporting_and_moderation(self):
        self.setup_people();m=self.send();d={'id':m['id']}
        for key in (self.a,self.c):self.assertEqual(self.call('report_message',key,d)[0],400)
        for _ in range(2):self.assertEqual(self.call('report_message',self.b,d)[0],200)
        self.assertEqual(len(self.sharing.status()['pairing']['community']['reports']),1)
        self.assertEqual(self.call('delete_message',self.a,d)[0],400)
        self.action('community_enable',False);self.action('community_remove_reported_message',m['id']);self.action('community_enable',True)
        self.assertEqual(self.inbox(self.a)['messages'],[])
        m=self.send(); self.call('report_message',self.b,{'id':m['id']});self.action('community_dismiss_report',m['id']);self.assertEqual(self.inbox(self.b)['messages'],[m])
        self.assertEqual(self.call('delete_message',self.b,{'id':m['id']})[0],400);self.assertEqual(self.call('delete_message',self.a,{'id':m['id']})[0],200)

    def test_bounds_and_paging(self):
        self.setup_people();m=self.send()
        with patch('openrf.community_messages.MAX_MESSAGES',1): self.assertEqual(self.call('send_message',self.a,{'peer':self.bid,'text':'x'})[0],400)
        for text in ('','x'*1001,'\x00','\ud800'):self.assertEqual(self.call('send_message',self.a,{'peer':self.bid,'text':text})[0],400)
        self.send('second')
        with patch('openrf.community_messages.PAGE',1):
            page=self.inbox(self.b);self.assertIsNotNone(page['next_before']);status,raw,_=self.call('messages?before='+page['next_before'],self.b);self.assertEqual(status,200);self.assertEqual(json.loads(raw)['messages'],[m])

    def test_browser(self):
        self.setup_people();cookie=self.login(self.a);path=self.session.path
        headers={'Cookie':cookie,'Content-Type':'application/x-www-form-urlencoded'};d=urlencode({'peer':self.bid,'text':'<script>private</script>'})
        self.assertEqual(self.request(path+'community/send_message','POST',d,headers)[0],403)
        headers['Origin']=self.origin
        self.assertEqual(self.request(path+'community/send_message','POST',d,headers)[0],303)
        status,raw,_=self.request(path+'messages',headers={'Cookie':cookie});self.assertEqual(status,200);self.assertIn(b'&lt;script&gt;private',raw);self.assertNotIn(b'<script>',raw)
        self.assertEqual(self.request(path+'community/send_message','POST',d+'&peer='+self.cid,headers)[0],400)
