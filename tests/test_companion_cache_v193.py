"""H4: real pinned HTTPS refresh, private snapshot scope and offline lifecycle."""
import json
from pathlib import Path
import stat
import subprocess
import sys
import unittest
from unittest.mock import patch

from openrf import companion_cache as cache
from openrf.companion_trust import CompanionClient, CompanionError
from openrf.survival_tls import available
import test_community_routes_v184 as fixture


class ProjectionTests(unittest.TestCase):
    def event(self):
        return dict(id='ab'*16, title='Walk', kind='hike', start_utc='2026-12-20T17:00+00:00',
                    meeting='Start', details='', cancelled=False, my_rsvp='going',
                    my_checkin={'arrived_at': 'private'}, counts={'going': 1},
                    route={'name': 'Ridge', 'attribution': 'Group', 'source': 'USER_IMPORTED_GPX_UNVERIFIED',
                           'bounds': [1, 2, 3, 4], 'segments': [[[1, 2], [3, 4]]]})

    def test_projection_and_malformed_records(self):
        event = self.event()
        projected = cache._project_events([event])
        self.assertEqual(set(projected[0]), cache.EVENT_FIELDS)
        self.assertEqual(set(projected[0]['route']), cache.ROUTE_FIELDS)
        self.assertEqual(cache._project_events(projected, stored=True), projected)
        for bad in ({**event, 'id': 'not-id'}, {**event, 'cancelled': 1},
                    {**event, 'start_utc': '2026-02-30T12:00+00:00'},
                    {**event, 'start_utc': '2026-12-20T17:00Z'},
                    {**event, 'title': 'x'*81}, {**event, 'details': '\ud800'},
                    {**event, 'kind': 'gathering'}, {**event, 'cancelled': True},
                    {**event, 'route': {'name':'untrusted'}}, {**event, 'meeting': 'a\nb'}):
            with self.subTest(bad=repr(bad)), self.assertRaises(CompanionError):
                cache._project_events([bad])
        for bad in ([event]*2, [event]*33, {'events':[event]}):
            with self.assertRaises(CompanionError):
                cache._project_events(bad)
        with self.assertRaises(CompanionError):
            cache._project_events([event], stored=True)


@unittest.skipUnless(available(), 'OpenSSL required')
class CompanionCacheTests(unittest.TestCase):
    for name in ('setUp', 'start', 'request', 'invite', 'pair', 'joined', 'action', 'login',
                 'call', 'people', 'setup_people', 'owner', 'create', 'events', 'attach'):
        locals()[name] = getattr(fixture.SharedRouteTests, name)
    api_base = fixture.SharedRouteTests.api_base
    trail = fixture.SharedRouteTests.trail

    def prepared(self):
        self.setup_people()
        self.eid = self.create()
        self.attach(self.eid)
        self.profile = self.sharing.status()['companion_profile']
        self.raw = json.dumps(self.profile).encode()
        self.client = CompanionClient(self.raw, self.profile['certificate_sha256'])
        self.directory = Path(self.base)/'offline'
        self.file = self.directory/cache.FILENAME

    def refresh(self, **kwargs):
        return cache.refresh(self.directory, self.client, self.a, self.aid, consent=True, **kwargs)

    def test_real_sync_offline_and_replace(self):
        self.prepared()
        self.assertEqual(self.call('event_rsvp', self.a, {'id': self.eid, 'choice':'going'})[0], 200)
        with self.assertRaisesRegex(CompanionError, 'Explicit consent'):
            cache.refresh(self.directory, self.client, self.a, self.aid)
        self.assertFalse(self.directory.exists())
        result = self.refresh()
        self.assertEqual(result['state'], 'SAVED_SNAPSHOT')
        self.assertEqual(result['event_count'], 1)
        self.assertEqual(stat.S_IMODE(self.directory.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), 0o600)
        saved = self.file.read_text()
        for forbidden in (self.a, self.b, self.bid, 'my_rsvp', 'my_checkin', '"counts"',
                          '"segments"', '"bounds"', 'attendance', 'checkins_open', 'certificate_pem'):
            self.assertNotIn(forbidden, saved)
        with patch.object(self.client, '_call', side_effect=AssertionError('offline used network')):
            value = cache.offline(self.directory, self.client, self.aid)
        self.assertEqual(value['state'], 'OFFLINE_STALE')
        self.assertIs(value['access_verified_now'], False)
        self.assertEqual(value['events'][0]['route']['name'], self.trail['name'])
        # Same identity, changed port; an offline read sends no network request.
        changed = {**self.profile, 'origin':'https://127.0.0.1:1/'}
        new = CompanionClient(json.dumps(changed).encode(), self.profile['certificate_sha256'])
        self.assertEqual(cache.offline(self.directory, new, self.aid), value)
        self.owner('community_event_cancel', self.eid)
        self.refresh()
        actual = cache.offline(self.directory, self.client, self.aid)['events'][0]
        self.assertIs(actual['cancelled'], True)
        self.assertIsNone(actual['route'])
        self.owner('community_event_remove', self.eid)
        self.assertEqual(self.refresh()['event_count'], 0)
        self.assertEqual(cache.offline(self.directory, self.client, self.aid)['events'], [])
        self.sharing.stop()
        self.assertEqual(cache.offline(self.directory, self.client, self.aid)['events'], [])
        cache.clear(self.directory)
        cache.clear(self.directory)
        self.assertFalse(self.file.exists())

    def test_scope_mismatch_and_network_failure(self):
        self.prepared()
        self.refresh()
        original = self.file.read_bytes()
        for operation in (
                lambda: cache.offline(self.directory, self.client, self.bid),
                lambda: cache.refresh(self.directory, self.client, self.b, self.bid, consent=True),
                lambda: cache.refresh(self.directory, self.client, self.b, self.aid, consent=True)):
            with self.assertRaises(CompanionError):
                operation()
            self.assertEqual(self.file.read_bytes(), original)
        changed = {**self.profile, 'origin': self.profile['origin'].replace('127.0.0.1','127.0.0.2')}
        other = CompanionClient(json.dumps(changed).encode(), self.profile['certificate_sha256'])
        with self.assertRaisesRegex(CompanionError, 'different base'):
            cache.offline(self.directory, other, self.aid)
        with patch.object(self.client, 'events', return_value={'events': ['malformed']}):
            with self.assertRaises(CompanionError):
                self.refresh()
        self.assertEqual(self.file.read_bytes(), original)
        self.sharing.stop()
        with self.assertRaises(CompanionError):
            self.refresh()
        self.assertEqual(self.file.read_bytes(), original)

    def test_live_access_loss_and_post_fetch_revocation(self):
        self.prepared()
        self.refresh()
        self.action('community_ungrant', self.aid)
        with self.assertRaisesRegex(CompanionError, 'access unavailable'):
            self.refresh()
        self.assertFalse(self.file.exists())
        self.action('community_grant', self.aid)
        self.refresh()
        events = self.client.events
        def revoke_after_read(key):
            result = events(key)
            self.action('pair_suspend', self.aid)
            return result
        with patch.object(self.client, 'events', side_effect=revoke_after_read):
            with self.assertRaisesRegex(CompanionError, 'HTTP 401'):
                self.refresh()
        self.assertFalse(self.file.exists())
        self.action('pair_resume', self.aid)
        self.refresh()
        self.action('pair_revoke', self.aid)
        with self.assertRaisesRegex(CompanionError, 'HTTP 401'):
            self.refresh()
        self.assertFalse(self.file.exists())

    def test_expiry_rollback_and_safe_storage(self):
        self.prepared()
        for at in ('expires_at', 'rollback'):
            receipt = self.refresh()
            stamp = receipt['expires_at'] if at == 'expires_at' else receipt['retrieved_at']-1
            with patch.object(cache.time, 'time', return_value=stamp):
                with self.assertRaisesRegex(CompanionError, 'expired or device clock'):
                    cache.offline(self.directory, self.client, self.aid)
            self.assertFalse(self.file.exists())
        self.refresh()
        self.file.chmod(0o644)
        with self.assertRaisesRegex(CompanionError, 'private user-owned'):
            cache.offline(self.directory, self.client, self.aid)
        self.file.chmod(0o600)
        self.directory.chmod(0o755)
        with self.assertRaisesRegex(CompanionError, 'private user-owned'):
            self.refresh()
        self.directory.chmod(0o700)
        self.file.unlink()
        target = Path(self.base)/'untouched'
        target.write_text('private file')
        self.file.symlink_to(target)
        with self.assertRaises(OSError):
            self.refresh()
        cache.clear(self.directory)
        self.assertEqual(target.read_text(), 'private file')
        alias = Path(self.base)/'alias'
        alias.symlink_to(self.directory, target_is_directory=True)
        with self.assertRaises(OSError):
            cache.offline(alias, self.client, self.aid)
        self.refresh()
        self.file.write_bytes(b'x'*(cache.MAX_BYTES+1))
        with self.assertRaises(CompanionError):
            cache.offline(self.directory, self.client, self.aid)
        cache.clear(self.directory)
        # An interrupted write leaves at most one temporary name; clear removes it.
        (self.directory/cache.TEMPFILE).write_text('interrupted')
        cache.clear(self.directory)
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_large_but_bounded_schedule_and_concurrent_access(self):
        self.prepared()
        # JSON escaping expands four-byte characters on the wire. The event-only
        # allowance must handle this without widening profile/capability limits.
        for _ in range(10):
            self.create(title='🌲'*80, meeting='🌲'*160, details='🌲'*500)
        self.assertGreater(len(json.dumps(self.client.events(self.a), ensure_ascii=True)), 65536)
        self.assertEqual(self.refresh()['event_count'], 11)
        self.assertLessEqual(self.file.stat().st_size, cache.MAX_BYTES)
        with cache._locked(self.directory):
            with self.assertRaises(BlockingIOError):
                cache.clear(self.directory)
        self.assertTrue(self.file.exists())

    def test_cli_offline_and_requires_consent(self):
        self.prepared()
        self.refresh()
        self.sharing.stop()
        profile = Path(self.base)/'public.json'
        profile.write_bytes(self.raw)
        tool = Path(__file__).resolve().parents[1]/'tools'/'companion_cache.py'
        args = ['--cache-dir', str(self.directory), '--profile', str(profile),
                '--fingerprint', self.profile['certificate_sha256'], '--participant', self.aid]
        result = subprocess.run([sys.executable, str(tool), 'offline', *args],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['state'], 'OFFLINE_STALE')
        result = subprocess.run([sys.executable, str(tool), 'refresh', *args],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertIn('--confirm-cache', result.stderr)
        result = subprocess.run([sys.executable, str(tool), 'clear', '--cache-dir', str(self.directory)],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.file.exists())


if __name__ == '__main__':
    unittest.main()
