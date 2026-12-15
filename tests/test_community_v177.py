"""E4 owner management, shared-only export and reviewed retention."""
import json
import unittest
from contextlib import closing
from unittest.mock import patch
import test_community_v176 as fixture
from openrf.request_errors import RequestValidationError


@unittest.skipUnless(fixture.fixture.survival_tls.available(), 'OpenSSL required')
class ManagementTests(unittest.TestCase):
    setUp = fixture.MessageTests.setUp
    start = fixture.MessageTests.start
    request = fixture.MessageTests.request
    invite = fixture.MessageTests.invite
    pair = fixture.MessageTests.pair
    joined = fixture.MessageTests.joined
    action = fixture.MessageTests.action
    login = fixture.MessageTests.login
    call = fixture.MessageTests.call
    people = fixture.MessageTests.people
    api_base = fixture.MessageTests.api_base
    setup_people = fixture.MessageTests.setup_people
    send = fixture.MessageTests.send
    inbox = fixture.MessageTests.inbox

    def owner(self, action, value):
        return self.sharing.moderate(self.session.id, action, value)

    def post(self, text):
        status, raw, _ = self.call('post',self.a,{'text':text})
        self.assertEqual(status,201)
        return json.loads(raw)['id']

    def old(self):
        with closing(self.session.store.connect()) as db, db:
            for table in ('posts','comments','messages'):
                db.execute('UPDATE community_'+table+' SET created_at=?',('2000-01-01T00:00:00+00:00',))

    def test_export_shared_only_and_all_posts(self):
        self.setup_people(); p=self.post('shared marker'); self.post('other post')
        self.call('comment',self.b,{'id':p,'text':'shared comment'})
        self.call('react',self.b,{'id':p,'reaction':'like'})
        m=self.send('private marker'); self.call('report_message',self.b,{'id':m['id']})
        with patch('openrf.community.PAGE_SIZE',1):
            exported=self.owner('community_export',True)['export']
        self.assertEqual(len(exported['posts']),2)
        self.assertEqual(exported['posts'][0]['reactions']['like'],1)
        self.assertEqual(exported['posts'][0]['comments'][0]['text'],'shared comment')
        raw=json.dumps(exported)
        for excluded in ('private marker','secret_hash',self.aid,self.bid,self.a,self.b,'reported_at'):
            self.assertNotIn(excluded,raw)
        self.assertEqual(self.call('community_export',self.a,{'value':True})[0],404)
        self.assertEqual(self.call('export',self.a)[0],404)
        with self.assertRaises(RequestValidationError):self.owner('community_export',1)

    def test_retention_keeps_reports_and_recent_activity(self):
        self.setup_people(); p=self.post('old'); edited=self.post('edited'); commented=self.post('active thread');
        self.call('comment',self.b,{'id':p,'text':'old comment'}); self.call('react',self.b,{'id':p,'reaction':'thanks'})
        old=self.send('old dm'); report=self.send('reported');self.call('report_message',self.b,{'id':report['id']});self.old()
        recent=self.post('recent');self.call('edit',self.a,{'id':edited,'text':'new edit'});self.call('comment',self.b,{'id':commented,'text':'new comment'})
        fresh=self.send('new dm')
        with self.assertRaises(RequestValidationError):self.owner('community_retention_preview',90)
        self.action('community_enable',False)
        preview=self.owner('community_retention_preview',90)['preview']; expected={'posts':1,'comments':1,'reactions':1,'messages':1}
        self.assertEqual(preview['counts'],expected);self.assertEqual(self.owner('community_retention_apply',preview['token'])['removed'],expected)
        with self.assertRaises(RequestValidationError):self.owner('community_retention_apply',preview['token'])
        self.action('community_enable',True)
        self.assertEqual({r['id'] for r in json.loads(self.call('feed',self.a)[1])['posts']},{edited,commented,recent})
        self.assertEqual({r['id'] for r in self.inbox(self.b)['messages']},{report['id'],fresh['id']})
        self.assertEqual(len(self.sharing.status()['pairing']['community']['reports']),1)
        self.sharing.stop(); self.start(); self.action('community_enable',True)
        self.assertEqual({r['id'] for r in self.inbox(self.a)['messages']},{report['id'],fresh['id']})

    def test_preview_stale_and_expired(self):
        self.setup_people(); p=self.post('old');self.old();self.action('community_enable',False)
        for days in (True,0,-1,3651,'90',1.1):
            with self.assertRaises(RequestValidationError):self.owner('community_retention_preview',days)
        preview=self.owner('community_retention_preview',90)['preview'];self.action('community_remove',p)
        with self.assertRaisesRegex(RequestValidationError,'changed'):self.owner('community_retention_apply',preview['token'])
        preview=self.owner('community_retention_preview',90)['preview']
        with patch.object(self.session,'clock',return_value=self.session.clock()+121):
            with self.assertRaises(RequestValidationError):self.owner('community_retention_apply',preview['token'])
        preview=self.owner('community_retention_preview',90)['preview'];self.action('community_enable',True);self.action('community_enable',False)
        with self.assertRaises(RequestValidationError):self.owner('community_retention_apply',preview['token'])
        preview=self.owner('community_retention_preview',90)['preview'];self.sharing.stop();self.start()
        with self.assertRaises(RequestValidationError):self.owner('community_retention_apply',preview['token'])

    def test_summary_privacy_and_scope(self):
        self.setup_people();self.post('shared');self.send('private marker')
        data=self.sharing.status();counts=data['pairing']['community']['counts']
        self.assertEqual(counts,{'posts':1,'comments':0,'reactions':0,'messages':1,'reports':0})
        self.assertNotIn('private marker',json.dumps(data))
        self.assertEqual(self.call('retention_preview',self.a,{'days':90})[0],404)
        with self.assertRaises(RequestValidationError):self.sharing.moderate('stale','community_export',True)
