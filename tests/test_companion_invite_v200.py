"""Exercise one-use Companion invitations on a temporary TLS listener."""
import base64
import hashlib
import json
import unittest
from unittest.mock import patch

import test_guest_pairing_v167 as fixture
from openrf.survival_tls import available


def redemption(ticket):
    return base64.urlsafe_b64encode(hashlib.sha256(ticket.encode()).digest()[:24]).decode()


@unittest.skipUnless(available(), 'OpenSSL required')
class PhoneInvites(unittest.TestCase):
    setUp = fixture.PairingTests.setUp
    start = fixture.PairingTests.start
    request = fixture.PairingTests.request
    pair = fixture.PairingTests.pair
    me = fixture.PairingTests.me

    def issue(self, grant=False):
        return self.session.moderate(self.session.id, 'pair_invite_phone', {
            'community':grant, 'label':'Camp 🏕', 'name':'Guest'
        })['pairing']['invitation']

    def test_ticket_bound_to_host_identity_permissions_and_session(self):
        self.start()
        invite = self.issue(True)
        ticket = invite['ticket']
        parts = ticket.split('|')
        self.assertEqual(parts[0], 'ORF1')
        self.assertEqual(parts[1], self.session.host)
        self.assertEqual(parts[2], self.status['certificate_sha256'].replace(':','').lower())
        self.assertEqual(parts[7:], ['1','-'])
        self.assertNotEqual(invite['qr_png'], self.status['qr_png'])
        self.assertNotIn(ticket, json.dumps(self.sharing.status('library')))
        self.assertNotIn(ticket, json.dumps(self.status['companion_profile']))
        for i in range(len(parts)):
            changed = parts.copy()
            changed[i] += 'a'
            self.assertEqual(self.pair(redemption('|'.join(changed)))[0],401)
        code = redemption(ticket)
        result, raw, _ = self.pair(code)
        self.assertEqual(result,201)
        receipt = json.loads(raw)
        self.assertNotIn(receipt['key'],ticket)
        self.assertEqual(self.session.community.grants(),{receipt['participant']['id']})
        self.assertFalse(self.session.community_enabled)
        self.assertIsNone(self.session.status()['pairing']['invitation'])
        self.assertEqual(self.pair(code)[0],401)

    def test_cancel_replace_expire_restart(self):
        self.start()
        first = self.issue()
        second = self.issue()
        self.assertEqual(self.pair(first['code'])[0],401)
        self.session.moderate(self.session.id,'pair_cancel',None)
        self.assertEqual(self.pair(second['code'])[0],401)
        ticket = self.issue()
        with patch.object(self.session,'clock',return_value=self.session.invite.deadline+1):
            self.assertIsNone(self.session.status()['pairing']['invitation'])
            self.assertIsNone(self.session.pair(ticket['code']))
        self.sharing.stop()
        self.start()
        self.assertEqual(self.pair(ticket['code'])[0],401)
        for bad in (True,[],{'name':'A','community':1,'label':'Camp'},
                    {'name':'A','label':'Camp','community':False,'admin':True}):
            with self.assertRaises(ValueError):
                self.session.moderate(self.session.id,'pair_invite_phone',bad)

    def test_replacement_phone_recovers_same_participant(self):
        self.start()
        profile, old = self.session.pair(redemption(self.issue()['ticket']))
        self.assertFalse(self.session.community.grants())
        ident = profile['id']
        recovery = self.session.moderate(self.session.id,'pair_recover',ident)['pairing']['invitation']
        self.assertEqual(recovery['ticket'].split('|')[-1],ident)
        person, key = self.session.pair(redemption(recovery['ticket']))
        self.assertEqual(person['id'],ident)
        self.assertEqual(self.me(old)[0],401)
        self.assertEqual(self.me(key)[0],200)

    def test_long_sessions_keep_short_codes_and_do_not_extend_file_shares(self):
        for minutes in (240,480,720,1440):
            with self.assertRaises(ValueError):
                self.sharing.start('127.0.0.1',[],minutes)
            state = self.sharing.start('127.0.0.1',[],minutes,pairing_only=True)
            self.session = self.sharing.session
            self.assertGreater(state['remaining_seconds'],minutes*60-10)
            self.assertLessEqual(self.issue()['remaining_seconds'],300)
            with patch.object(self.session,'clock',return_value=self.session.deadline+1):
                self.assertFalse(self.session.alive())
            self.sharing.stop()
        for bad in (0, 180, 1441, 2880, '1440', True):
            with self.assertRaises(ValueError):
                self.sharing.start('127.0.0.1',[],bad,pairing_only=True)

    def test_until_stopped_is_explicit_and_does_not_extend_invitations(self):
        with self.assertRaises(ValueError):
            self.sharing.start('127.0.0.1',[],'until_stopped')
        state = self.sharing.start('127.0.0.1',[],'until_stopped',pairing_only=True)
        self.session = self.sharing.session
        self.assertIsNone(state['remaining_seconds'])
        self.assertTrue(state['until_stopped'])
        json.dumps(state,allow_nan=False)
        invitation = self.issue()
        with patch.object(self.session,'clock',return_value=self.session.clock()+86400*7):
            self.assertTrue(self.session.alive())
            self.assertIsNone(self.session.pair(invitation['code']))
            self.assertTrue(self.session.status()['pairing']['invitation_expired'])
        self.sharing.stop()
        self.assertFalse(self.session.alive())
        self.start()
        self.assertFalse(self.status['until_stopped'])
