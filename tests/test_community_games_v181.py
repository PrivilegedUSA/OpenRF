"""F4 real HTTPS invitation consent, isolation, persistence and manual handoff."""
import json
import unittest
from urllib.parse import urlencode
import test_community_v177 as fixture
from unittest.mock import patch

CODE='ORF1 '+'a'*24+' I c'

@unittest.skipUnless(fixture.fixture.fixture.survival_tls.available(), 'OpenSSL required')
class GameTests(unittest.TestCase):
    setUp=fixture.ManagementTests.setUp
    start=fixture.ManagementTests.start
    request=fixture.ManagementTests.request
    invite=fixture.ManagementTests.invite
    pair=fixture.ManagementTests.pair
    joined=fixture.ManagementTests.joined
    action=fixture.ManagementTests.action
    login=fixture.ManagementTests.login
    call=fixture.ManagementTests.call
    people=fixture.ManagementTests.people
    setup_people=fixture.ManagementTests.setup_people
    api_base=fixture.ManagementTests.api_base

    def create(self, code=CODE):
        status,raw,_=self.call('game_invite',self.a,{'peer':self.bid,'code':code})
        self.assertEqual(status,201);return json.loads(raw)['id']

    def listing(self,key):
        status,raw,_=self.call('games',key);self.assertEqual(status,200);return json.loads(raw)['invites']

    def change(self,key,iid,choice):
        return self.call('game_change',key,{'id':iid,'choice':choice})[0]

    def test_consent_and_restart(self):
        self.setup_people();iid=self.create();self.assertEqual(self.create(),iid)
        self.assertEqual(self.call('games')[0],401)
        self.assertEqual(self.listing(self.c),[])
        self.assertIsNone(self.listing(self.b)[0]['code'])
        self.assertEqual(self.change(self.a,iid,'accept'),400)
        self.assertEqual(self.change(self.c,iid,'accept'),400)
        self.assertEqual(self.change(self.b,iid,'accept'),200)
        self.assertEqual(self.listing(self.b)[0]['code'],CODE)
        self.assertEqual(self.listing(self.a)[0]['state'],'accepted')
        self.assertNotIn(CODE,json.dumps(self.sharing.status()))
        self.assertEqual(self.sharing.status()['pairing']['community']['game_invite_count'],1)
        self.sharing.stop();self.start();self.assertEqual(self.call('games',self.a)[0],403)
        self.action('community_enable',True);self.assertEqual(self.listing(self.b)[0]['code'],CODE)
        self.assertEqual(self.change(self.b,iid,'remove'),200);self.assertEqual(self.listing(self.a),[])

    def test_block_revoke_and_forget(self):
        self.setup_people();iid=self.create()
        self.assertEqual(self.call('block',self.b,{'peer':self.aid})[0],200)
        self.assertEqual(self.change(self.b,iid,'accept'),400)
        self.assertEqual(self.call('game_invite',self.a,{'peer':self.bid,'code':CODE})[0],400)
        self.assertEqual(self.call('unblock',self.b,{'peer':self.aid})[0],200)
        self.assertEqual(self.change(self.b,iid,'accept'),200)
        self.action('community_ungrant',self.bid);self.assertIsNone(self.listing(self.a)[0]['code'])
        self.assertEqual(self.call('games',self.b)[0],403)
        self.action('pair_revoke',self.bid);self.action('pair_forget',self.bid)
        self.assertEqual(self.listing(self.a),[])

    def test_bounds_and_transitions(self):
        self.setup_people();iid=self.create()
        for code in ('ORF1 '+'A'*24+' I c', CODE+'\n', CODE.replace(' I ',' M ')):
            self.assertEqual(self.call('game_invite',self.a,{'peer':self.bid,'code':code})[0],400)
        self.assertEqual(self.call('game_invite',self.a,{'peer':self.cid,'code':CODE})[0],400)
        self.assertEqual(self.change(self.b,iid,'cancel'),400)
        self.assertEqual(self.change(self.b,iid,'decline'),200)
        self.assertEqual(self.change(self.b,iid,'accept'),400)
        with patch('openrf.community_games.MAX_SENT',1):
            self.assertEqual(self.call('game_invite',self.a,{'peer':self.bid,'code':CODE.replace('a','b')})[0],400)
        self.assertEqual(self.change(self.a,iid,'remove'),200)
        iid=self.create(CODE.replace('a','b'));self.assertEqual(self.change(self.a,iid,'cancel'),200)
        self.assertEqual(self.change(self.b,iid,'accept'),400)

    def test_browser_consent_and_csrf(self):
        self.setup_people();iid=self.create();cookie=self.login(self.b);path=self.session.path
        headers={'Cookie':cookie,'Content-Type':'application/x-www-form-urlencoded'}
        status,raw,_=self.request(path+'games',headers={'Cookie':cookie});self.assertEqual(status,200)
        self.assertIn(b'Alice &lt;host&gt;',raw);self.assertNotIn(CODE.encode(),raw)
        body=urlencode({'id':iid,'choice':'accept'})
        self.assertEqual(self.request(path+'community/game_change','POST',body,headers)[0],403)
        status,_,response=self.request(path+'community/game_change','POST',body,{**headers,'Origin':self.origin});self.assertEqual(status,303);self.assertEqual(response['Location'],path+'games')
        self.assertIn(CODE.encode(),self.request(path+'games',headers={'Cookie':cookie})[1])
        self.assertIn(b'Game invitations',self.request(path,headers={'Cookie':cookie})[1])
