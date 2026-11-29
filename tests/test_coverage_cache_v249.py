import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from openrf import coverage_overview as ov, coverage_cache_tools as tools
from test_coverage_overview_v229 import CoverageOverview

class CacheTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.layer={'carrier':'att','technology':'4G LTE 5/1 Mbps','environment':'Outdoor stationary (all)','count':1}
        self.path=CoverageOverview.fixture(self,'130077','att',[(-121,38),(-121.1,38.1)],state='06')
        self.cache=self.folder/'.overview-v1'
    def reset_memory(self):
        with ov._LOCK:
            ov._MEMORY.clear();ov._MEMORY_CELLS=0
    def test_scaled_disk_cache_and_replacement(self):
        base=ov._base_cells(self.path,self.layer)
        first=ov._scaled_cells(self.path,self.layer,8)
        self.assertEqual(sum(r[2] for r in first),sum(r[2] for r in base))
        self.reset_memory()
        with patch.object(ov,'_base_cells',side_effect=AssertionError('should reuse cached scale')):
            self.assertEqual(ov._scaled_cells(self.path,self.layer,8),first)
        self.path.unlink();self.path=CoverageOverview.fixture(self,'130077','att',[(-115,37)],state='06')
        self.assertNotEqual(ov._scaled_cells(self.path,self.layer,8),first)
    def test_trim_protects_source_and_unrelated_files(self):
        original=self.path.read_bytes();ov._scaled_cells(self.path,self.layer,8)
        other=self.cache/'unrelated.json';other.write_text('do not touch')
        self.assertGreater(tools.status(self.folder)[0][1],0)
        self.assertEqual(ov.trim_cache(self.cache,0),0)
        self.assertEqual(other.read_text(),'do not touch');self.assertEqual(self.path.read_bytes(),original)
        self.assertEqual(tools.status(self.folder)[0][1],0)
    def test_budget_and_corrupt_cache(self):
        expected=ov._scaled_cells(self.path,self.layer,8);self.reset_memory()
        for _,_,path in ov.cache_entries(self.cache): path.write_text('corrupt')
        self.assertEqual(ov._scaled_cells(self.path,self.layer,8),expected)
        self.reset_memory();ov.trim_cache(self.cache,0)
        with patch.dict(os.environ,{'OPENRF_COVERAGE_CACHE_MIB':'0'}):
            self.assertEqual(ov._scaled_cells(self.path,self.layer,8),expected)
            self.assertEqual(ov.cache_entries(self.cache),[])
    def test_eviction_uses_only_owned_entries(self):
        self.cache.mkdir(exist_ok=True)
        for idx in range(3): (self.cache/(f'{idx:024x}.json')).write_bytes(b'x'*100)
        with patch.object(ov,'disk_budget',return_value=180):
            new=self.cache/('f'*24+'.json');ov._save_cells(new,[1],['att'],8,[[1,2,3]])
            self.assertTrue(new.exists());self.assertLessEqual(sum(s for _,s,_ in ov.cache_entries(self.cache)),180)
    def test_warm_selected_state(self):
        self.assertGreater(tools.warm(self.folder,['06'],[8],lambda _:None),0)
        self.assertEqual(tools.warm(self.folder,['32'],[8],lambda _:None),0)
        self.assertTrue(ov.cache_entries(self.cache))
