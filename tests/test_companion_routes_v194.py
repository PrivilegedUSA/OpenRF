"""H5 real HTTPS selected-route lifecycle and strict geometry/revision validation."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from openrf import companion_cache as cache
from openrf.companion_routes import validate_shared
from openrf.companion_trust import CompanionError
from openrf.offline_trails import _meters
from openrf.shared_route_revision import route_revision
from openrf.survival_tls import available
import test_companion_cache_v193 as fixture


def record():
    groups = [[[1, 2], [1.1, 2.1]], [[4, 5], [4.1, 5.1]]]
    route = dict(name='Trail', attribution='Group', segments=groups, point_count=4,
                 distance_m=round(sum(_meters(a,b) for group in groups for a,b in zip(group,group[1:]))),
                 bounds=[1, 2, 4.1, 5.1], source='USER_IMPORTED_GPX_UNVERIFIED',
                 shared_at='2026-12-15T12:00:00+00:00')
    return dict(event_id='ab'*16, route=route, revision=route_revision(route))


class RouteValidationTests(unittest.TestCase):
    def test_geometry_metadata_and_exact_digest(self):
        value = record()
        self.assertEqual(validate_shared(value), value)
        route = value['route']
        changes = [
            {'segments': []}, {'segments': [[[1, 2]]]}, {'segments': [[[1, 2], [181, 0]]]},
            {'segments': [[[True, 2], [1, 2]]]}, {'segments': [[[1, 2], [1.123456789, 2]]]},
            {'segments': [[[0, 0], [1, 2]]]*101}, {'segments': [[[1, 2]]*5001]},
            {'bounds': [1, 2, 4, 5]}, {'point_count': True}, {'point_count': 3},
            {'distance_m': route['distance_m']+1}, {'source': 'LIVE'},
            {'shared_at': '2026-02-30T12:00:00+00:00'}, {'private_trail_id': 123},
            {'name': '\ud800'}
        ]
        for change in changes:
            bad = {**route, **change}
            with self.subTest(keys=list(change)), self.assertRaises(CompanionError):
                validate_shared({**value, 'route': bad, 'revision': route_revision(bad)})
        bad = copy.deepcopy(value)
        bad['route']['name'] = 'Changed'
        with self.assertRaisesRegex(CompanionError, 'revision'):
            validate_shared(bad)
        bad = copy.deepcopy(value)
        bad['route']['segments'][0][1][0] = float('nan')
        with self.assertRaises(CompanionError):
            validate_shared(bad)
        self.assertNotEqual(route_revision({**route, 'segments': list(reversed(route['segments']))}), value['revision'])


@unittest.skipUnless(available(), 'OpenSSL required')
class RouteCacheTests(unittest.TestCase):
    for name in ('setUp','start','request','invite','pair','joined','action','login','call','people',
                 'setup_people','owner','create','events','attach','prepared','refresh'):
        locals()[name] = getattr(fixture.CompanionCacheTests, name)
    api_base = fixture.CompanionCacheTests.api_base
    trail = fixture.CompanionCacheTests.trail

    def sync(self, event_id=None):
        return self.refresh(route_id=event_id or self.eid, route_consent=True)

    def route(self, event_id=None):
        return cache.offline_route(self.directory, self.client, self.aid, event_id or self.eid)

    def test_explicit_selection_real_tls_offline_and_v1_compatibility(self):
        self.prepared()
        self.refresh()  # H4 remains readable, geometry absent.
        self.assertEqual(json.loads(self.file.read_bytes())['version'], 1)
        with self.assertRaises(CompanionError):
            self.route()
        with patch.object(self.client, 'event_route', side_effect=AssertionError('route fetched without consent')):
            with self.assertRaisesRegex(CompanionError, 'Separate explicit consent'):
                self.refresh(route_id=self.eid)
        self.assertEqual(self.sync()['route_state'], 'SAVED_UNVERIFIED')
        stored = self.file.read_text()
        self.assertEqual(json.loads(stored)['version'], 2)
        self.assertNotIn(self.a, stored)
        self.assertNotIn('private_trail_id', stored)
        self.assertNotIn('do not share', stored)
        events = self.events(self.a)
        response = self.client.event_route(self.a, self.eid)
        self.assertEqual(events[0]['route']['revision'], response['revision'])
        self.assertEqual(response['revision'], route_revision(response['route']))
        for bad in ('../me', self.eid+'/../../me', self.eid+'?x=1', '%2F', 1):
            with patch.object(self.client, '_call', side_effect=AssertionError('invalid route contacted')):
                with self.assertRaises(CompanionError):
                    self.client.event_route(self.a, bad)
        self.sharing.stop()
        with patch.object(self.client, '_call', side_effect=AssertionError('offline contacted base')):
            schedule = cache.offline(self.directory, self.client, self.aid)
            self.assertEqual(schedule['cached_route_event_id'], self.eid)
            self.assertNotIn('segments', json.dumps(schedule))
            result = self.route()
        self.assertEqual(result['state'], 'OFFLINE_STALE_UNVERIFIED')
        self.assertFalse(result['access_verified_now'])
        self.assertEqual(result['route']['segments'], self.trail['segments'])
        with self.assertRaises(CompanionError):
            cache.offline_route(self.directory, self.client, self.bid, self.eid)
        with self.assertRaises(CompanionError):
            self.route('ff'*16)
        cache.clear(self.directory)
        self.assertFalse(self.file.exists())

    def test_route_replacement_removal_and_cancellation(self):
        self.prepared()
        self.sync()
        old = self.route()['revision']
        self.attach(self.eid, {**self.trail, 'name':'New route'})
        self.assertEqual(self.sync()['route_state'], 'SAVED_UNVERIFIED')
        self.assertNotEqual(self.route()['revision'], old)
        self.refresh()
        with self.assertRaises(CompanionError):
            self.route()
        self.sync()
        self.owner('community_event_route_remove', self.eid)
        self.assertEqual(self.sync()['route_state'], 'UNAVAILABLE')
        with self.assertRaises(CompanionError):
            self.route()
        self.attach(self.eid)
        self.sync()
        self.owner('community_event_cancel', self.eid)
        self.assertEqual(self.sync()['route_state'], 'UNAVAILABLE')
        self.assertTrue(cache.offline(self.directory, self.client, self.aid)['events'][0]['cancelled'])
        with self.assertRaises(CompanionError):
            self.route()

    def test_one_slot_and_change_between_reads(self):
        self.prepared()
        self.sync()
        other = self.create(title='Second hike')
        self.attach(other)
        self.assertEqual(self.sync(other)['route_state'], 'SAVED_UNVERIFIED')
        with self.assertRaises(CompanionError):
            self.route()
        self.assertEqual(self.route(other)['event_id'], other)
        fetch = self.client.event_route
        def replace_after(key, event_id):
            result = fetch(key, event_id)
            self.attach(event_id, {**self.trail, 'name':'Changed while fetching'})
            return result
        with patch.object(self.client, 'event_route', side_effect=replace_after):
            self.assertEqual(self.sync(other)['route_state'], 'CHANGED')
        with self.assertRaises(CompanionError):
            self.route(other)
        self.assertEqual(cache.offline(self.directory, self.client, self.aid)['cached_route_event_id'], None)

    def test_verified_revocation_and_malformed_route_clear_geometry(self):
        self.prepared()
        self.sync()
        fetch = self.client.event_route
        def malformed(key, event_id):
            result = fetch(key, event_id)
            result['route']['point_count'] = 999
            return result
        with patch.object(self.client, 'event_route', side_effect=malformed):
            with self.assertRaises(CompanionError):
                self.sync()
        with self.assertRaises(CompanionError):
            self.route()
        self.sync()
        def suspend_after(key, event_id):
            result = fetch(key, event_id)
            self.action('pair_suspend', self.aid)
            return result
        with patch.object(self.client, 'event_route', side_effect=suspend_after):
            with self.assertRaisesRegex(CompanionError, 'HTTP 401'):
                self.sync()
        self.assertFalse(self.file.exists())

    def test_maximum_route_and_disappearance_after_listing(self):
        self.prepared()
        # Valid worst-case point count, plenty of fractional coordinates;
        # preserve all segments, including the intentional gap.
        group = [[-120.1234567+i/10_000_000, 38.7654321] for i in range(2500)]
        segments = [group, [[-119.1234567+i/10_000_000, 38.1234567] for i in range(2500)]]
        self.attach(self.eid, {**self.trail, 'segments': segments})
        self.assertEqual(self.sync()['route_state'], 'SAVED_UNVERIFIED')
        result = self.route()
        self.assertEqual(result['route']['point_count'], 5000)
        self.assertEqual(len(result['route']['segments']), 2)
        self.assertLessEqual(self.file.stat().st_size, cache.MAX_ROUTE_CACHE_BYTES)
        fetch = self.client.event_route
        def remove_then_read(key, event_id):
            self.owner('community_event_route_remove', event_id)
            return fetch(key, event_id)
        with patch.object(self.client, 'event_route', side_effect=remove_then_read):
            self.assertEqual(self.sync()['route_state'], 'UNAVAILABLE')
        with self.assertRaises(CompanionError):
            self.route()

    def test_expiry_and_tampered_cache_never_expose_geometry(self):
        self.prepared()
        receipt = self.sync()
        with patch.object(cache.time, 'time', return_value=receipt['expires_at']):
            with self.assertRaisesRegex(CompanionError, 'expired'):
                self.route()
        self.assertFalse(self.file.exists())
        self.sync()
        value = json.loads(self.file.read_bytes())
        value['shared_route']['route']['name'] = 'Tampered'
        self.file.write_text(json.dumps(value))
        with self.assertRaises(CompanionError):
            self.route()
        cache.clear(self.directory)
        self.assertFalse(self.file.exists())

    def test_cli_offline_route_and_consent_gate(self):
        self.prepared()
        self.sync()
        self.sharing.stop()
        profile = Path(self.base)/'profile.json'
        profile.write_bytes(self.raw)
        tool = Path(__file__).resolve().parents[1]/'tools'/'companion_cache.py'
        common = ['--cache-dir', str(self.directory), '--profile', str(profile),
                  '--fingerprint', self.profile['certificate_sha256'], '--participant', self.aid,
                  '--route-event', self.eid]
        proc = subprocess.run([sys.executable, str(tool), 'offline-route', *common],
                              capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout)['route']['segments'], self.trail['segments'])
        proc = subprocess.run([sys.executable, str(tool), 'refresh', *common, '--confirm-cache'],
                              capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, 2)
        self.assertIn('--confirm-route', proc.stderr)


if __name__ == '__main__':
    unittest.main()
