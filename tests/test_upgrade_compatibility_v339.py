"""Historical-shape database migration and snapshot comparison contracts."""
import copy
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from openrf.storage import Repository

with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[1] / 'tools'), *sys.path]):
    from check_upgrade_compatibility import compare


class LegacyDatabaseCompatibilityTests(unittest.TestCase):
    def test_old_provenance_schema_migrates_without_rewriting_history(self):
        # Minimal historical-shape fixture, not a complete historical release.
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'old.sqlite3'
            with closing(sqlite3.connect(path)) as db, db:
                db.executescript('''
                    CREATE TABLE sessions (id INTEGER PRIMARY KEY, name TEXT NOT NULL,
                        started_at TEXT NOT NULL, ended_at TEXT, status TEXT NOT NULL);
                    CREATE TABLE observations (id INTEGER PRIMARY KEY, kind TEXT NOT NULL,
                        source TEXT NOT NULL, label TEXT NOT NULL, identifier TEXT NOT NULL DEFAULT '',
                        notes TEXT NOT NULL DEFAULT '', source_device TEXT NOT NULL DEFAULT '',
                        frequency_mhz REAL, rssi_dbm REAL, latitude REAL, longitude REAL,
                        accuracy_m REAL, observed_at TEXT NOT NULL,
                        session_id INTEGER REFERENCES sessions(id) ON DELETE SET NULL);
                    CREATE TABLE survey_captures (id INTEGER PRIMARY KEY, sensor_id TEXT NOT NULL,
                        interface TEXT NOT NULL, retrieved_at_utc TEXT NOT NULL, saved_at_utc TEXT NOT NULL,
                        freshness TEXT NOT NULL, result_count INTEGER NOT NULL, saved_count INTEGER NOT NULL,
                        session_id INTEGER REFERENCES sessions(id) ON DELETE SET NULL,
                        location_source TEXT NOT NULL DEFAULT 'NONE', latitude REAL, longitude REAL,
                        accuracy_m REAL, fix_age_seconds REAL);
                    INSERT INTO sessions VALUES (7,'Synthetic legacy session','2026-01-01T00:00:00Z',NULL,'ACTIVE');
                    INSERT INTO observations VALUES (23,'WIFI','MANUAL','Synthetic legacy note','fixture',
                        'π','Manual entry',2412,-63,0,0,12,'2026-01-01T00:00:00Z',7);
                    INSERT INTO survey_captures VALUES (19,'fixture','fixture','2026-01-01T00:00:00Z',
                        '2026-01-01T00:00:00Z','HISTORICAL',0,0,7,'NONE',NULL,NULL,NULL,NULL);
                ''')
                db.row_factory = sqlite3.Row
                originals = {name: dict(db.execute(f'SELECT * FROM {name}').fetchone())
                             for name in ('sessions', 'observations', 'survey_captures')}
            originals['sessions']['status'] = 'INTERRUPTED'
            repo = Repository(path)
            for _ in range(2):
                with repo._connect() as db:
                    for name, previous in originals.items():
                        row = dict(db.execute(f'SELECT * FROM {name}').fetchone())
                        self.assertEqual({key: row[key] for key in previous}, previous)
                    self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
                    self.assertFalse(db.execute('PRAGMA foreign_key_check').fetchall())
                    indexes = {row['name'] for row in db.execute('PRAGMA index_list(observations)')}
                    self.assertIn('idx_observations_session', indexes)
                observation = repo.get_observation(23)
                self.assertEqual(observation['location_source'], 'UNSPECIFIED')
                for key in ('fix_age_seconds', 'signal_quality_percent', 'survey_capture_id',
                            'timestamp_basis', 'device_reported_at_utc', 'hardware_id'):
                    self.assertIsNone(observation[key])
                self.assertEqual(repo.sessions()[0]['receiver_plan'], 'UNASSIGNED')
                self.assertIsNone(repo.captures()[0]['hardware_id'])
                repo = Repository(path)
            added = repo.add_observation({'label': 'Synthetic after migration'})
            self.assertGreater(added['id'], 23)
            self.assertEqual(repo.get_observation(23)['session_id'], 7)

    def test_snapshot_allows_only_documented_interruption(self):
        before = {'/api/sessions': {'sessions': [{'id': 7, 'status': 'ACTIVE', 'ended_at': None}]},
                  'settings': {'enabled': False, 'days': 73}}
        original = copy.deepcopy(before)
        after = copy.deepcopy(before)
        after['/api/sessions']['sessions'][0]['status'] = 'INTERRUPTED'
        compare(before, after)
        self.assertEqual(before, original)
        for bad in (before, {**after, 'settings': {'enabled': True, 'days': 73}},
                    {**after, 'unexpected': True}, {'/api/sessions': after['/api/sessions']}):
            with self.subTest(bad=bad), self.assertRaises(RuntimeError):
                compare(before, bad)


if __name__ == '__main__':
    unittest.main()
