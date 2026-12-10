"""Guest landing page uses only frozen selected files and existing security gates."""
import unittest
from html.parser import HTMLParser
from unittest.mock import patch

from openrf.survival_guest_portal import render_portal
import test_survival_sharing_v271 as fixture


class Links(HTMLParser):
    def __init__(self, body):
        super().__init__()
        self.tags = []
        self.links = []
        self.feed(body.decode())

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        if tag == 'a':
            self.links.append(dict(attrs)['href'])


class PortalTests(unittest.TestCase):
    setUp = fixture.SharingTests.setUp
    choose = fixture.SharingTests.choose
    start = fixture.SharingTests.start
    request = fixture.SharingTests.request

    def test_groups_and_links_preserve_selection_indices(self):
        files = [{'file': 'private-dir/<img src=x>.zim', 'format': 'zim', 'size': 12},
                 {'file': 'guide.txt', 'format': 'text', 'size': 22},
                 {'file': 'clip.mp3', 'format': 'audio', 'size': 33},
                 {'file': 'book.pdf', 'format': 'pdf', 'size': 44}]
        body = render_portal(files, https=True, zim_enabled=True, remaining_seconds=65)
        parsed = Links(body)
        self.assertEqual(parsed.links, ['#reading', '#archives', '#media', '/read/1', '/file/1',
                                        '/file/3', '/zim/0', '/file/0', '/file/2'])
        self.assertNotIn('img', parsed.tags)
        self.assertNotIn('script', parsed.tags)
        self.assertNotIn('iframe', parsed.tags)
        self.assertNotIn(b'private-dir', body)
        self.assertIn(b'&lt;img src=x&gt;.zim', body)
        self.assertIn(b'1 min 05 sec remaining at page load', body)
        self.assertIn(b'self-signed certificate', body)
        self.assertNotIn(b'Unencrypted HTTP', body)

    def test_guest_scope_and_transport(self):
        self.start('a.txt', 'book.zim')
        with patch('openrf.survival_sharing.guest_kiwix_enabled', return_value=False):
            status, body, headers = self.request()
            self.assertEqual(status, 200)
            self.assertIn(b'Offline information portal', body)
            self.assertIn(b'Unencrypted HTTP', body)
            self.assertIn(b'2 files explicitly selected', body)
            self.assertNotIn(b'secret.txt', body)
            self.assertNotIn(self.status['password'].encode(), body)
            self.assertNotIn('/zim/1', Links(body).links)
            self.assertEqual(headers['Cache-Control'], 'no-store')
            self.assertIn("default-src 'none'", headers['Content-Security-Policy'])
            self.assertEqual(self.request('/zim/1')[0], 409)
        self.assertEqual(self.request(auth=False)[0], 401)
        for path in ('/api/health', '/api/maps', '/bulletins', '/messages', '/file/2'):
            self.assertEqual(self.request(path)[0], 404)
        self.assertEqual(self.request(method='POST')[0], 405)
        self.assertEqual(self.request('/read/0')[:2], (200, b'Water and shelter'))

    def test_expired_during_render_does_not_publish(self):
        self.start('a.txt')
        def expire(*args, **kwargs):
            self.sharing.session.deadline = 0
            return b'not to be published'
        with patch('openrf.survival_sharing.render_portal', side_effect=expire):
            status, body, _ = self.request()
        self.assertEqual(status, 410)
        self.assertNotIn(b'not to be published', body)
