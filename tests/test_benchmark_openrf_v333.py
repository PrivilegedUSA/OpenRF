"""Deterministic benchmark contracts; no wall-clock performance gates."""
import importlib.util
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from openrf.storage import Repository

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'tools/benchmark_openrf.py'
spec = importlib.util.spec_from_file_location('benchmark_openrf', SCRIPT)
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)


class BenchmarkContracts(unittest.TestCase):
    def test_nearest_rank_and_median(self):
        self.assertEqual(bench.summarize(list(range(20, 0, -1))),
                         dict(count=20, min_ms=1, median_ms=10.5, p95_ms=19, max_ms=20))
        self.assertEqual(bench.summarize([2])['p95_ms'], 2)

    def test_invalid_samples(self):
        for values in ([], [-1], [float('nan')], [float('inf')]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                bench.summarize(values)

    def test_fixture_is_explicitly_synthetic(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = Repository(Path(folder) / 'fixture.sqlite3')
            bench.seed(repo.path, 3)
            self.assertEqual(repo.stats()['observations'], 3)
            self.assertEqual(repo.stats()['demo'], 3)
            self.assertTrue(all(r['label'].startswith('SYNTHETIC') and r['latitude'] is None
                                and r['frequency_mhz'] is None for r in repo.list_observations()))
            with closing(sqlite3.connect(repo.path)) as db:
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')

    def test_network_guard(self):
        bench.network_guard('socket.connect', (None, ('127.0.0.1', 12345)), 12345)
        bench.network_guard('socket.bind', (None, ('127.0.0.1', 0)))
        for event, arguments in [('socket.connect', (None, ('192.0.2.1', 80))),
                                 ('socket.bind', (None, ('0.0.0.0', 80))),
                                 ('socket.connect', (None, '/tmp/native.sock')),
                                 ('socket.connect', (None, ('127.0.0.1', 8080))),
                                 ('socket.getaddrinfo', ('example.invalid', 80)),
                                 ('subprocess.Popen', ())]:
            with self.subTest(event=event), self.assertRaises(RuntimeError):
                bench.network_guard(event, arguments)

    def test_worker_rejects_nonempty_home(self):
        with tempfile.TemporaryDirectory() as folder:
            sentinel = Path(folder) / 'sentinel'
            sentinel.write_text('preserve')
            result = subprocess.run([sys.executable, str(SCRIPT), '--worker', '--profile', 'full'],
                                    env=dict(os.environ, HOME=folder, OPENRF_BENCH_ROOT=folder),
                                    capture_output=True, text=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('empty disposable benchmark home', result.stderr)
            self.assertEqual(sentinel.read_text(), 'preserve')

    def test_invalid_workload_rejected(self):
        result = subprocess.run([sys.executable, str(SCRIPT), '--rows', '0'], capture_output=True,
                                text=True, timeout=10)
        self.assertEqual(result.returncode, 2)


if __name__ == '__main__':
    unittest.main()
