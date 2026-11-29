import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from openrf import coverage_transfer as t, coverage_downloads as d

class QueueTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.dest=self.root/'coverage'; self.cat=self.root/'catalog.json'
        self.base='https://example.test/objects'
        self.env=patch.dict(os.environ,{'OPENRF_COVERAGE_CATALOG':str(self.cat),'OPENRF_COVERAGE_BASE_URL':self.base});self.env.start();self.addCleanup(self.env.stop)
        self.catalog()
    def catalog(self,change=False):
        self.cat.write_text(json.dumps(dict(format='openrf-coverage-distribution',version=1,packs=[dict(state=s,file=f'fcc-{s}-shared.sqlite3',bytes=100,download_bytes=100,sha256=('b' if change and s=='32' else 'a')*64,vintage='2026-06-30',filing='test',profiles=[dict(carrier='att')]) for s in ('06','32')])))
    def interrupted(self):
        m=t.Manager(self.dest)
        def fetch(folder,state,offer,base,stop,report):
            if state=='32': report('downloading',20,100);raise t.Paused()
            return 'installed'
        with patch.object(t,'fetch_pack',side_effect=fetch):
            m.start(['06','32']);m.thread.join(5)
        self.assertEqual(m.snapshot()['status'],'paused');return m
    def test_resume_preserves_completed_and_pins_offer(self):
        self.interrupted().close(); m=t.Manager(self.dest)
        self.assertEqual([i['status'] for i in m.snapshot()['items']],['installed','paused'])
        self.catalog(True)
        with self.assertRaisesRegex(ValueError,'catalog changed'):m.resume()
        self.catalog()
        with patch.object(t,'fetch_pack',return_value='installed') as fetch:
            m.resume();m.thread.join(5)
            self.assertEqual([call.args[1] for call in fetch.call_args_list],['32'])
        self.assertEqual(m.snapshot()['status'],'complete');self.assertEqual([i['status'] for i in m.snapshot()['items']],['installed','installed'])
        self.assertEqual(t.Manager(self.dest).snapshot()['status'],'complete')
    def test_crash_recovery_cancel_and_restart(self):
        m=self.interrupted();path=m._path();record=json.loads(path.read_text());record['job']['status']='running';record['job']['items'][1]['status']='hashing';path.write_text(json.dumps(record))
        r=t.Manager(self.dest);self.assertEqual(r.snapshot()['status'],'paused')
        with self.assertRaisesRegex(ValueError,'Resume or cancel'):r.start(['32'])
        self.assertEqual(r.cancel()['status'],'cancelled');self.assertEqual([i['status'] for i in r.snapshot()['items']],['installed','cancelled'])
        self.assertEqual(t.Manager(self.dest).snapshot()['status'],'cancelled')
        with patch.object(t,'fetch_pack',return_value='installed'):r.start(['32']);r.thread.join(5)
        self.assertEqual(r.snapshot()['status'],'complete')
    def test_running_cancel_and_cross_process_lock(self):
        m=t.Manager(self.dest);entered=threading.Event();release=threading.Event()
        def fetch(folder,state,offer,base,stop,report):
            entered.set();release.wait(5)
            if stop.is_set():raise t.Paused()
            return 'installed'
        with patch.object(t,'fetch_pack',side_effect=fetch):
            m.start(['06','32']);self.assertTrue(entered.wait(2))
            rival=t.Manager(self.dest)
            with self.assertRaisesRegex(ValueError,'owns'):rival.cancel()
            self.assertEqual(m.cancel()['status'],'cancelling');release.set();m.thread.join(5)
        self.assertEqual(m.snapshot()['status'],'cancelled');self.assertEqual([i['status'] for i in m.snapshot()['items']],['cancelled','cancelled'])
    def test_corrupt_journal_blocks_mutation(self):
        m=t.Manager(self.dest);p=m._path();p.parent.mkdir(parents=True);p.write_text('[]')
        self.assertEqual(t.Manager(self.dest).snapshot()['status'],'review')
        with self.assertRaisesRegex(ValueError,'journal'):m.start(['06'])
        self.assertEqual(p.read_text(),'[]')
    def test_disconnected_drive(self):
        self.dest.symlink_to(self.root/'missing',target_is_directory=True)
        inv=d.inventory(self.dest);self.assertTrue(inv['storage_disconnected']);self.assertEqual(inv['free_bytes'],0);self.assertFalse(inv['downloads_enabled'])
        with self.assertRaisesRegex(ValueError,'disconnected'):t.Manager(self.dest).start(['06'])
