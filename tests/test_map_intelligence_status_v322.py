"""Phase 4I: local inventory, freshness, error isolation and authenticated API."""
from datetime import datetime, timedelta, timezone
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest

from openrf import map_hazards, map_intelligence
from openrf.map_intelligence_status import inventory, LAYERS
from openrf.server import create_server
from openrf.storage import Repository


def payload(features=(), date=''):
    return dict(geojson=json.dumps({'type':'FeatureCollection','features':list(features)}),
                source='Fixture <b>literal</b>', source_timestamp=date,
                rights_confirmed=True, replace_confirmed=True)


class IntelligenceInventoryTests(unittest.TestCase):
    def test_all_missing_and_complete_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            result=inventory(Path(tmp))
            self.assertEqual(len(result['rows']),13)
            self.assertEqual({key for key,_ in LAYERS}, map_hazards.LAYERS | {'repeaters'})
            self.assertTrue(all(r['state']=='missing' and not r['offline_available'] and r['feature_count'] is None for r in result['rows']))
            self.assertEqual(result['basemap_readiness'],'not_checked')
            self.assertEqual(result['geographic_coverage'],'not_verified')
            self.assertFalse(result['live'])
            self.assertEqual(list(Path(tmp).iterdir()),[])

    def test_mixed_states_and_provenance(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            old=(datetime.now(timezone.utc)-timedelta(days=2)).isoformat()
            map_hazards.replace(folder,'wildfires',payload(date=old))
            map_hazards.replace(folder,'hospitals',payload([{'type':'Feature','geometry':{'type':'Point','coordinates':[0,0]},'properties':{'name':'Fixture'}}]))
            asof=(datetime.now(timezone.utc).date()-timedelta(days=91)).isoformat()
            map_intelligence.replace(folder,dict(csv='callsign,latitude,longitude,output_mhz\nFIXTURE,0,0,145.0\n',source='Fixture directory',source_date=asof,rights_confirmed=True,replace_confirmed=True))
            corrupt=folder/'intelligence-floods.json'; corrupt.write_text('{broken')
            (folder/'intelligence-evacuation.json').symlink_to(corrupt)
            before={p.name:p.read_bytes() for p in folder.iterdir() if not p.is_symlink()}
            rows={r['id']:r for r in inventory(folder)['rows']}
            self.assertEqual(rows['repeaters']['freshness'],'stale')
            self.assertEqual(rows['repeaters']['source_date'],asof)
            self.assertEqual(rows['repeaters']['stale_rule'],'greater_than')
            self.assertEqual(rows['wildfires']['state'],'saved_empty')
            self.assertEqual(rows['wildfires']['feature_count'],0)
            self.assertTrue(rows['wildfires']['offline_available'])
            self.assertEqual(rows['wildfires']['freshness'],'stale')
            self.assertEqual(rows['hospitals']['state'],'saved')
            self.assertEqual(rows['hospitals']['freshness'],'unknown')
            self.assertEqual(rows['hospitals']['source'],'Fixture <b>literal</b>')
            self.assertEqual(rows['hospitals']['feature_count'],1)
            self.assertEqual(rows['water-sources']['stale_after_days'],30)
            for key in ['floods','evacuation']:
                self.assertEqual(rows[key]['state'],'unavailable')
                self.assertFalse(rows[key]['offline_available'])
            self.assertEqual(before,{p.name:p.read_bytes() for p in folder.iterdir() if not p.is_symlink()})
            self.assertNotIn('collection',rows['hospitals'])
            self.assertNotIn('records',rows['repeaters'])

    def test_dated_snapshot_and_replacement(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            recent=(datetime.now(timezone.utc)-timedelta(hours=1)).isoformat()
            map_hazards.replace(folder,'road-closures',payload(date=recent))
            row=next(r for r in inventory(folder)['rows'] if r['id']=='road-closures')
            self.assertEqual(row['freshness'],'dated')
            self.assertGreaterEqual(row['source_age_seconds'],3600)
            self.assertEqual(row['stale_after_days'],1)
            map_hazards.replace(folder,'road-closures',payload())
            row=next(r for r in inventory(folder)['rows'] if r['id']=='road-closures')
            self.assertEqual(row['freshness'],'unknown')
            self.assertIsNone(row['source_timestamp'])

    def test_authenticated_local_read_only_route(self):
        with tempfile.TemporaryDirectory() as tmp:
            server=create_server(Repository(Path(tmp)/'local.sqlite3'),port=0)
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            def req(auth=True, suffix=''):
                conn=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                try:
                    conn.request('GET','/api/maps/intelligence/status'+suffix,headers={'Authorization':'Bearer '+server.admin_token} if auth else {})
                    res=conn.getresponse(); return res.status,res.read()
                finally: conn.close()
            try:
                self.assertEqual(req(False)[0],401)
                status,raw=req();self.assertEqual(status,200)
                self.assertEqual(len(json.loads(raw)['rows']),13)
                self.assertEqual(req(suffix='?unexpected=1')[0],400)
            finally:
                server.shutdown();server.server_close();worker.join(timeout=5)
