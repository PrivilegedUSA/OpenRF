"""E2 live HTTPS and additive E1 migration tests."""
import json
import unittest
from contextlib import closing
from urllib.parse import urlencode
from unittest.mock import patch
from openrf.community import Community
import test_community_v174 as fixture

@unittest.skipUnless(fixture.survival_tls.available(), 'OpenSSL required')
class CommunityE2Tests(unittest.TestCase):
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

    def setup_post(self):
        a,b = self.people()
        self.a, self.b = a['key'],b['key']
        self.bid = b['participant']['id']
        self.pid = json.loads(self.call('post',self.a,{'text':'original'})[1])['id']
        self.action('community_grant',self.bid)

    def post(self,key):
        return json.loads(self.call('feed',key)[1])['posts'][0]

    def test_comments_permissions_and_host_removal(self):
        self.setup_post(); d={'id':self.pid,'text':'hello'}
        self.action('community_ungrant',self.bid)
        self.assertEqual(self.call('comment',self.b,d)[0],403)
        self.action('community_grant',self.bid)
        self.assertEqual(self.call('comment',self.b,{**d,'author_id':'fake'})[0],400)
        status,raw,_=self.call('comment',self.b,d);self.assertEqual(status,201)
        c=json.loads(raw);self.assertEqual(c['author_id'],self.bid)
        self.assertEqual(self.post(self.a)['comments'][0]['text'],'hello')
        self.assertEqual(self.call('delete_comment',self.a,{'id':c['id']})[0],400)
        self.assertEqual(self.call('delete_comment',self.b,{'id':c['id']})[0],200)
        c=json.loads(self.call('comment',self.b,d)[1]); self.action('community_enable',False)
        self.action('community_remove_comment',c['id']);self.action('community_enable',True)
        self.assertEqual(self.post(self.a)['comments'],[])

    def test_edit_preserves_author_and_creation(self):
        self.setup_post(); old=self.post(self.a); d={'id':self.pid,'text':'edited'}
        self.assertEqual(self.call('edit',self.b,d)[0],400)
        self.assertEqual(self.call('edit',self.a,d)[0],200)
        now=self.post(self.a);self.assertEqual(now['text'],'edited');self.assertIsNotNone(now['edited_at'])
        for k in ('id','created_at','author_id','author_name'): self.assertEqual(old[k],now[k])

    def test_reactions_unique_and_private_selection(self):
        self.setup_post();d={'id':self.pid,'reaction':'like'}
        for _ in range(2):self.assertEqual(self.call('react',self.a,d)[0],200)
        self.assertEqual(self.post(self.b)['reactions']['like'],1);self.assertIsNone(self.post(self.b)['my_reaction'])
        self.assertEqual(self.call('react',self.b,d)[0],200)
        self.assertEqual(self.call('react',self.a,{**d,'reaction':'thanks'})[0],200)
        self.assertEqual(self.post(self.a)['reactions'],{'like':1,'thanks':1,'support':0})
        self.assertEqual(self.call('react',self.b,{**d,'reaction':'none'})[0],200)
        self.assertIsNone(self.post(self.b)['my_reaction'])
        self.assertEqual(self.post(self.a)['reactions']['like'],0)
        self.assertEqual(self.call('react',self.a,{**d,'reaction':'arbitrary'})[0],400)

    def test_restart_and_cascade(self):
        self.setup_post();self.call('comment',self.b,{'id':self.pid,'text':'saved'});self.call('react',self.b,{'id':self.pid,'reaction':'support'})
        self.sharing.stop();self.start();self.assertEqual(self.call('feed',self.a)[0],403);self.action('community_enable',True)
        self.assertEqual(self.post(self.a)['comments'][0]['text'],'saved');self.assertEqual(self.post(self.b)['my_reaction'],'support')
        self.action('community_remove',self.pid)
        with closing(self.session.store.connect()) as db:
            for table in ('community_comments','community_reactions'):self.assertEqual(db.execute('SELECT count(*) FROM '+table).fetchone()[0],0)
        self.assertEqual(self.call('comment',self.b,{'id':self.pid,'text':'orphan'})[0],400)
        self.assertEqual(self.call('react',self.b,{'id':self.pid,'reaction':'like'})[0],400)

    def test_bounds_and_revocation(self):
        self.setup_post();d={'id':self.pid,'text':'ok'}
        for text in ('','x'*501,'bad\x00','\ud800'):self.assertEqual(self.call('comment',self.b,{**d,'text':text})[0],400)
        with patch('openrf.community.MAX_COMMENTS_PER_POST',1):
            self.assertEqual(self.call('comment',self.b,d)[0],201);self.assertEqual(self.call('comment',self.a,d)[0],400)
        with patch('openrf.community.MAX_REACTIONS_PER_POST',1):
            self.assertEqual(self.call('react',self.a,{'id':self.pid,'reaction':'like'})[0],200)
            self.assertEqual(self.call('react',self.b,{'id':self.pid,'reaction':'like'})[0],400)
            self.assertEqual(self.call('react',self.a,{'id':self.pid,'reaction':'thanks'})[0],200)
        self.action('pair_revoke',self.bid);self.assertEqual(self.call('comment',self.b,d)[0],401)

    def test_browser_forms_and_escaping(self):
        self.setup_post();cookie=self.login(self.a);path=self.session.path
        h={'Cookie':cookie,'Content-Type':'application/x-www-form-urlencoded'};d=urlencode({'id':self.pid,'text':'<script>x</script>'})
        self.assertEqual(self.request(path+'community/comment','POST',d,h)[0],403)
        h['Origin']=self.origin
        self.assertEqual(self.request(path+'community/comment','POST',d,h)[0],303)
        self.assertEqual(self.request(path+'community/edit','POST',urlencode({'id':self.pid,'text':'</textarea><script>x</script>'}),h)[0],303)
        self.assertEqual(self.request(path+'community/react','POST',urlencode({'id':self.pid,'reaction':'like'}),h)[0],303)
        self.assertEqual(self.request(path+'community/comment','POST',d+'&id='+self.pid,h)[0],400)
        status,raw,_=self.request(path,headers={'Cookie':cookie});self.assertEqual(status,200)
        self.assertNotIn(b'<script>',raw);self.assertIn(b'&lt;/textarea&gt;',raw);self.assertIn(b'Delete my comment',raw)

    def test_e1_additive_migration(self):
        self.setup_post(); store=self.session.store
        with closing(store.connect()) as db, db:
            db.execute('ALTER TABLE community_posts DROP COLUMN edited_at')
            db.execute('DROP TABLE community_comments');db.execute('DROP TABLE community_reactions')
        Community(store); Community(store)
        post=self.post(self.a);self.assertEqual(post['text'],'original');self.assertIsNone(post['edited_at']);self.assertEqual(post['comments'],[])
