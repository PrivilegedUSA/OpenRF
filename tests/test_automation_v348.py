"""Phase 8B: typed conditions, legacy migration and preview safety."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from openrf import automation as a
from openrf.storage import Repository


class ThresholdTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'db.sqlite'
        self.repo = Repository(self.path)
        self.body = dict(action='create', confirmed=True, name='Low power',
                         event_type='device.battery_low', message='Check power')

    def create(self, **kw):
        return a.change(self.repo, {**self.body, **kw})['rules'][0]

    def enable(self, rule):
        a.change(self.repo, dict(action='set_enabled', confirmed=True, id=rule['id'], enabled=True))

    def test_inclusive_threshold_and_unknown(self):
        r = self.create(threshold_percent=20.5)
        self.enable(r)
        before = a.listing(self.repo)
        for value, state in [(None,'unknown'),(0,'matched'),(20.5,'matched'),(20.6,'not_matched'),(100,'not_matched')]:
            with self.subTest(value=value):
                result = a.preview(self.repo, r['event_type'], value)
                self.assertEqual(result['conditions'][0]['state'], state)
                self.assertEqual(bool(result['matches']), state == 'matched')
                self.assertEqual(result['actions_executed'], 0)
                self.assertEqual(result['event']['evidence'], 'SIMULATED')
        self.assertEqual(before, a.listing(self.repo))
        self.assertEqual(a.preview(self.repo, 'device.storage_low', 1)['matches'], [])

    def test_edit_disables_and_remove(self):
        r = self.create(threshold_percent=20)
        self.enable(r)
        for v in (10, None):
            rule = a.change(self.repo, dict(action='set_threshold', confirmed=True, id=r['id'], threshold_percent=v))['rules'][0]
            self.assertFalse(rule['enabled'])
            self.assertEqual(rule['threshold_percent'], v)
            self.repo = Repository(self.path)
            self.assertEqual(a.listing(self.repo)['rules'][0], rule)
            self.enable(rule)
        self.assertEqual(len(a.preview(self.repo, r['event_type'])['matches']), 1)

    def test_invalid_values_and_types(self):
        for v in (-1,101,True,'20',None,[],float('nan'),float('inf'),10**500):
            with self.subTest(value=v), self.assertRaises(ValueError):
                self.create(threshold_percent=v)
            with self.assertRaises(ValueError):
                a.change(self.repo, dict(action='preview', event_type=self.body['event_type'], value_percent=v))
        self.assertEqual(a.listing(self.repo)['rules'], [])
        for event in ('weather.alert','radio.observation','hardware.unavailable'):
            with self.assertRaises(ValueError): self.create(event_type=event, threshold_percent=20)
            with self.assertRaises(ValueError): a.preview(self.repo,event,20)
        rule = self.create(event_type='weather.alert')
        with self.assertRaises(ValueError): a.change(self.repo,dict(action='set_threshold',confirmed=True,id=rule['id'],threshold_percent=20))
        with self.assertRaises(ValueError): a.change(self.repo,dict(action='set_threshold',confirmed=False,id=rule['id'],threshold_percent=None))

    def test_legacy_upgrade(self):
        with self.repo._connect() as db:
            db.execute('DROP TABLE automation_rules')
            db.execute('CREATE TABLE automation_rules(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,event_type TEXT NOT NULL,message TEXT NOT NULL,enabled INTEGER NOT NULL,created_at_utc TEXT NOT NULL)')
            db.execute("INSERT INTO automation_rules VALUES(17,'Legacy','device.storage_low','Free space',1,'2026-01-01')")
        for _ in range(2):
            self.repo = Repository(self.path)
            r = a.listing(self.repo)['rules'][0]
            self.assertEqual(r['id'],17)
            self.assertIsNone(r['threshold_percent'])
            self.assertTrue(r['enabled'])
            self.assertEqual(a.preview(self.repo,'device.storage_low')['matches'],[r])
        self.assertGreater(self.create()['id'],17)
