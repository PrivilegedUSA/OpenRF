import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from test_animal_positions_v3102 import BODY, SCOPE, STAMP, packet
import test_animal_positions_v3102 as fixtures
from openrf.animal_tracking import telemetry, profiles
from openrf.storage import Repository
from openrf.mesh import MeshManager
from types import SimpleNamespace


def report(stamp=STAMP+2, battery=64, voltage=3.9):
    return dict(packet(), decoded={'portnum':'TELEMETRY_APP','telemetry':{'time':stamp,'deviceMetrics':{'batteryLevel':battery,'voltage':voltage}}})


class TelemetryTests(unittest.TestCase):
    setUp = fixtures.PositionTests.setUp

    def ingest(self, p, scope=SCOPE, received=STAMP+10):
        return telemetry.ingest(self.repo, scope, p, received_ms=received*1000)

    def snap(self, now=STAMP+10):
        with self.repo._connect() as db:
            return telemetry.snapshot(db, self.animal['assignment_id'], now_ms=now*1000)

    def test_order_and_conflict(self):
        self.assertEqual(self.ingest(report()), 'ACCEPTED')
        self.assertEqual(self.snap()['battery_percent'],64)
        original=self.snap()
        self.assertEqual(self.ingest(report(),received=STAMP+20),'DUPLICATE')
        self.assertEqual(self.snap(),original)
        self.repo=Repository(self.path)
        self.assertEqual(self.snap(),original)
        self.assertEqual(self.snap(STAMP+903)['freshness'],'STALE')
        self.assertEqual(self.snap(STAMP+1)['freshness'],'CLOCK_UNCERTAIN')
        self.assertEqual(self.ingest(report(STAMP+1)),'OLDER')
        self.assertEqual(self.ingest(report(battery=65)),'CONFLICT')
        self.assertIsNone(self.snap()['battery_percent'])
        self.assertEqual(self.ingest(report(STAMP+3,101)),'ACCEPTED')
        self.assertTrue(self.snap()['external_power_reported'])
        self.assertIsNone(self.snap()['battery_percent'])
        self.assertIsNone(profiles.listing(self.repo)['profiles'][0]['latest_position'])

    def test_invalid_scope_and_retirement(self):
        for p in (report(0),report(STAMP+11),report(battery=True),report(battery=102),report(voltage=float('nan')),report(voltage=0)):
            self.assertEqual(self.ingest(p),'INVALID')
        self.assertEqual(self.ingest(report(STAMP)),'BEFORE_ASSIGNMENT')
        self.assertEqual(self.ingest(report(),'other'),'UNASSIGNED')
        self.assertEqual(self.ingest(dict(report(),viaMqtt=True)),'IGNORED')
        self.assertEqual(self.ingest(report()),'ACCEPTED')
        with patch('openrf.animal_tracking.profiles.now_iso',return_value=datetime.fromtimestamp(STAMP+5,timezone.utc).isoformat()):
            profiles.change(self.repo,dict(BODY,action='update',id=self.animal['id'],revision=1,receiver_scope='',collar_id=''))
        self.assertIsNone(self.snap())

    def test_receiver_generation(self):
        callbacks=[]
        class Bridge:
            def __init__(self,port,callback):
                self.interface=SimpleNamespace(myInfo=SimpleNamespace(my_node_num=0x12345678));callbacks.append(callback)
            def close(self):return True
        manager=MeshManager(bridge_factory=Bridge,port_provider=lambda:['ttyUSB0'],position_sink=lambda scope,p:self.ingest(p,scope))
        self.addCleanup(manager.close)
        manager.connect({'port':'/dev/ttyUSB0'})
        callbacks[0](report());self.assertEqual(self.snap()['battery_percent'],64)
        manager.disconnect();callbacks[0](report(STAMP+3,65))
        self.assertEqual(self.snap()['battery_percent'],64)
        self.assertEqual(manager.messages()['messages'],[])
