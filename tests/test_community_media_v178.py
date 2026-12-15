"""F1: real loopback guest photo upload, approval, cleanup and limits."""
import base64
from contextlib import closing
from io import BytesIO
import json
import unittest
from unittest.mock import patch
from openrf import community_media
from openrf.request_errors import RequestValidationError
import test_community_v177 as fixture


def photo_bytes(fmt='PNG', size=(40,30)):
    from PIL import Image, PngImagePlugin
    im = Image.new('RGB',size,'blue')
    buf=BytesIO()
    if fmt=='PNG':
        info=PngImagePlugin.PngInfo();info.add_text('location','private location')
        im.save(buf,format=fmt,pnginfo=info)
    else:
        exif=Image.Exif();exif[270]='private location';im.save(buf,format=fmt,exif=exif)
    return buf.getvalue()


@unittest.skipUnless(fixture.fixture.fixture.survival_tls.available(), 'OpenSSL required')
class MediaTests(unittest.TestCase):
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
    post=fixture.ManagementTests.post
    api_base=fixture.ManagementTests.api_base

    def upload(self, post, raw, key=None, mime='image/png'):
        return self.request(self.api_base+'upload/'+post,'POST',raw,{'Authorization':'Bearer '+(key or self.a),'Content-Type':mime})

    def read(self, ident, key):
        return self.call('photo/'+ident,key)

    def test_optional_unavailable(self):
        self.setup_people();p=self.post('text remains')
        with patch('openrf.community_media.available',return_value=False):
            self.assertEqual(self.upload(p,b'not read')[0],503)
            self.assertFalse(json.loads(self.call('photos',self.a)[1])['upload_available'])
            self.assertEqual(self.call('feed',self.a)[0],200)

    @unittest.skipUnless(community_media.available(),'Pillow required')
    def test_review_privacy_and_restart(self):
        from PIL import Image
        self.setup_people();p=self.post('caption');raw=photo_bytes('JPEG',(1800,1200))
        self.assertEqual(self.upload(p,raw,self.b,'image/jpeg')[0],400)
        status,body,_=self.upload(p,raw,mime='image/jpeg');self.assertEqual(status,201)
        f=json.loads(body);ident=f['id'];self.assertFalse(f['approved']);self.assertEqual(f['width'],1280)
        self.assertEqual(self.read(ident,self.b)[0],404);self.assertEqual(self.call('photos',self.b)[1],b'{"photos": [], "upload_available": true}')
        self.assertEqual(self.read(ident,self.a)[0],200);self.assertEqual(self.call('photo/'+ident)[0],401)
        preview=base64.b64decode(self.owner('community_photo_preview',ident)['photo']['jpeg_base64'])
        with Image.open(BytesIO(preview)) as im:
            self.assertEqual(im.format,'JPEG');self.assertFalse(im.getexif());self.assertNotIn('icc_profile',im.info)
        self.assertNotIn(b'private location',preview)
        self.assertEqual(self.call('community_photo_approve',self.a,{'id':ident})[0],404)
        self.owner('community_photo_approve',ident)
        status,data,h=self.read(ident,self.b);self.assertEqual(status,200);self.assertEqual(data,preview);self.assertEqual(h['Content-Type'],'image/jpeg');self.assertEqual(h['Cache-Control'],'no-store')
        self.sharing.stop();self.start();self.assertEqual(self.read(ident,self.b)[0],403)
        self.action('community_enable',True);self.assertEqual(self.read(ident,self.b)[0],200)
        self.action('community_ungrant',self.bid);self.assertEqual(self.read(ident,self.b)[0],403)
        self.assertEqual(self.call('delete_photo',self.a,{'id':ident})[0],200);self.assertEqual(self.read(ident,self.a)[0],404)

    @unittest.skipUnless(community_media.available(),'Pillow required')
    def test_browser_multipart_large_and_origin(self):
        from PIL import Image
        import random
        self.setup_people();p=self.post('browser');cookie=self.login(self.a);path=self.session.path
        # Random pixels ensure body exceeds the inherited header read budget.
        im=Image.frombytes('RGB',(256,256),random.Random(1).randbytes(256*256*3));b=BytesIO();im.save(b,format='PNG');raw=b.getvalue()
        boundary='----OpenRFTest';body=(f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="x.png"\r\nContent-Type: image/png\r\n\r\n'.encode()+raw+f'\r\n--{boundary}--\r\n'.encode())
        headers={'Cookie':cookie,'Content-Type':'multipart/form-data; boundary='+boundary}
        self.assertEqual(self.request(path+'community/upload/'+p,'POST',b'x',headers)[0],403)
        headers['Origin']=self.origin
        self.assertEqual(self.request(path+'community/upload/'+p,'POST',body,headers)[0],303)
        f=json.loads(self.call('photos',self.a)[1])['photos'][0];url=path+'community/photo/'+f['id']
        status,html,h=self.request(path,headers={'Cookie':cookie});self.assertEqual(status,200);self.assertIn(url.encode(),html);self.assertIn("img-src 'self'",h['Content-Security-Policy'])
        self.assertEqual(self.request(url,headers={'Cookie':cookie})[0],200)
        self.assertEqual(self.request(url)[0],401)
        self.assertEqual(self.request(url,headers={'Cookie':self.login(self.b)})[0],404)

    @unittest.skipUnless(community_media.available(),'Pillow required')
    def test_limits_and_cleanup(self):
        self.setup_people();p=self.post('one');q=self.post('two');raw=photo_bytes()
        for invalid in (b'<svg/>',raw[:20],photo_bytes(size=(4000,2100))):
            self.assertEqual(self.upload(p,invalid)[0],400)
        with patch('openrf.community_media.MAX_UPLOAD',10):
            self.assertEqual(self.upload(p,raw)[0],400)
        with patch('openrf.community_media.MAX_PER_AUTHOR',1):
            f=json.loads(self.upload(p,raw)[1]);self.assertEqual(self.upload(q,raw)[0],400)
        self.assertEqual(self.upload(p,raw)[0],400)
        self.assertEqual(self.call('delete_photo',self.b,{'id':f['id']})[0],400)
        self.action('community_remove',p);self.assertEqual(self.read(f['id'],self.a)[0],404)
        f=json.loads(self.upload(q,raw)[1]);self.owner('community_photo_remove',f['id'])
        with self.assertRaises(RequestValidationError):self.owner('community_photo_approve',f['id'])
        f=json.loads(self.upload(q,raw)[1]);self.assertEqual(self.call('delete',self.a,{'id':q})[0],200);self.assertEqual(self.read(f['id'],self.a)[0],404)

    @unittest.skipUnless(community_media.available(),'Pillow required')
    def test_retention_and_export(self):
        self.setup_people();p=self.post('old');f=json.loads(self.upload(p,photo_bytes())[1]);q=self.post('recent photo');g=json.loads(self.upload(q,photo_bytes())[1]);self.owner('community_photo_approve',f['id'])
        with closing(self.session.store.connect()) as db,db:
            db.execute("UPDATE community_posts SET created_at='2000-01-01T00:00:00+00:00'")
            db.execute("UPDATE community_photos SET created_at='2000-01-01T00:00:00+00:00' WHERE id=?",(f['id'],))
        exported=json.dumps(self.owner('community_export',True)['export']);self.assertNotIn(f['id'],exported);self.assertNotIn(g['id'],exported)
        self.action('community_enable',False);preview=self.owner('community_retention_preview',90)['preview'];self.assertEqual(preview['counts']['photos'],1);self.assertEqual(preview['counts']['posts'],1)
        self.owner('community_retention_apply',preview['token']);self.action('community_enable',True)
        self.assertEqual(self.read(f['id'],self.a)[0],404);self.assertEqual(self.read(g['id'],self.a)[0],200)
