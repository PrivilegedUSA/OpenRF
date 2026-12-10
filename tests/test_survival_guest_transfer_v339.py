"""Explicitly imported download-only maps and transfers use the frozen guest selection."""
import io
import unittest
from openrf import survival_documents as documents
from openrf.survival_library import DOWNLOAD_ONLY
import test_survival_sharing_v271 as fixture
from test_survival_guest_portal_v338 import Links


class TransferTests(unittest.TestCase):
    setUp = fixture.SharingTests.setUp
    choose = fixture.SharingTests.choose
    start = fixture.SharingTests.start
    request = fixture.SharingTests.request

    def test_import_scan_filters_and_no_preview(self):
        for name, fmt in [('region.mbtiles', 'map'), ('routes.GPX', 'map'),
                          ('vector.pmtiles', 'map'), ('area.geojson', 'map'),
                          ('list.csv', 'file'), ('bundle.zip', 'file'),
                          ('photo.jpeg', 'file'), ('photo.jpg', 'file'), ('image.png', 'file')]:
            with self.subTest(name=name):
                result = documents.import_file(self.library, name, 4, io.BytesIO(b'test'))
                self.assertEqual(result['format'], fmt)
                with self.assertRaisesRegex(ValueError, 'download-only'):
                    documents.preview(self.library, name)
        self.library.scan()
        self.assertEqual(len(self.library.resources(format_filter='map')), 4)
        self.assertEqual(len(self.library.resources(format_filter='file')), 5)
        self.assertEqual(DOWNLOAD_ONLY, {'map', 'file'})
        with self.assertRaises(ValueError):
            documents.import_file(self.library, 'region.mbtiles', 3, io.BytesIO(b'new'))
        self.assertEqual((self.root/'region.mbtiles').read_bytes(), b'test')
        with self.assertRaises(ValueError):
            documents.import_file(self.library, 'secret.sqlite', 4, io.BytesIO(b'test'))

    def test_frozen_scope_download_and_headers(self):
        (self.root/'public.mbtiles').write_bytes(b'0123456789')
        (self.root/'private.gpx').write_bytes(b'private')
        (self.root/'map.zip').write_bytes(b'opaque zip')
        self.library.scan()
        self.start('public.mbtiles', 'map.zip')
        status, body, headers = self.request()
        self.assertEqual(status, 200)
        self.assertIn(b'Offline map files', body)
        self.assertIn(b'Other selected files', body)
        self.assertNotIn(b'private.gpx', body)
        self.assertNotIn(b'<script', body)
        self.assertEqual(Links(body).links, ['#maps', '#other', '/file/1', '/file/0'])
        self.assertEqual(self.request('/file/1', auth=False)[0], 401)
        status, body, headers = self.request('/file/1', headers={'Range': 'bytes=2-4'})
        self.assertEqual((status, body), (206, b'234'))
        self.assertEqual(headers['Content-Type'], 'application/octet-stream')
        self.assertIn('attachment', headers['Content-Disposition'])
        self.assertEqual(headers['Cache-Control'], 'no-store')
        self.assertEqual(self.request('/read/1')[0], 404)
        self.assertEqual(self.request('/file/2')[0], 404)
        self.assertEqual(self.request('/api/maps')[0], 404)
        self.assertEqual(self.request('/tiles/1/2/3')[0], 404)
        self.assertEqual(self.request(method='POST')[0], 405)
        (self.root/'public.mbtiles').write_bytes(b'new content')
        self.assertEqual(self.request('/file/1')[0], 409)
        self.sharing.session.deadline = 0
        self.assertEqual(self.request('/file/0')[0], 410)

    def test_symlink_and_stale_selection(self):
        outside = self.base/'private.mbtiles'
        outside.write_bytes(b'private')
        (self.root/'outside.mbtiles').symlink_to(outside)
        path = self.root/'selected.gpx'
        path.write_bytes(b'old')
        self.library.scan()
        self.assertEqual(self.choose('outside.mbtiles'), [])
        selection = self.choose('selected.gpx')
        path.write_bytes(b'new data')
        with self.assertRaises(ValueError):
            self.sharing.start('127.0.0.1', selection, 15, 'http', confirm_cleartext=True)
