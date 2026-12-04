import json
import tempfile
import unittest
from pathlib import Path
from http.client import HTTPConnection
import threading
from unittest.mock import patch
from openrf import coverage_downloads as d, coverage_compact as c
from openrf.server import create_server
from openrf.storage import Repository
import test_coverage_compact_v232 as fixtures


def offer(state='06',vintage='2026-11-24'):
    return dict(state=state,file=f'fcc-{state}-shared.sqlite3',bytes=12345,sha256='a'*64,
                filing='J26',vintage=vintage,profiles=[dict(carrier='att')])


def draft(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(dict(format='openrf-coverage-distribution-draft',version=1,packs=rows)))


class DownloadPlannerTest(unittest.TestCase):
    def test_regions_and_state_mapping(self):
        self.assertEqual(len(d.NAMES),51)
        codes=[s for r in d.REGIONS.values() for s in r.split()]
        self.assertEqual(len(set(codes)),len(codes))
        self.assertEqual(d.NAMES['20'],'Kansas')
        self.assertEqual(d.STATE_REGION['11'],'South')
        self.assertEqual(d.STATE_REGION['06'],'West')

    def test_read_only_inventory_with_symlink_and_compiler_draft(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ', {'OPENRF_COVERAGE_CATALOG':''}):
            root=Path(tmp); actual=root/'external'/'fcc-coverage'; actual.mkdir(parents=True)
            link=root/'fcc-coverage';link.symlink_to(actual,target_is_directory=True)
            original=fixtures.CompactTest.fixture(self,actual,'130077','att',[('892aa8458c7ffff',-121,38)])
            pack=c.optimize(actual,'06',lambda _:None);c.set_active(actual,'06',True,standalone=True)
            flag=pack.with_suffix('.active'); before={p:p.read_bytes() for p in (pack,flag,original)}
            inactive=c.compact_target(actual,'32');inactive.write_bytes(b'incomplete')
            catalog=actual.parent/'fcc-nationwide'/'distribution-manifest.json';draft(catalog,[offer(),offer('04')])
            result=d.inventory(link); rows={r['state']:r for r in result['states']}
            self.assertEqual(rows['06']['status'],'active');self.assertEqual(rows['06']['update'],'newer_revision')
            self.assertEqual(rows['06']['bytes'],pack.stat().st_size);self.assertEqual(rows['06']['original_bytes'],original.stat().st_size)
            self.assertEqual(rows['32']['status'],'inactive');self.assertEqual(rows['04']['status'],'missing')
            self.assertEqual(rows['04']['offer']['bytes'],12345);self.assertIsNone(rows['04']['offer']['download_bytes'])
            self.assertFalse(result['downloads_enabled']);self.assertEqual(result['catalog'],'openrf-coverage-distribution-draft')
            self.assertEqual(before,{p:p.read_bytes() for p in before})
            draft(catalog,[offer(vintage='2026-11-10')]);self.assertEqual(d.inventory(link)['states'][4]['update'],'same_revision')

    def test_invalid_catalog_is_not_used(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); file=root/'catalog.json'; folder=root/'absent'
            for rows in ([offer(),offer()],[dict(offer(),file='../bad')],[dict(offer(),bytes=True)],[dict(offer(),vintage='bad')]):
                draft(file,rows)
                result=d.inventory(folder,file)
                self.assertTrue(result['catalog_error']);self.assertTrue(all(r['offer'] is None for r in result['states']))
                self.assertFalse(folder.exists())

    def test_http_inventory_and_static(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ', {'OPENRF_COVERAGE_CATALOG':''}):
            server=create_server(Repository(Path(tmp)/'main.sqlite'),port=0, require_auth=False)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                conn=HTTPConnection('127.0.0.1',server.server_address[1],timeout=10)
                conn.request('GET','/api/cellular/coverage/downloads/status');res=conn.getresponse()
                self.assertEqual(res.status,200);self.assertEqual(len(json.loads(res.read())['states']),51);conn.close()
                conn=HTTPConnection('127.0.0.1',server.server_address[1],timeout=10)
                conn.request('GET','/static/coverage-downloads.js');res=conn.getresponse();self.assertEqual(res.status,200);self.assertIn(b'function plan',res.read());conn.close()
            finally:server.shutdown();server.server_close();thread.join(3)
