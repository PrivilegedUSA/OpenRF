"""F3 real HTTPS poll lifecycle."""
import json
import unittest
from urllib.parse import urlencode
from unittest.mock import patch
import test_community_v177 as fixture
from openrf.request_errors import RequestValidationError

@unittest.skipUnless(fixture.fixture.fixture.survival_tls.available(), 'OpenSSL required')
class PollTests(unittest.TestCase):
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
    owner=fixture.ManagementTests.owner
    api_base=fixture.ManagementTests.api_base

    def create(self, title='Movie night', choices=None):
        return self.owner('community_poll_create',{'kind':'movie','title':title,'choices':choices or ['Film A','Film B']})['poll_id']

    def vote(self, pid, key, choice):
        return self.call('poll_vote',key,{'id':pid,'choice':choice})[0]

    def polls(self,key):
        status,raw,_=self.call('polls',key);self.assertEqual(status,200);return json.loads(raw)['polls']

    def test_voting_lifecycle(self):
        self.setup_people();pid=self.create()
        self.assertEqual(self.call('polls')[0],401)
        self.assertEqual(self.vote(pid,self.a,'0'),200)
        self.assertEqual(self.vote(pid,self.a,'0'),200)
        self.assertEqual(self.vote(pid,self.b,'1'),200)
        self.assertEqual(self.polls(self.a)[0]['counts'],[1,1]);self.assertEqual(self.polls(self.a)[0]['my_vote'],0)
        self.assertEqual(self.polls(self.b)[0]['my_vote'],1)
        self.assertEqual(self.vote(pid,self.a,'1'),200)
        self.assertEqual(self.polls(self.b)[0]['counts'],[0,2])
        self.assertEqual(self.vote(pid,self.a,'withdraw'),200)
        self.assertEqual(self.polls(self.a)[0]['counts'],[0,1])
        self.sharing.stop();self.start();self.assertEqual(self.call('polls',self.a)[0],403)
        self.action('community_enable',True);self.assertEqual(self.polls(self.b)[0]['my_vote'],1)
        self.owner('community_poll_close',pid);self.assertTrue(self.polls(self.a)[0]['closed'])
        self.assertEqual(self.vote(pid,self.b,'withdraw'),400)
        self.owner('community_poll_remove',pid);self.assertEqual(self.polls(self.a),[])

    def test_authorization_validation_and_limits(self):
        self.setup_people();pid=self.create()
        self.assertEqual(self.call('community_poll_create',self.a,{'title':'forged'})[0],404)
        for choice in ('2','-1','01','foo'):
            self.assertEqual(self.vote(pid,self.a,choice),400)
        for choices in (['A','a'],['a'],['x'*49,'b'],['a\nb','c']):
            with self.assertRaises(RequestValidationError): self.create(choices=choices)
        with patch('openrf.community_polls.MAX_POLLS',1):
            with self.assertRaises(RequestValidationError):self.create()
        with patch('openrf.community_polls.MAX_VOTES',1):
            self.assertEqual(self.vote(pid,self.a,'0'),200);self.assertEqual(self.vote(pid,self.b,'1'),400);self.assertEqual(self.vote(pid,self.a,'1'),200)
        self.action('community_ungrant',self.bid);self.assertEqual(self.vote(pid,self.b,'0'),403)
        self.action('community_enable',False)
        with self.assertRaises(RequestValidationError):self.create()
        self.owner('community_poll_close',pid)

    def test_browser_and_aggregate_privacy(self):
        self.setup_people();pid=self.create('<script>', ['<b>one','two']);cookie=self.login(self.a);path=self.session.path
        headers={'Cookie':cookie,'Content-Type':'application/x-www-form-urlencoded'};body=urlencode({'id':pid,'choice':'0'})
        self.assertEqual(self.request(path+'community/poll_vote','POST',body,headers)[0],403)
        self.assertEqual(self.request(path+'community/poll_vote','POST',body,{**headers,'Origin':self.origin})[0],303)
        code,raw,_=self.request(path+'polls',headers={'Cookie':cookie});self.assertEqual(code,200);self.assertIn(b'&lt;script&gt;',raw);self.assertIn(b'&lt;b&gt;one',raw);self.assertIn(b'your vote',raw)
        self.assertNotIn(self.aid,json.dumps(self.polls(self.b)))
        host=self.sharing.status()['pairing']['community']['polls'][0];self.assertNotIn('my_vote',host);self.assertNotIn(self.aid,json.dumps(host))
        self.action('pair_revoke',self.aid);self.action('pair_forget',self.aid);self.assertEqual(self.polls(self.b)[0]['counts'],[0,0])
