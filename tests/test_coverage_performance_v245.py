import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from collections import defaultdict, OrderedDict

from openrf import coverage_compact as compact, coverage_overview as ov, coverage_read_cache as rc, fcc_coverage as fcc
from openrf.cellular_catalog import Catalog
import test_coverage_overview_v229 as fixtures


class CoveragePerformance(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name); self.folder=self.root/'fcc-coverage'; self.folder.mkdir()
        self.layer={'carrier':'att','technology':'4G LTE 5/1 Mbps','environment':'Outdoor stationary (all)','count':1}
        self.ca=self.fixture('06',-122,38)
        self.nv=self.fixture('32',-115,38)
        self.cat=Catalog(self.root/'catalog.sqlite3')

    def fixture(self,state,lon,lat):
        return fixtures.CoverageOverview.fixture(self,'130077','att',[(lon,lat)],state=state)

    def test_prune_only_verified_outside_packs(self):
        box=(-122.1,37.9,-121.9,38.1)
        # Warm the disposable verification cache, then ensure only California's
        # detail query is executed. Full selected source diagnostics are retained.
        self.cat.view(box,[],['att'])
        with patch('openrf.fcc_coverage.view_pack', wraps=fcc.view_pack) as read:
            result=self.cat.view(box,[],['att'])
            self.assertEqual([call.args[0] for call in read.call_args_list],[self.ca])
            self.assertEqual(len(result['coverage']),1)
            self.assertEqual(len(result['coverage_sources']['att']),2)
        # State label is not trusted: an anomalous pack must remain visible.
        self.fixture('01',-122,38)
        self.assertEqual(len(self.cat.view(box,[],['att'])['coverage']),2)
        with patch('openrf.coverage_overview._has_spatial_candidates',wraps=ov._has_spatial_candidates) as probe:
            self.cat.view((-124,35,-121,42),[],['att'])
            self.assertNotIn(self.nv,[c.args[0] for c in probe.call_args_list])

    def test_inventory_cache_activation_and_removal(self):
        with patch('openrf.coverage_read_cache.pack_metadata',wraps=fcc.pack_metadata) as read:
            self.cat.metadata(); self.cat.metadata(); self.assertEqual(read.call_count,1)
            self.cat.status(); self.assertEqual(read.call_count,2)
            self.fixture('04',-112,34); self.assertEqual(len(self.cat.metadata()),3)
            self.assertEqual(read.call_count,3)
            compact.optimize(self.folder,'06',lambda _:None)
            compact.set_active(self.folder,'06',True,standalone=True)
            self.assertTrue(any('compact-v2' in p['fcc_file'] for p in self.cat.metadata().values()))
            compact.set_active(self.folder,'06',False)
            self.assertFalse(any('compact-v2' in p['fcc_file'] for p in self.cat.metadata().values()))
            self.nv.unlink(); self.assertFalse(any(p['pack']=='FCC state 32' for p in self.cat.metadata().values()))

    def test_replacement_invalidates_extent_and_memory(self):
        box=(-122.1,37.9,-121.9,38.1)
        self.assertFalse(rc.may_intersect(self.nv,'32',box))
        self.assertEqual(sum(v[2] for v in ov._base_cells(self.nv,self.layer)),1)
        with patch('pathlib.Path.read_text',side_effect=AssertionError('RAM cache should be used')):
            self.assertEqual(sum(v[2] for v in ov._base_cells(self.nv,self.layer)),1)
        self.nv.unlink(); self.fixture('32',-122,38)
        self.assertTrue(rc.may_intersect(self.nv,'32',box))
        self.assertEqual(ov._base_cells(self.nv,self.layer),ov._base_cells(self.ca,self.layer))

    def test_dateline_pruning(self):
        ak=self.fixture('02',179.8,52)
        self.assertTrue(rc.may_intersect(ak,'02',(170,50,-170,55)))
        self.assertFalse(rc.may_intersect(ak,'02',(-125,35,-120,40)))
        self.assertEqual(sum(p['reports'] for p in self.cat.view((170,50,-170,55),[],['att'])['coverage']),1)

    def test_streamed_overview_matches_previous_grid(self):
        # Compare the previous binning algorithm at several budgets, including
        # edge bins which only enter the viewport after coarsening.
        sources=[[[1800+x,4000+y,1+x+y] for x in range(25) for y in range(12)],
                 [[1820+x,4005+y,2] for x in range(35) for y in range(10)]]
        bounds=(-124,34.9,-121.8,35.5)
        for budget in (5,35,200,3000):
            factor=1; span=max(bounds[2]-bounds[0],bounds[3]-bounds[1])
            while span*ov.BASE/factor>180: factor*=2
            while True:
                expected=defaultdict(int); step=factor/ov.BASE
                for cells in sources:
                    for x,y,count in cells:
                        ix,iy=x//factor,y//factor; w=ix*step-180; s=iy*step-90
                        if ov._intersects(w,s,min(180,w+step),min(90,s+step),bounds): expected[ix,iy]+=count
                if len(expected)<=min(ov.MAX_CELLS,budget//5): break
                factor*=2
            with patch.object(ov,'_has_spatial_candidates',return_value=True),patch.object(ov,'_base_cells',side_effect=sources):
                actual,actual_step=ov.overview([(self.ca,self.layer),(self.nv,self.layer)],bounds,budget)
            self.assertEqual(actual_step,step)
            self.assertEqual([(p['polygon'][0][0],p['reports']) for p in actual], [([ix*step-180,iy*step-90],count) for (ix,iy),count in sorted(expected.items())])

    def test_memory_bound(self):
        with patch.object(ov,'_MEMORY',OrderedDict()),patch.object(ov,'_MEMORY_CELLS',0),patch.object(ov,'_MEMORY_MAX_CELLS',3),patch.object(ov,'_MEMORY_MAX_ENTRIES',2):
            ov._remember('a',[[0],[1]]); ov._remember('b',[[2],[3]])
            self.assertEqual(list(ov._MEMORY),['b']); self.assertEqual(ov._MEMORY_CELLS,2)
            ov._remember('large',[[0]]*4); self.assertNotIn('large',ov._MEMORY)

if __name__=='__main__': unittest.main()
