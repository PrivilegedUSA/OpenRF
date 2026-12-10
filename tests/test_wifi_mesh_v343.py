import json
import subprocess
import unittest
from openrf.field_network import _mesh_peer_counts, _mesh_readiness


def station(mac, state=None):
    return f'Station {mac} (on mesh0)\n\tsignal: -60 dBm\n' + (f'\tmesh plink: {state}\n' if state else '')


class MeshReadinessTests(unittest.TestCase):
    def test_aggregate_and_privacy(self):
        output = station('02:00:00:00:00:01', 'ESTAB') + station('02:00:00:00:00:02', 'HOLDING') + station('02:00:00:00:00:03')
        def run(args, **kwargs):
            self.assertEqual(args, ['iw', 'dev', 'mesh0', 'station', 'dump'])
            self.assertEqual(kwargs['timeout'], 2)
            return subprocess.CompletedProcess(args, 0, output)
        result = _mesh_peer_counts('mesh0', lambda _: 'iw', run)
        self.assertEqual(result, {'peer_status': 'partial', 'peer_entries': 3, 'established_peer_links': 1, 'unknown_peer_states': 1})
        self.assertNotIn('02:00', json.dumps(result))
        self.assertNotIn('signal', json.dumps(result))

    def test_empty_vs_invalid(self):
        for output, expected in [('', 'reported'), ('garbage', 'unavailable'), ('x'*65537, 'unavailable'), (station('02:00:00:00:00:01','ESTAB')*2,'unavailable')]:
            with self.subTest(expected=expected):
                result = _mesh_peer_counts('mesh0', lambda _: 'iw', lambda args, **kw: subprocess.CompletedProcess(args, 0, output))
                self.assertEqual(result['peer_status'], expected)
                self.assertEqual(result['established_peer_links'], 0 if expected == 'reported' else None)
        self.assertIsNone(_mesh_peer_counts('mesh0', lambda _: 'iw', lambda args, **kw: subprocess.CompletedProcess(args, 1, ''))['peer_entries'])

    def test_scope_and_bound(self):
        interfaces = [{'name': f'mesh{i}', 'phy': f'phy{i}', 'classification': 'ordinary_wifi_candidate', 'os_reports_mesh_point_mode': True} for i in range(6)]
        interfaces.append({'name':'halow0','phy':'phy8','classification':'halow_driver_candidate','os_reports_mesh_point_mode':True})
        commands = []
        def run(args, **kwargs):
            commands.append(args)
            return subprocess.CompletedProcess(args, 0, '\ttype mesh point\n' if args[-1]=='info' else '')
        passive = _mesh_readiness(interfaces, lambda _: 'iw', run, False)
        self.assertFalse(commands)
        self.assertTrue(all(i['peer_status']=='not_inspected' for i in passive['interfaces']))
        report = _mesh_readiness(interfaces, lambda _: 'iw', run, True)
        self.assertEqual(len(commands), 8)
        self.assertEqual(len(report['interfaces']), 6)
        self.assertTrue(report['inspection_limited'])
        self.assertFalse(report['failover_verified'])
        self.assertFalse(report['route_redundancy_verified'])
        self.assertFalse(report['activation_available'])
        self.assertEqual(report['interfaces'][4]['peer_status'], 'not_inspected')

    def test_nonmesh_never_queries_peers(self):
        def run(args, **kw):
            self.assertEqual(args[-1], 'info')
            return subprocess.CompletedProcess(args, 0, '\ttype managed\n')
        report = _mesh_readiness([{'name':'wlan0','phy':'phy0','classification':'ordinary_wifi_candidate','os_reports_mesh_point_mode':True}], lambda _: 'iw', run, True)
        self.assertEqual(report['interfaces'][0]['peer_status'], 'not_mesh_point')
        self.assertIsNone(report['interfaces'][0]['peer_entries'])
