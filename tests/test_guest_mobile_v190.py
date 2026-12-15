"""H1: real loopback TLS mobile shell, capability discovery and restrictions."""
import json
import unittest
from unittest.mock import patch
from openrf import survival_tls
from openrf.guest_mobile import SECTIONS
import test_guest_security_v168 as fixture


@unittest.skipUnless(survival_tls.available(), 'OpenSSL required')
class GuestMobileTests(unittest.TestCase):
    setUp = fixture.GuestSecurityTests.setUp
    start = fixture.GuestSecurityTests.start
    request = fixture.GuestSecurityTests.request
    invite = fixture.GuestSecurityTests.invite
    pair = fixture.GuestSecurityTests.pair
    joined = fixture.GuestSecurityTests.joined
    action = fixture.GuestSecurityTests.action
    login = fixture.GuestSecurityTests.login
    endpoint = '/api/guest/v1/capabilities'

    def get_capabilities(self, key):
        status, raw, headers = self.request(self.endpoint, headers={'Authorization': 'Bearer '+key})
        self.assertEqual(status, 200, raw)
        self.assertEqual(headers['Cache-Control'], 'no-store')
        self.assertEqual(headers['Referrer-Policy'], 'no-referrer')
        self.assertNotIn('Access-Control-Allow-Origin', headers)
        self.assertNotIn(key.encode(), raw)
        return json.loads(raw)

    def test_capabilities_follow_effective_grant(self):
        self.start()
        a = self.joined('Alice')
        key, ident = a['key'], a['participant']['id']
        headers = {'Authorization': 'Bearer '+key}
        self.assertEqual(self.request(self.endpoint)[0], 401)
        self.assertEqual(self.request(self.endpoint, headers={'Cookie': self.login(key)})[0], 401)
        self.assertEqual(self.request(self.endpoint+'?anything=1', headers=headers)[0], 404)
        self.assertEqual(self.request(self.endpoint, 'POST', headers=headers)[0], 404)
        self.assertEqual(self.request(self.endpoint, headers={**headers, 'Origin': 'https://evil.invalid'})[0], 403)
        self.assertEqual(self.request(self.endpoint, headers={**headers, 'Host': 'evil.invalid'})[0], 403)
        initial = self.get_capabilities(key)
        self.assertEqual(set(initial), {'api_version', 'participant_profile', 'community_available', 'features', 'offline_action_queue'})
        self.assertEqual(initial['api_version'], 1)
        self.assertTrue(initial['participant_profile'])
        self.assertFalse(initial['offline_action_queue'])
        self.assertFalse(initial['community_available'])
        self.assertFalse(any(initial['features'].values()))
        self.action('community_grant', ident)
        self.assertFalse(self.get_capabilities(key)['community_available'])
        self.action('community_enable', True)
        with patch('openrf.community_media.available', return_value=False):
            enabled = self.get_capabilities(key)
            self.assertTrue(enabled['community_available'])
            self.assertFalse(enabled['features']['photo_upload'])
            self.assertTrue(all(v for k, v in enabled['features'].items() if k != 'photo_upload'))
        with patch('openrf.community_media.available', return_value=True):
            self.assertTrue(self.get_capabilities(key)['features']['photo_upload'])
        other = self.joined('Other')
        self.assertEqual(self.get_capabilities(other['key']), initial)
        self.action('community_enable', False)
        self.assertEqual(self.get_capabilities(key), initial)
        self.action('community_enable', True)
        self.action('community_ungrant', ident)
        self.assertEqual(self.get_capabilities(key), initial)
        self.action('pair_suspend', ident)
        self.assertEqual(self.request(self.endpoint, headers=headers)[0], 401)
        self.action('pair_resume', ident)
        self.action('pair_revoke', ident)
        self.assertEqual(self.request(self.endpoint, headers=headers)[0], 401)

    def test_mobile_shell_on_every_participant_page(self):
        self.start()
        a = self.joined('Alice <script>')
        key, ident = a['key'], a['participant']['id']
        path = self.session.path
        _, login, _ = self.request(path)
        self.assertIn(b'New participant', login)
        self.assertIn(b'Returning participant', login)
        self.assertNotIn(b'aria-label="Community"', login)
        cookie = self.login(key)
        headers = {'Cookie': cookie}
        raw = self.request(path, headers=headers)[1]
        self.assertIn(b'Community unavailable', raw)
        self.assertIn(b'Sign out', raw)
        self.assertNotIn(b'aria-label="Community"', raw)
        self.action('community_grant', ident)
        self.action('community_enable', True)
        for section, full, _ in SECTIONS:
            with self.subTest(section=section):
                code, body, h = self.request(path+section, headers=headers)
                self.assertEqual(code, 200, body)
                self.assertIn(b'width=device-width,initial-scale=1', body)
                self.assertIn(b'Alice &lt;script&gt;', body)
                self.assertNotIn(b'<script>', body)
                self.assertEqual(body.count(b'aria-current="page"'), 1)
                self.assertIn(('href="'+path+section+'" aria-label="'+full.replace('&', '&amp;')+'" aria-current="page"').encode(), body)
                for link, _, _ in SECTIONS:
                    self.assertIn(('href="'+path+link+'"').encode(), body)
                self.assertIn(('action="'+path+'logout"').encode(), body)
                self.assertIn('no-store', h['Cache-Control'])
                self.assertEqual(h['Referrer-Policy'], 'same-origin')
                self.assertIn("default-src 'none'", h['Content-Security-Policy'])
                self.assertNotIn('script-src', h['Content-Security-Policy'])
        self.assertEqual(self.request(path+'logout', 'POST', headers=headers)[0], 403)
        self.assertEqual(self.request(path+'logout', 'POST', headers={**headers, 'Origin': self.origin})[0], 303)
        self.assertNotIn(b'Signed in as', self.request(path, headers=headers)[1])
        self.assertTrue(self.get_capabilities(key)['community_available'])
        cookie = self.login(key)
        self.action('community_ungrant', ident)
        self.assertEqual(self.request(path+'polls', headers={'Cookie': cookie})[0], 403)
        self.assertNotIn(b'aria-label="Community"', self.request(path, headers={'Cookie': cookie})[1])

    def test_capabilities_remain_guest_only_after_restart(self):
        self.start()
        a = self.joined()
        key, ident = a['key'], a['participant']['id']
        self.action('community_grant', ident)
        self.action('community_enable', True)
        self.assertTrue(self.get_capabilities(key)['community_available'])
        self.sharing.stop()
        self.start()
        self.assertFalse(self.get_capabilities(key)['community_available'])
        self.action('community_enable', True)
        self.assertTrue(self.get_capabilities(key)['community_available'])
        for path in ('/api/health', '/api/system/status', '/api/maps', '/api/guest/v1/participants'):
            self.assertEqual(self.request(path, headers={'Authorization': 'Bearer '+key})[0], 404)
