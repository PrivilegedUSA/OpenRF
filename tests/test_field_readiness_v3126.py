"""Unified preflight remains local, independent, sanitized and non-certifying."""
import http.client
import json
from pathlib import Path
import tempfile
from threading import Thread
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from openrf import field_readiness as field
from openrf.device_survival import PREFLIGHT
from openrf.server import create_server
from openrf.storage import Repository


class FieldReadinessTests(unittest.TestCase):
    def test_independent_sources_and_privacy(self):
        server = SimpleNamespace(map_directory=Path('/private/region'), terrain_directory=Path('/private/terrain'),
            repository=SimpleNamespace(path=Path('/private/records.db')),
            survival_library=SimpleNamespace(status=lambda: {'storage':'directory_changed','root':'/private/library'}),
            emergency_store=SimpleNamespace(preflight=lambda:[{'key':key,'confirmed':True,'confirmed_utc':'secret'} for key in PREFLIGHT]))
        layers = [{'state':'saved','freshness':'stale','source':'private source'}, {'state':'saved_empty','freshness':'unknown'}] + [{'state':'missing'}]*10 + [{'state':'unavailable'}]
        with patch.object(field, '_routing_status', return_value={'reachable':True,'detail':'private detail'}), \
             patch.object(field.vector_maps, 'status', side_effect=OSError('/private/vector')), \
             patch.object(field.offline_maps,'available_maps',return_value=[{'name':'private map'}]), \
             patch.object(field.map_areas,'list_areas',return_value=[{'name':'private plan'}]), \
             patch.object(field.terrain_hgt,'list_tiles',return_value=[]), \
             patch.object(field.map_intelligence_status,'inventory',return_value={'rows':layers}), \
             patch.object(field.device_survival,'storage_status',return_value={'storage':{'state':'OS_REPORTED','free_bytes':1,'total_bytes':2**34}}), \
             patch.object(field.device_survival,'power_status',return_value={'battery':{'batteries':[{'capacity_percent':0,'name':'private battery'}]}}), \
             patch('socket.create_connection',side_effect=AssertionError('external connection')), \
             patch('subprocess.Popen',side_effect=AssertionError('process')):
            data=field.snapshot(server)
        rows={r['id']:r for r in data['rows']}
        self.assertEqual(len(rows),14)
        self.assertEqual(rows['routing']['state'],'reported')
        self.assertEqual(rows['vector']['state'],'unknown')
        self.assertEqual(rows['raster']['state'],'reported')
        self.assertEqual(rows['areas']['state'],'reported')
        self.assertEqual(rows['terrain']['state'],'unknown')
        for key in ('references','library','storage','battery'):
            self.assertEqual(rows[key]['state'],'attention')
        self.assertIn('1 saved, 1 saved-empty, 10 missing, 1 unavailable; 1 stale, 1 unknown freshness',rows['references']['detail'])
        self.assertIn('6 of 6',rows['checklist']['detail'])
        for key in ('checklist','gps','communications','backup','offline_test'):
            self.assertEqual(rows[key]['state'],'unknown')
        self.assertTrue(data['read_only'])
        for key in ('external_requests','gps_fix_checked','hardware_verified','overall_readiness_verified'):
            self.assertIs(data[key],False)
        self.assertNotIn('private',json.dumps(data).replace('private backup',''))
        self.assertNotIn('secret',json.dumps(data))

    def test_real_empty_local_inventory_authenticated_route(self):
        with tempfile.TemporaryDirectory() as tmp:
            server=create_server(Repository(Path(tmp)/'local.sqlite3'),port=0)
            worker=Thread(target=server.serve_forever,daemon=True);worker.start()
            try:
                def get(suffix='',auth=True):
                    conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=15)
                    try:
                        conn.request('GET','/api/device/field-readiness'+suffix,headers={'Authorization':'Bearer '+server.admin_token} if auth else {})
                        r=conn.getresponse();return r.status,r.read()
                    finally: conn.close()
                with patch.object(field,'_routing_status',return_value={'reachable':False}) as probe:
                    self.assertEqual(get(auth=False)[0],401)
                    self.assertEqual(get('?scope=all')[0],400)
                    probe.assert_not_called()
                    before=server.emergency_store.preflight()
                    status,body=get();self.assertEqual(status,200)
                    probe.assert_called_once()
                data=json.loads(body); rows={r['id']:r for r in data['rows']}
                self.assertEqual(rows['routing']['state'],'attention')
                self.assertEqual(rows['raster']['state'],'attention')
                self.assertIn('13 missing',rows['references']['detail'])
                self.assertEqual(server.emergency_store.preflight(),before)
                self.assertNotIn(tmp,body.decode())
            finally:
                server.shutdown();worker.join(timeout=5);server.server_close()

    def test_invalid_source_does_not_hide_other_checks(self):
        server=SimpleNamespace(map_directory=Path('/x'),terrain_directory=Path('/x'),repository=SimpleNamespace(path=Path('/x')),survival_library=None,emergency_store=SimpleNamespace(preflight=lambda:[]))
        with patch.object(field,'_routing_status',side_effect=OSError('secret')), \
             patch.object(field.offline_maps,'available_maps',side_effect=AttributeError('malformed map metadata')), \
             patch.object(field.map_intelligence_status,'inventory',return_value={'rows':[]}), \
             patch.object(field.device_survival,'storage_status',return_value={'storage':{'state':'OS_REPORTED','free_bytes':True,'total_bytes':10}}):
            rows={r['id']:r for r in field.snapshot(server)['rows']}
        for key in ('routing','raster','references','storage','library','checklist'):
            self.assertEqual(rows[key]['state'],'unknown')
        self.assertEqual(len(rows),14)
