import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from datetime import datetime, timezone
from openrf.animal_tracking import positions, profiles
from openrf.storage import Repository
from openrf.mesh import MeshManager

SCOPE = 'meshtastic-12345678'
STAMP = 1_800_000_000
BODY = dict(action='create', confirm=True, name='Dog', species='Dog', notes='', receiver_scope=SCOPE, collar_id='!abcdef12')


def packet(fix=STAMP+1, **kw):
    return {'from': 0xabcdef12, 'fromId': '!abcdef12', 'id': 24, 'decoded': {'portnum':'POSITION_APP', 'position': dict(timestamp=fix, latitudeI=380000000, longitudeI=-1200000000, **kw)}}


class PositionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/'db'; self.repo = Repository(self.path)
        with patch('openrf.animal_tracking.profiles.now_iso', return_value=datetime.fromtimestamp(STAMP, timezone.utc).isoformat()):
            self.animal = profiles.change(self.repo, BODY)['profiles'][0]

    def ingest(self, p, scope=SCOPE, received=STAMP+10):
        return positions.ingest(self.repo, scope, p, received_ms=received*1000)

    def snap(self, now=STAMP+10):
        with self.repo._connect() as db:
            return positions.snapshot(db, self.animal['assignment_id'], now_ms=now*1000)

    def test_order_conflicts_and_restart(self):
        self.assertEqual(self.ingest(packet()), 'ACCEPTED')
        original = self.snap()
        self.assertEqual(original['fix_age_seconds'], 9)
        self.assertEqual(original['freshness'], 'RECENT')
        self.assertEqual(self.ingest(packet(), received=STAMP+20), 'DUPLICATE')
        self.assertEqual(self.snap(), original)
        self.repo = Repository(self.path)
        self.assertEqual(self.ingest(packet()), 'DUPLICATE')
        self.assertEqual(self.snap(STAMP+182)['freshness'], 'STALE')
        self.assertEqual(self.snap(STAMP)['freshness'], 'CLOCK_UNCERTAIN')
        self.assertEqual(self.ingest(packet(latitude=38.1)), 'INVALID')
        conflict = packet(); conflict['decoded']['position']['latitudeI'] += 1000
        self.assertEqual(self.ingest(conflict), 'CONFLICT')
        self.assertIsNone(self.snap()['latitude'])
        self.assertEqual(self.ingest(packet()), 'DUPLICATE')
        self.assertEqual(self.snap()['freshness'], 'CONFLICT')
        self.assertEqual(self.ingest(packet(STAMP+2)), 'ACCEPTED')
        self.assertEqual(self.ingest(packet()), 'OLDER')
        self.assertEqual(self.snap()['freshness'], 'RECENT')

    def test_invalid_and_scope(self):
        self.assertEqual(self.ingest(packet(), 'ranch'), 'UNASSIGNED')
        self.assertEqual(self.ingest(packet(STAMP)), 'BEFORE_ASSIGNMENT')
        for p in [packet(STAMP+11), packet(0), packet(True), packet(locationSource='LOC_MANUAL'), packet(timestampMillisAdjust=-1), packet(latitude=float('nan')), packet(latitude=10**1000)]:
            self.assertEqual(self.ingest(p), 'INVALID')
        missing = packet(); missing['decoded']['position'].pop('timestamp'); missing['decoded']['position']['time']=STAMP+1
        self.assertEqual(self.ingest(missing), 'INVALID')
        self.assertEqual(self.ingest(dict(packet(), viaMqtt=True)), 'IGNORED')
        self.assertEqual(self.ingest(dict(packet(), fromId='!12345678')), 'IGNORED')
        self.assertIsNone(self.snap())
        # SDK returns None for fromId until its node inventory knows the sender.
        self.assertEqual(self.ingest(dict(packet(), fromId=None)), 'ACCEPTED')

    def test_assignment_retirement(self):
        self.ingest(packet())
        with patch('openrf.animal_tracking.profiles.now_iso', return_value=datetime.fromtimestamp(STAMP+5, timezone.utc).isoformat()):
            new = profiles.change(self.repo, dict(BODY, action='update', id=self.animal['id'], revision=1, receiver_scope='', collar_id=''))['profiles'][0]
            profiles.change(self.repo, dict(BODY, action='update', id=new['id'], revision=new['revision']))
        self.assertIsNone(self.snap())
        self.assertEqual(self.ingest(packet()), 'BEFORE_ASSIGNMENT')
        self.assertEqual(self.ingest(packet(STAMP+6)), 'ACCEPTED')
        with self.repo._connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM animal_latest_positions').fetchone()[0], 1)
        profiles.change(self.repo, dict(action='delete', confirm=True, id=self.animal['id'], revision=3))
        with self.repo._connect() as db:
            self.assertEqual(db.execute('SELECT count(*) FROM animal_latest_positions').fetchone()[0], 0)

    def test_lifecycle(self):
        callbacks=[]
        class Bridge:
            def __init__(self, port, callback):
                self.interface=SimpleNamespace(myInfo=SimpleNamespace(my_node_num=0x12345678)); callbacks.append(callback)
            def close(self): return True
        manager=MeshManager(bridge_factory=Bridge, port_provider=lambda:['ttyUSB0'], position_sink=lambda scope,p:self.ingest(p,scope))
        self.addCleanup(manager.close)
        manager.connect({'port':'/dev/ttyUSB0'})
        self.assertEqual(manager.animal_receiver()['scope'], SCOPE)
        callbacks[0](packet())
        self.assertEqual(self.snap()['freshness'], 'RECENT')
        self.assertEqual(manager.messages()['messages'], [])
        manager.disconnect()
        callbacks[0](packet(STAMP+2))
        manager.connect({'port':'/dev/ttyUSB0'})
        callbacks[0](packet(STAMP+3))
        self.assertEqual(self.snap()['fix_utc_ms'], (STAMP+1)*1000)
        callbacks[1](packet(STAMP+4))
        self.assertEqual(self.snap()['fix_utc_ms'], (STAMP+4)*1000)
