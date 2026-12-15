"""H2 real TLS reference client and public-only base onboarding contract."""
import json
from pathlib import Path
import ssl
import subprocess
import sys
import unittest
from unittest.mock import patch

from openrf.companion_trust import CompanionClient, CompanionError, PROFILE_LIMIT
from openrf.guest_pairing import PairingHandler
from openrf.survival_library import Library
from openrf.survival_sharing import Sharing
from openrf.survival_tls import available
import test_guest_security_v168 as fixture


def packed(profile):
    return json.dumps(profile).encode()


@unittest.skipUnless(available(), 'OpenSSL required')
class CompanionTrustTests(unittest.TestCase):
    setUp = fixture.GuestSecurityTests.setUp
    start = fixture.GuestSecurityTests.start
    request = fixture.GuestSecurityTests.request
    invite = fixture.GuestSecurityTests.invite
    pair = fixture.GuestSecurityTests.pair
    joined = fixture.GuestSecurityTests.joined
    action = fixture.GuestSecurityTests.action

    def client(self, status=None, previous=None):
        status = status or self.status
        return CompanionClient(packed(status['companion_profile']), status['certificate_sha256'],
                               previous_profile=previous)

    def test_public_export_and_reference_roundtrip(self):
        self.start()
        code = self.invite('Phone')
        status = self.sharing.status()
        profile = status['companion_profile']
        self.assertEqual(set(profile), {'format', 'version', 'origin', 'certificate_sha256', 'certificate_pem'})
        self.assertEqual(profile['origin'], status['url'])
        self.assertEqual(profile['certificate_pem'], status['certificate_public_pem'])
        self.assertNotIn('PRIVATE KEY', packed(profile).decode())
        self.assertNotIn(code.encode(), packed(profile))
        client = self.client(status)
        client.verify()
        receipt = client.pair(code)
        key, ident = receipt['key'], receipt['participant']['id']
        self.assertEqual(client.me(key)['id'], ident)
        self.assertFalse(client.capabilities(key)['community_available'])
        self.assertNotIn(key.encode(), packed(self.sharing.status()['companion_profile']))
        with self.assertRaises(CompanionError):
            client.pair(code)
        self.action('community_grant', ident)
        self.action('community_enable', True)
        self.assertTrue(client.capabilities(key)['community_available'])
        self.action('community_ungrant', ident)
        self.assertFalse(client.capabilities(key)['community_available'])
        self.action('pair_suspend', ident)
        for operation in (client.me, client.capabilities):
            with self.assertRaisesRegex(CompanionError, 'HTTP 401'):
                operation(key)
        self.action('pair_resume', ident)
        self.assertEqual(client.me(key)['id'], ident)
        self.action('pair_revoke', ident)
        with self.assertRaisesRegex(CompanionError, 'HTTP 401'):
            client.me(key)

    def test_profile_rejects_unsafe_input_before_network(self):
        self.start()
        status = self.status
        p = status['companion_profile']
        pin = status['certificate_sha256']
        for origin in ('http://127.0.0.1:123/', 'https://example.org:123/',
                       'https://8.8.8.8:123/', 'https://127.0.0.1:0/',
                       'https://127.0.0.1:65536/', 'https://127.0.0.1:12/?x=1',
                       'https://127.0.0.1:12/api/health', 'https://127.0.0.1:12/#x',
                       'https://127.0.0.1:12', 'https://127.0.0.1:12/@evil',
                       'https://127.0.0.1:12/\n', ' https://127.0.0.1:12/'):
            with self.subTest(origin=origin), self.assertRaises(CompanionError):
                CompanionClient(packed({**p, 'origin': origin}), pin)
        for invalid in ({**p, 'version': True}, {**p, 'version': 2}, {**p, 'key': 'secret'},
                        {**p, 'certificate_sha256': '00'*32}, {**p, 'certificate_pem': p['certificate_pem']+'-----BEGIN PRIVATE KEY-----'},
                        {**p, 'certificate_pem': p['certificate_pem']*2}):
            with self.assertRaises(CompanionError):
                CompanionClient(packed(invalid), pin)
        for raw in (b' '* (PROFILE_LIMIT+1), b'{"format":1,"format":2}', b'{"version":NaN}'):
            with self.assertRaises(CompanionError):
                CompanionClient(raw, pin)
        with self.assertRaisesRegex(CompanionError, 'independently'):
            CompanionClient(packed(p), '00'*32)
        with self.assertRaises(CompanionError):
            CompanionClient(packed(p), '')

    def test_restart_reconnect_and_recovery(self):
        self.start()
        old = packed(self.status['companion_profile'])
        client = self.client()
        a = client.pair(self.invite('Returning phone'))
        key, ident = a['key'], a['participant']['id']
        self.sharing.stop()
        self.start()
        reconnect = self.client(previous=old)
        self.assertEqual(reconnect.me(key)['id'], ident)
        self.assertFalse(reconnect.capabilities(key)['community_available'])
        invitation = self.action('pair_recover', ident)['invitation']['code']
        with self.assertRaises(CompanionError):
            reconnect.me(key)
        replacement = reconnect.pair(invitation)
        self.assertEqual(replacement['participant']['id'], ident)
        self.assertNotEqual(replacement['key'], key)

    def test_wrong_leaf_never_sends_invitation(self):
        self.start()
        other = Sharing(Library(Path(self.base)/'other.sqlite3'))
        self.addCleanup(other.stop)
        status = other.start('127.0.0.1', [], 15, pairing_only=True)
        code = other.moderate(other.session.id, 'pair_invite', 'Other base')['pairing']['invitation']['code']
        pinned = self.status['companion_profile']
        wrong = {**pinned, 'origin': status['url']}
        client = CompanionClient(packed(wrong), pinned['certificate_sha256'])
        with patch.object(PairingHandler, 'do_POST', autospec=True) as post:
            with self.assertRaises(CompanionError):
                client.pair(code)
            post.assert_not_called()
        with self.assertRaisesRegex(CompanionError, 'identity changed'):
            CompanionClient(packed(status['companion_profile']), status['certificate_sha256'],
                            previous_profile=packed(pinned))
        self.assertEqual(self.client(status).pair(code)['participant']['name'], 'Other base')

    def test_refuses_redirect_and_untrusted_ip(self):
        self.start()
        client = self.client()
        key = client.pair(self.invite('Phone'))['key']
        calls = []
        def redirect(handler):
            calls.append(handler.path)
            handler.reply(302, b'', [('Location', '/api/health')])
        with patch.object(PairingHandler, 'do_GET', redirect), self.assertRaisesRegex(CompanionError, 'HTTP 302'):
            client.me(key)
        self.assertEqual(calls, ['/api/guest/v1/me'])
        # Client verifier keeps the ordinary TLS validation checks enabled.
        self.assertEqual(client._context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(client._context.check_hostname)
        self.assertEqual(client._context.minimum_version, ssl.TLSVersion.TLSv1_2)
        p = self.status['companion_profile']
        with self.assertRaisesRegex(CompanionError, 'identity changed'):
            CompanionClient(packed({**p, 'origin':p['origin'].replace('127.0.0.1','127.0.0.2')}),
                            p['certificate_sha256'], previous_profile=packed(p))

    def test_reference_probe_without_credential_arguments(self):
        self.start()
        path = Path(self.base)/'base.json'
        path.write_bytes(packed(self.status['companion_profile']))
        tool = Path(__file__).resolve().parents[1]/'tools'/'companion_probe.py'
        args = ['--profile', str(path), '--fingerprint', self.status['certificate_sha256']]
        verify = subprocess.run([sys.executable, str(tool), 'verify', *args], capture_output=True, text=True, timeout=10)
        self.assertEqual(verify.returncode, 0, verify.stderr)
        self.assertIn('Verified local TLS base:', verify.stdout)
        receipt = self.client().pair(self.invite('Private phone'))
        blocked = subprocess.run([sys.executable, str(tool), 'status', *args],
                                 input=receipt['key'], capture_output=True, text=True, timeout=10)
        self.assertEqual(blocked.returncode, 1)
        self.assertIn('interactive private terminal', blocked.stderr)
        self.assertNotIn(receipt['key'], blocked.stdout+blocked.stderr)
