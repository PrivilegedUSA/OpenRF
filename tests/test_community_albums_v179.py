"""F2 loopback HTTPS album authorization and lifecycle."""
import json
import unittest
from urllib.parse import urlencode
from unittest.mock import patch
import test_community_media_v178 as fixture
from openrf import community_media

@unittest.skipUnless(fixture.fixture.fixture.fixture.survival_tls.available() and community_media.available(), 'OpenSSL and Pillow required')
class AlbumTests(unittest.TestCase):
    setUp=fixture.MediaTests.setUp
    start=fixture.MediaTests.start
    request=fixture.MediaTests.request
    invite=fixture.MediaTests.invite
    pair=fixture.MediaTests.pair
    joined=fixture.MediaTests.joined
    action=fixture.MediaTests.action
    login=fixture.MediaTests.login
    call=fixture.MediaTests.call
    setup_people=fixture.MediaTests.setup_people
    people=fixture.MediaTests.people
    owner=fixture.MediaTests.owner
    post=fixture.MediaTests.post
    upload=fixture.MediaTests.upload
    read=fixture.MediaTests.read
    api_base=fixture.MediaTests.api_base

    def create(self,title='Camp'):
        code,raw,_=self.call('album_create',self.a,{'title':title})
        self.assertEqual(code,201)
        return json.loads(raw)['id']

    def photo(self):
        p=self.post('photo');code,raw,_=self.upload(p,fixture.photo_bytes());self.assertEqual(code,201)
        return p,json.loads(raw)['id']

    def albums(self,key):
        code,raw,_=self.call('albums',key);self.assertEqual(code,200);return json.loads(raw)['albums']

    def test_permissions_and_persistence(self):
        self.setup_people();aid=self.create();p,photo=self.photo();data={'id':aid,'photo':photo}
        self.assertEqual(self.call('albums')[0],401)
        self.assertEqual(self.call('album_add',self.a,data)[0],400)
        self.owner('community_photo_approve',photo)
        self.assertEqual(self.call('album_add',self.b,data)[0],403)
        self.assertEqual(self.call('album_add',self.a,data)[0],200)
        self.assertEqual(self.call('album_add',self.a,data)[0],200)
        self.assertEqual(self.albums(self.b)[0]['photos'],[photo])
        self.assertEqual(self.call('album_delete',self.b,{'id':aid})[0],403)
        self.assertEqual(self.call('album_remove_photo',self.b,data)[0],403)
        self.sharing.stop();self.start();self.assertEqual(self.call('albums',self.a)[0],403)
        self.action('community_enable',True);self.assertEqual(self.albums(self.b)[0]['photos'],[photo])
        self.action('community_ungrant',self.bid);self.assertEqual(self.call('albums',self.b)[0],403)
        self.assertEqual(self.call('album_remove_photo',self.a,data)[0],200);self.assertEqual(self.albums(self.a)[0]['photos'],[])
        self.assertEqual(self.read(photo,self.a)[0],200)

    def test_cleanup_and_host_remove(self):
        self.setup_people();aid=self.create();p,photo=self.photo();self.owner('community_photo_approve',photo)
        self.call('album_add',self.a,{'id':aid,'photo':photo});self.owner('community_remove',p)
        self.assertEqual(self.albums(self.a)[0]['photos'],[])
        p,photo=self.photo();self.owner('community_photo_approve',photo);self.call('album_add',self.a,{'id':aid,'photo':photo})
        self.owner('community_album_remove',aid);self.assertEqual(self.albums(self.a),[]);self.assertEqual(self.read(photo,self.a)[0],200)

    def test_browser_and_limits(self):
        self.setup_people();aid=self.create('<script>');p,photo=self.photo();self.owner('community_photo_approve',photo)
        cookie=self.login(self.a);path=self.session.path;headers={'Cookie':cookie,'Content-Type':'application/x-www-form-urlencoded'}
        body=urlencode({'id':aid,'photo':photo})
        self.assertEqual(self.request(path+'community/album_add','POST',body,headers)[0],403)
        self.assertEqual(self.request(path+'community/album_add','POST',body,{**headers,'Origin':self.origin})[0],303)
        code,raw,_=self.request(path+'albums',headers={'Cookie':cookie});self.assertEqual(code,200);self.assertIn(b'&lt;script&gt;',raw);self.assertIn(b'Start slideshow',raw)
        code,raw,_=self.request(path+'albums?id='+aid+'&slide=0',headers={'Cookie':cookie});self.assertEqual(code,200);self.assertIn(photo.encode(),raw)
        self.assertEqual(self.request(path+'albums?id='+aid+'&slide=1',headers={'Cookie':cookie})[0],400)
        with patch('openrf.community_albums.MAX_ALBUMS',1):
            self.assertEqual(self.call('album_create',self.a,{'title':'full'})[0],400)
        for title in ('','x'*81,'bad\nname'):
            self.assertEqual(self.call('album_create',self.a,{'title':title})[0],400)
