"""G1 event lifecycle over the isolated real HTTPS participant service."""
import json
import unittest
from urllib.parse import urlencode
from unittest.mock import patch
import test_community_polls_v180 as fixture
from openrf.request_errors import RequestValidationError

@unittest.skipUnless(fixture.fixture.fixture.fixture.survival_tls.available(), 'OpenSSL required')
class EventTests(unittest.TestCase):
    setUp=fixture.PollTests.setUp
    start=fixture.PollTests.start
    request=fixture.PollTests.request
    invite=fixture.PollTests.invite
    pair=fixture.PollTests.pair
    joined=fixture.PollTests.joined
    action=fixture.PollTests.action
    login=fixture.PollTests.login
    call=fixture.PollTests.call
    people=fixture.PollTests.people
    setup_people=fixture.PollTests.setup_people
    owner=fixture.PollTests.owner
    api_base=fixture.PollTests.api_base

    def create(self, **overrides):
        value=dict(title='Trail walk',kind='hike',start='2026-12-20T09:00-08:00',meeting='Trailhead',details='Bring water')
        value.update(overrides)
        return self.owner('community_event_create',value)['event_id']

    def events(self,key):
        status,raw,_=self.call('events',key);self.assertEqual(status,200);return json.loads(raw)['events']

    def rsvp(self,key,eid,choice):
        return self.call('event_rsvp',key,dict(id=eid,choice=choice))[0]

    def test_lifecycle(self):
        self.setup_people();eid=self.create()
        self.assertEqual(self.events(self.a)[0]['start_utc'],'2026-12-20T17:00+00:00')
        self.assertEqual(self.rsvp(self.a,eid,'going'),200)
        self.assertEqual(self.rsvp(self.a,eid,'going'),200)
        self.assertEqual(self.rsvp(self.b,eid,'maybe'),200)
        self.assertEqual(self.events(self.a)[0]['counts'],dict(going=1,maybe=1,declined=0))
        self.assertEqual(self.rsvp(self.a,eid,'declined'),200)
        self.assertEqual(self.rsvp(self.b,eid,'withdraw'),200)
        self.sharing.stop();self.start();self.assertEqual(self.call('events',self.a)[0],403)
        self.action('community_enable',True);self.assertEqual(self.events(self.a)[0]['my_rsvp'],'declined')
        self.owner('community_event_cancel',eid);self.assertTrue(self.events(self.a)[0]['cancelled']);self.assertEqual(self.rsvp(self.a,eid,'going'),400)
        self.owner('community_event_remove',eid);self.assertEqual(self.events(self.a),[])

    def test_validation_access_and_capacity(self):
        self.setup_people();eid=self.create()
        self.assertEqual(self.call('events')[0],401)
        self.assertEqual(self.call('community_event_create',self.a,{'title':'forged'})[0],404)
        for value in ('2026-12-20T09:00','2026-02-30T09:00Z','2026-12-20T09:00+24:00'):
            with self.assertRaises(RequestValidationError):self.create(start=value)
        with self.assertRaises(RequestValidationError):self.create(meeting='')
        with patch('openrf.community_events.MAX_EVENTS',1):
            with self.assertRaises(RequestValidationError):self.create()
        self.assertEqual(self.rsvp(self.a,eid,'arrived'),400)
        self.action('community_ungrant',self.bid);self.assertEqual(self.rsvp(self.b,eid,'going'),403)
        self.action('community_enable',False)
        with self.assertRaises(RequestValidationError):self.create()
        self.owner('community_event_cancel',eid)

    def test_browser_privacy_and_forget(self):
        self.setup_people();eid=self.create(title='<script>',meeting='<b>Trail</b>');cookie=self.login(self.a);path=self.session.path
        headers={'Cookie':cookie,'Content-Type':'application/x-www-form-urlencoded'};body=urlencode(dict(id=eid,choice='going'))
        self.assertEqual(self.request(path+'community/event_rsvp','POST',body,headers)[0],403)
        self.assertEqual(self.request(path+'community/event_rsvp','POST',body,{**headers,'Origin':self.origin})[0],303)
        code,raw,_=self.request(path+'events',headers={'Cookie':cookie});self.assertEqual(code,200);self.assertIn(b'&lt;script&gt;',raw);self.assertIn(b'&lt;b&gt;Trail',raw);self.assertIn(b'Your RSVP: going',raw)
        self.assertNotIn(self.aid,json.dumps(self.events(self.b)))
        host=self.sharing.status()['pairing']['community']['events'][0];self.assertNotIn('my_rsvp',host);self.assertNotIn(self.aid,json.dumps(host))
        self.action('pair_revoke',self.aid);self.action('pair_forget',self.aid);self.assertEqual(self.events(self.b)[0]['counts']['going'],0)
