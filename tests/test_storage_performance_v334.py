"""Database optimization contracts; deterministic fixtures, no timing assertions."""
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from openrf.storage import Repository


class StoragePerformanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = Repository(Path(self.temp.name) / 'fixture.sqlite3')

    def test_list_matches_original_shape_order_and_cap(self):
        with self.repo._connect() as db:
            db.execute('ALTER TABLE observations ADD COLUMN fixture_extension TEXT')
            db.executemany('''INSERT INTO observations(kind,source,label,observed_at,fixture_extension)
                VALUES ('MANUAL','DEMO',?,'2026-01-01T00:00:00+00:00',?)''',
                ((f'Synthetic {i}', 'π' if i % 2 else None) for i in range(10005)))
            expected = [dict(row) for row in db.execute('SELECT * FROM observations ORDER BY id DESC LIMIT 10000')]
        actual = self.repo.list_observations()
        self.assertEqual(actual, expected)
        self.assertEqual(list(actual[0]), list(expected[0]))
        self.assertEqual(len(actual), 10000)
        self.assertEqual(self.repo.stats()['observations'], 10005)

    def test_stats_counts_and_fresh_external_commits(self):
        self.assertEqual(self.repo.stats(), dict(observations=0, demo=0, mapped=0, sessions=0, captures=0))
        self.repo.begin_session('Synthetic investigation')
        self.repo.load_demo()
        self.repo.add_observation({'label': 'Synthetic unmapped'})
        with closing(sqlite3.connect(self.repo.path)) as db, db:
            db.execute("UPDATE observations SET latitude=0,longitude=0 WHERE source='MANUAL'")
        self.assertEqual(self.repo.stats(), dict(observations=6, demo=5, mapped=6, sessions=1, captures=0))
        self.repo.clear_demo()
        self.assertEqual(self.repo.stats()['mapped'], 1)

    def test_insert_readback_uses_single_connection_and_commits(self):
        with patch.object(self.repo, '_connect', wraps=self.repo._connect) as connect:
            result = self.repo.add_observation({'label': 'Synthetic', 'latitude': 0, 'longitude': 0})
            self.assertEqual(connect.call_count, 1)
        self.assertEqual(self.repo.get_observation(result['id']), result)
        self.assertEqual(result['location_source'], 'UNSPECIFIED')

    def test_indexes_recreated_on_existing_database_without_row_changes(self):
        item = self.repo.add_observation({'label': 'Synthetic retained'})
        with self.repo._connect() as db:
            db.execute('DROP INDEX idx_observations_session')
            db.execute('DROP INDEX idx_captures_session')
        reopened = Repository(self.repo.path)
        self.assertEqual(reopened.get_observation(item['id']), item)
        with reopened._connect() as db:
            for table, index in [('observations', 'idx_observations_session'), ('survey_captures', 'idx_captures_session')]:
                plan = db.execute(f'EXPLAIN QUERY PLAN SELECT * FROM {table} WHERE session_id=?', (1,)).fetchall()
                self.assertTrue(any(index in row[3] for row in plan), plan)
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')

    def test_capture_readback_does_not_load_history(self):
        from openrf.sensor_connections import browser_location_details
        scan = {'source': 'NETWORKMANAGER_WIFI', 'interface': 'fixture', 'records': [],
                'retrieved_at_utc': '2026-01-01T00:00:00+00:00', 'freshness': 'SYNTHETIC'}
        with patch.object(self.repo, '_connect', wraps=self.repo._connect) as connect:
            result = self.repo.store_wifi_capture(scan, [], None, browser_location_details(None))
            self.assertEqual(connect.call_count, 1)
        self.assertEqual(self.repo.captures(), [result])
        self.assertEqual(self.repo.stats()['captures'], 1)

    def test_qr_tables_loaded_only_on_valid_explicit_request(self):
        script = '''
import sys
from openrf.survival_qr import connection_qr
assert 'openrf.vendor_qrcode' not in sys.modules
try:
    connection_qr('https://example.com/')
except ValueError:
    pass
else:
    raise AssertionError('invalid guest URL accepted')
assert 'openrf.vendor_qrcode' not in sys.modules
assert connection_qr('http://127.0.0.1:1234/').startswith('data:image/png;base64,')
assert 'openrf.vendor_qrcode' in sys.modules
'''
        subprocess.run([sys.executable, '-c', script], cwd=Path(__file__).resolve().parents[1], check=True)


if __name__ == '__main__':
    unittest.main()
