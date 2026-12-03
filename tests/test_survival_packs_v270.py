import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from openrf.survival_library import Library
from openrf.survival_catalog import Catalog
from openrf.survival_downloads import Downloads
from openrf.survival_packs import select


def item(filename, size=1024, languages=('eng',)):
    return dict(id=filename,title=filename,filename=filename,size_bytes=size,languages=list(languages),acquisition_url='https://download.kiwix.org/zim/other/'+filename,updated='2026-10',rights='fixture')

class PackTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        base=Path(self.temp.name);self.root=base/'library';self.root.mkdir()
        self.lib=Library(base/'state.sqlite3');self.lib.set_root(self.root);Catalog(self.lib)
        self.manager=Downloads(self.lib,lambda *a,**kw:self.fail('Staging must not start a network request'));self.addCleanup(self.manager.close)
        self.items=[item('wikipedia_en_medicine_maxi_2026-08.zim'),item('wikipedia_en_medicine_nopic_2026-09.zim'),item('wikipedia_en_medicine_nopic_2026-10.zim'),item('ifixit_en_2026-10.zim'),item('appropedia_en_all_maxi_2026-10.zim'),item('wikibooks_en_all_nopic_2026-10.zim'),item('ham.stackexchange.com_en_all_2026-10.zim')]
        self.cache(self.items)
    def cache(self,items):
        with self.lib.connect() as db:db.execute('INSERT OR REPLACE INTO catalog_cache VALUES (1,?,?)',('fixture',json.dumps(items)))
    def plan(self,packs=None,profile='compact'):
        return self.manager.pack_plan(packs or ['essentials','medical','repair'],profile)
    def test_dedup_edition_and_missing(self):
        plan=self.plan();names=[x['filename'] for x in plan['resources']]
        self.assertEqual(len(names),len(set(names)));self.assertIn('wikipedia_en_medicine_nopic_2026-10.zim',names)
        self.assertNotIn('wikipedia_en_medicine_nopic_2026-09.zim',names);self.assertIn('Wikivoyage',plan['missing'])
        self.assertEqual(plan['additional_bytes'],len(names)*1024)
        self.assertIn('wikipedia_en_medicine_maxi_2026-08.zim',[x['filename'] for x in self.plan(profile='illustrated')['resources']])
    def test_stage_persistent_no_transfer_and_overlap(self):
        p=self.plan();result=self.manager.stage_pack(['essentials','medical','repair'],'compact',p['token'])
        self.assertEqual(result['staged'],len(p['resources']));self.assertIsNone(self.manager.active);self.assertTrue(all(j['state']=='paused' for j in self.manager.jobs()))
        other=Downloads(self.lib);self.addCleanup(other.close);self.assertEqual(len(other.jobs()),result['staged'])
        next_plan=self.plan();self.assertEqual(next_plan['additional_bytes'],0);self.assertFalse(next_plan['can_stage'])
        with self.assertRaises(ValueError):self.manager.stage_pack(['essentials','medical','repair'],'compact',p['token'])
    def test_existing_files_and_conflicts(self):
        (self.root/self.items[2]['filename']).write_bytes(b'x'*1024);(self.root/self.items[3]['filename']).write_bytes(b'wrong');self.lib.scan()
        records={x['filename']:x['state'] for x in self.plan()['resources']}
        self.assertEqual(records[self.items[2]['filename']],'local_match');self.assertEqual(records[self.items[3]['filename']],'destination_exists')
    def test_insufficient_storage_and_stale_plan(self):
        plan=self.plan();status=self.lib.status();status['free_bytes']=1
        with patch.object(self.lib,'status',return_value=status):
            self.assertFalse(self.plan()['can_stage'])
            with self.assertRaises(ValueError):self.manager.stage_pack(['essentials','medical','repair'],'compact',plan['token'])
        other=self.root.parent/'other';other.mkdir();self.lib.set_root(other)
        with self.assertRaises(ValueError):self.manager.stage_pack(['essentials','medical','repair'],'compact',plan['token'])
        self.assertFalse(self.manager.jobs())
    def test_unknown_size_language_and_fuzzy_names_excluded(self):
        items=[item('ifixit_en_2026-10.zim',None),item('ifixit_en_2026-11.zim',languages=('fra',)),item('fake_ifixit_en_2026-10.zim')]
        chosen,missing=select(items,['repair'],'compact');self.assertFalse(chosen);self.assertIn('iFixit repair guides',missing)
        for invalid in ([],['bogus'],['medical','medical'],[{}], 'medical'):
            with self.assertRaises(ValueError):select(self.items,invalid,'compact')
        with self.assertRaises(ValueError):select(self.items,['medical'],'unknown')
    def test_empty_catalog(self):
        with self.lib.connect() as db:db.execute('DELETE FROM catalog_cache')
        p=self.plan();self.assertFalse(p['can_stage']);self.assertIsNone(p['refreshed']);self.assertTrue(p['missing'])
