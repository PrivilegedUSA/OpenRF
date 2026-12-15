"""G3 explicit attendance over isolated HTTPS."""
import json
import unittest
from contextlib import closing
from urllib.parse import urlencode
from unittest.mock import patch
from openrf.survival_tls import available
from openrf.request_errors import RequestValidationError
import test_community_events_v183 as fixture

@unittest.skipUnless(available(), 'OpenSSL required')
class CheckinTests(unittest.TestCase):
    for name in ('setUp','start','request','invite','pair','joined','action','login','call','people','setup_people','owner','create','events','rsvp'):
        locals()[name]=getattr(fixture.EventTests,name)
    api_base=fixture.EventTests.api_base

    def checkin(self,key,eid,choice):
        return self.call('event_checkin',key,dict(id=eid,choice=choice))[0]

    def host(self):
        return self.sharing.status()['pairing']['community']['events'][0]

    def test_lifecycle_privacy_restart(self):
        self.setup_people();eid=self.create()
        self.assertEqual(self.rsvp(self.a,eid,'going'),200)
        self.assertIsNone(self.events(self.a)[0]['my_checkin']);self.assertEqual(self.host()['attendance'],[])
        self.assertEqual(self.checkin(self.a,eid,'arrive'),400)
        self.owner('community_event_checkins_open',eid)
        self.assertEqual(self.checkin(self.a,eid,'complete'),400)
        self.assertEqual(self.checkin(self.a,eid,'arrive'),200)
        arrival=self.events(self.a)[0]['my_checkin']['arrived_at']
        self.assertEqual(self.checkin(self.a,eid,'arrive'),200)
        self.assertEqual(self.events(self.a)[0]['my_checkin']['arrived_at'],arrival)
        self.assertEqual(self.checkin(self.a,eid,'complete'),200)
        own=self.events(self.a)[0]['my_checkin'];self.assertIsNotNone(own['completed_at'])
        other=self.events(self.b)[0];self.assertIsNone(other['my_checkin']);self.assertNotIn('attendance',other)
        self.assertEqual(self.host()['attendance'],[dict(name='Alice <host>',**own,access_active=True)])
        self.sharing.stop();self.start();self.assertEqual(self.call('events',self.a)[0],403);self.action('community_enable',True)
        self.assertTrue(self.events(self.a)[0]['checkins_open']);self.assertEqual(self.events(self.a)[0]['my_checkin'],own)
        self.owner('community_event_checkins_close',eid);self.assertEqual(self.checkin(self.b,eid,'arrive'),400)
        self.assertEqual(self.checkin(self.a,eid,'withdraw'),200);self.assertEqual(self.host()['attendance'],[])

    def test_browser_permissions_and_cancel(self):
        self.setup_people();eid=self.create();self.owner('community_event_checkins_open',eid)
        self.assertEqual(self.checkin(None,eid,'arrive'),401)
        self.assertEqual(self.call('event_checkin',self.a,dict(id=eid,choice='arrive',participant=self.bid))[0],400)
        self.assertEqual(self.call('community_event_checkins_open',self.a,dict(id=eid))[0],404)
        cookie=self.login(self.a);path=self.session.path;headers={'Cookie':cookie,'Content-Type':'application/x-www-form-urlencoded'}
        body=urlencode(dict(id=eid,choice='arrive'))
        self.assertEqual(self.request(path+'community/event_checkin','POST',body,headers)[0],403)
        code,_,response=self.request(path+'community/event_checkin','POST',body,{**headers,'Origin':self.origin});self.assertEqual(code,303);self.assertEqual(response['Location'],path+'events')
        code,page,_=self.request(path+'events',headers={'Cookie':cookie});self.assertEqual(code,200);self.assertIn(b'Report completion',page);self.assertIn(b'No location is collected',page)
        self.action('community_ungrant',self.aid);self.assertEqual(self.checkin(self.a,eid,'complete'),403);self.assertFalse(self.host()['attendance'][0]['access_active'])
        self.action('community_grant',self.aid);self.owner('community_event_cancel',eid)
        self.assertFalse(self.events(self.a)[0]['checkins_open']);self.assertEqual(self.checkin(self.a,eid,'complete'),400)
        with self.assertRaises(RequestValidationError):self.owner('community_event_checkins_open',eid)
        self.assertEqual(self.checkin(self.a,eid,'withdraw'),200)

    def test_capacity_forget_and_cleanup(self):
        self.setup_people();eid=self.create();self.owner('community_event_checkins_open',eid)
        with patch('openrf.community_events.MAX_RSVPS',1):
            self.assertEqual(self.checkin(self.a,eid,'arrive'),200);self.assertEqual(self.checkin(self.b,eid,'arrive'),400);self.assertEqual(self.checkin(self.a,eid,'complete'),200)
        self.action('pair_revoke',self.aid);self.action('pair_forget',self.aid);self.assertEqual(self.host()['attendance'],[])
        self.assertEqual(self.checkin(self.b,eid,'arrive'),200)
        self.owner('community_event_remove',eid)
        with closing(self.session.store.connect()) as db:
            for table in ('community_event_windows','community_event_checkins'):
                self.assertEqual(db.execute('SELECT count(*) FROM '+table).fetchone()[0],0)
        self.assertEqual(self.checkin(self.b,eid,'arrive'),400)
