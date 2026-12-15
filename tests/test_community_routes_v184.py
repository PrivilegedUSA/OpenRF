"""G2 real HTTPS shared trail snapshot and access checks."""
import json
import unittest
from contextlib import closing
from openrf.offline_trails import parse_gpx
from openrf.request_errors import RequestValidationError
from openrf.survival_tls import available
import test_community_events_v183 as fixture

@unittest.skipUnless(available(), 'OpenSSL required')
class SharedRouteTests(unittest.TestCase):
    for name in ('setUp','start','request','invite','pair','joined','action','login','call','people','setup_people','owner','create','events'):
        locals()[name]=getattr(fixture.EventTests,name)
    api_base=fixture.EventTests.api_base
    trail={'id':99,'name':'Ridge <walk>','attribution':'Self & group','segments':[[[-120.5,38.5],[-120.4,38.6]],[[-120.3,38.7],[-120.2,38.8]]], 'private':'do not share'}

    def attach(self,eid,trail=None):
        return self.owner('community_event_route_set',{'id':eid,'trail':trail or self.trail})

    def test_snapshot_and_download(self):
        self.setup_people();eid=self.create();self.attach(eid)
        endpoint='event_route/'+eid
        self.assertEqual(self.call(endpoint)[0],401)
        meta=self.events(self.a)[0]['route'];self.assertNotIn('segments',meta);self.assertNotIn('id',meta)
        status,raw,headers=self.call(endpoint,self.a);self.assertEqual(status,200);self.assertEqual(headers['Cache-Control'],'no-store')
        route=json.loads(raw)['route'];self.assertEqual(route['segments'],self.trail['segments']);self.assertNotIn('private',route);self.assertNotIn('id',route)
        cookie=self.login(self.a);path=self.session.path
        status,page,_=self.request(path+'events',headers={'Cookie':cookie});self.assertEqual(status,200);self.assertIn(b'Ridge &lt;walk&gt;',page);self.assertIn(b'Download GPX',page)
        status,raw,headers=self.request(path+'community/'+endpoint,headers={'Cookie':cookie});self.assertEqual(status,200);self.assertIn('attachment',headers['Content-Disposition']);self.assertEqual(parse_gpx(raw.decode())['segments'],self.trail['segments'])
        self.action('community_ungrant',self.bid);self.assertEqual(self.call(endpoint,self.b)[0],403)
        self.sharing.stop();self.start();self.assertEqual(self.call(endpoint,self.a)[0],403);self.action('community_enable',True);self.assertEqual(json.loads(self.call(endpoint,self.a)[1])['route'],route)
        self.owner('community_event_cancel',eid);self.assertEqual(self.call(endpoint,self.a)[0],404);self.assertNotIn('route',self.events(self.a)[0]);self.assertEqual(self.owner('community_event_route_get',eid)['route'],route)
        self.owner('community_event_remove',eid)
        with closing(self.session.store.connect()) as db:self.assertEqual(db.execute('SELECT count(*) FROM community_event_routes').fetchone()[0],0)

    def test_route_validation_and_replacement(self):
        self.setup_people();eid=self.create();gathering=self.create(kind='gathering')
        with self.assertRaises(RequestValidationError):self.attach(gathering)
        for segments in ([],[[[0,0]]],[[[0,0],[181,0]]],[[[0,0],[0,float('nan')]]],[[[False,0],[0,1]]],[[[0,0],[0,1]]]*101,[[[0,0]]*5001]):
            with self.assertRaises(RequestValidationError):self.attach(eid,{**self.trail,'segments':segments})
        self.attach(eid);self.attach(eid,{**self.trail,'name':'Updated'});self.assertEqual(next(e for e in self.events(self.a) if e['id']==eid)['route']['name'],'Updated')
        self.action('community_enable',False)
        with self.assertRaises(RequestValidationError):self.attach(eid)
        self.owner('community_event_route_remove',eid);self.action('community_enable',True);self.assertEqual(self.call('event_route/'+eid,self.a)[0],404)
        self.assertEqual(self.call('event_route/'+eid,self.a,{'route':self.trail})[0],404)
