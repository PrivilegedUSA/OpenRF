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

    def test_resource_deltas_are_signed_and_exclude_peak(self):
        before = dict(rss_kib=100, threads=2, open_fds=6, peak_rss_kib=200)
        after = dict(rss_kib=110, threads=1, open_fds=6, peak_rss_kib=300)
        self.assertEqual(bench.resource_delta(before, after),
                         dict(rss_kib=10, threads=-1, open_fds=0))

    def test_invalid_endurance_budget_rejected(self):
        for options in (['--endurance-cycles', '-1'], ['--endurance-cycles', '121'],
                        ['--endurance-cycles', '120', '--cycle-idle-seconds', '10'],
                        ['--cycle-idle-seconds', 'nan']):
            with self.subTest(options=options):
                result = subprocess.run([sys.executable, str(SCRIPT), *options],
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 2)

    @unittest.skipUnless(sys.platform == 'linux', 'Linux process counters')
    def test_endurance_subprocess_reports_integrity_and_shutdown(self):
        import json
        result = subprocess.run([sys.executable, str(SCRIPT), '--rows', '3', '--samples', '1',
                                 '--idle-seconds', '.1', '--repeats', '1', '--profile', 'minimal',
                                 '--endurance-cycles', '2', '--cycle-idle-seconds', '.1'],
                                capture_output=True, text=True, timeout=60, check=True)
        report = json.loads(result.stdout)
        self.assertTrue(report['synthetic'])
        self.assertEqual(report['parameters']['endurance_cycles'], 2)
        sample = report['runs'][0]['endurance']
        self.assertEqual([c['observations'] for c in sample['cycles']], [5, 6])
        self.assertEqual([c['http_reads'] for c in sample['cycles']], [3, 3])
        self.assertEqual(sample['persisted_observations'], 6)
        self.assertEqual(sample['integrity_before_shutdown'], 'ok')
        self.assertEqual(sample['integrity_after_shutdown'], 'ok')
        self.assertTrue(sample['listener_closed'])
        self.assertEqual(sample['delta'], bench.resource_delta(sample['before'], sample['after']))
        self.assertEqual(sample['shutdown_delta'], bench.resource_delta(sample['pre_server'], sample['after_shutdown']))


if __name__ == '__main__':
    unittest.main()
