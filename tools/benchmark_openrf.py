#!/usr/bin/env python3
"""Measure disposable Linux backend workloads; never point at an installed DB."""
from __future__ import annotations

import argparse
import http.client
import json
import math
import os
import platform
import resource
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = 1


def summarize(samples):
    """Milliseconds, nearest-rank p95, no interpolation or rounding internally."""
    if not samples or any(not math.isfinite(v) or v < 0 for v in samples):
        raise ValueError('Expected finite nonnegative timing samples')
    values = sorted(samples)
    return dict(count=len(values), min_ms=values[0], median_ms=statistics.median(values),
                p95_ms=values[math.ceil(.95 * len(values)) - 1], max_ms=values[-1])


def timed(operation, count):
    elapsed = []
    for _ in range(count):
        start = time.perf_counter()
        operation()
        elapsed.append((time.perf_counter() - start) * 1000)
    return summarize(elapsed)


def memory():
    fields = {}
    for line in Path('/proc/self/status').read_text().splitlines():
        key, _, value = line.partition(':')
        if key in ('VmRSS', 'Threads'):
            fields[key] = int(value.split()[0])
    return dict(rss_kib=fields['VmRSS'], threads=fields['Threads'],
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def idle(seconds):
    before = memory()
    wall, cpu = time.perf_counter(), time.process_time()
    time.sleep(seconds)
    cpu_seconds = time.process_time() - cpu
    elapsed = time.perf_counter() - wall
    return dict(wall_seconds=elapsed, cpu_seconds=cpu_seconds,
                cpu_percent_one_core=100 * cpu_seconds / elapsed,
                before=before, after=memory())


def seed(path, rows):
    # A deterministic fixture only, not a benchmark of the public write path.
    with closing(sqlite3.connect(path)) as db, db:
        db.executemany('''INSERT INTO observations
            (kind,source,label,identifier,notes,source_device,observed_at)
            VALUES ('MANUAL','DEMO',?,?,?,'Benchmark fixture','2026-01-01T00:00:00+00:00')''',
            ((f'SYNTHETIC benchmark {i}', f'fixture-{i}', 'Not an RF measurement')
             for i in range(rows)))


def network_guard(event, args, port=None):
    # Python audit guard, not an OS sandbox. Native launches are not needed here.
    if event in ('socket.connect', 'socket.bind'):
        address = args[1]
        expected_port = 0 if event == 'socket.bind' else port
        if (not isinstance(address, tuple) or address[:2] != ('127.0.0.1', expected_port)):
            raise RuntimeError('Benchmark permits only its own IPv4 loopback socket')
    if event in ('socket.getaddrinfo', 'socket.gethostbyname', 'socket.gethostbyaddr') and args[0] != '127.0.0.1':
        raise RuntimeError('Benchmark prohibits external name resolution')
    if event in ('subprocess.Popen', 'os.system', 'os.posix_spawn', 'os.exec'):
        raise RuntimeError('Benchmark prohibits native command launches')


def fetch(port, token, path):
    with closing(http.client.HTTPConnection('127.0.0.1', port, timeout=15)) as conn:
        conn.request('GET', path, headers={'Authorization': 'Bearer ' + token})
        response = conn.getresponse()
        body = response.read()
        if response.status != 200 or not body:
            raise RuntimeError(f'Benchmark HTTP contract failed: {path} status={response.status}')
        return body


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def worker(args):
    # Parent supplies a new isolated HOME before Python imports application code.
    root = Path(os.environ['HOME'])
    require(root == Path(os.environ['OPENRF_BENCH_ROOT']) and root.is_dir()
            and not any(root.iterdir()), 'Expected empty disposable benchmark home')
    allowed_port = [None]
    sys.addaudithook(lambda event, values: network_guard(event, values, allowed_port[0]))
    sys.path.insert(0, str(ROOT))
    start = time.perf_counter()
    from openrf import __version__
    from openrf.server import create_server
    from openrf.storage import Repository
    from openrf.optional_features import DISABLEABLE
    import_ms = (time.perf_counter() - start) * 1000
    os.environ['OPENRF_DISABLED_FEATURES'] = ','.join(sorted(DISABLEABLE)) if args.profile == 'minimal' else ''
    path = root / 'db' / 'openrf.sqlite3'
    start = time.perf_counter()
    repo = Repository(path)
    repo_ms = (time.perf_counter() - start) * 1000
    start = time.perf_counter()
    server = create_server(repo, port=0)
    server_ms = (time.perf_counter() - start) * 1000
    allowed_port[0] = server.server_port
    thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .25}, daemon=True)
    thread.start()
    try:
        get = lambda p: fetch(server.server_port, server.admin_token, p)
        start = time.perf_counter()
        require(json.loads(get('/api/health')) == {'status': 'ok', 'version': __version__}, 'Wrong health response')
        features = json.loads(get('/api/device/features'))['features']
        ready_ms = (time.perf_counter() - start) * 1000
        if args.profile == 'minimal':
            require(all(features[name]['state'] == 'disabled' for name in DISABLEABLE), 'Minimal profile did not disable requested services')
        initial_memory = memory()
        idle_result = idle(args.idle_seconds)
        start = time.perf_counter()
        seed(path, args.rows)
        fixture_ms = (time.perf_counter() - start) * 1000
        require(repo.stats()['observations'] == args.rows, 'Wrong fixture size')
        expected = min(args.rows, 10000)
        db_operations = {
            'stats': repo.stats,
            'list_observations': repo.list_observations,
            'get_observation': lambda: repo.get_observation(1),
        }
        require(len(repo.list_observations()) == expected and repo.get_observation(1)['source'] == 'DEMO', 'Unexpected fixture read')
        db_timings = {name: timed(op, args.samples) for name, op in db_operations.items()}
        paths = ('/api/health', '/api/stats', '/api/observations', '/api/device/features', '/')
        http = {}
        for endpoint in paths:
            body = get(endpoint)  # Untimed warm-up and correctness check.
            if endpoint == '/api/observations':
                require(len(json.loads(body)['observations']) == expected, 'Wrong HTTP observation count')
            if endpoint == '/api/stats':
                require(json.loads(body)['observations'] == args.rows, 'Wrong HTTP stats count')
            http[endpoint] = dict(**timed(lambda: get(endpoint), args.samples), response_bytes=len(body))
        write = lambda: repo.add_observation({'label': 'SYNTHETIC benchmark write', 'source': 'DEMO'})
        db_timings['add_observation'] = timed(write, args.samples)
        require(repo.stats()['observations'] == args.rows + args.samples, 'Wrong final write count')
        result = dict(version=__version__, profile=args.profile,
                      startup_ms=dict(import_application=import_ms, repository=repo_ms,
                                      server=server_ms, first_health_and_authenticated_features=ready_ms),
                      features={name: state['state'] for name, state in sorted(features.items())},
                      initial_memory=initial_memory, idle=idle_result, fixture_seed_ms=fixture_ms,
                      database=db_timings, http=http, after_workload=memory())
    finally:
        start = time.perf_counter()
        server.shutdown()
        thread.join(timeout=10)
        closed = server.server_close()
        require(not thread.is_alive() and closed is not False, 'Benchmark server shutdown incomplete')
    result['shutdown_ms'] = (time.perf_counter() - start) * 1000
    return result


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--profile', choices=('full', 'minimal', 'both'), default='both')
    cli.add_argument('--rows', type=int, default=10000)
    cli.add_argument('--samples', type=int, default=20)
    cli.add_argument('--idle-seconds', type=float, default=5)
    cli.add_argument('--repeats', type=int, default=3)
    cli.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    return cli


def main():
    cli = parser()
    args = cli.parse_args()
    if not (1 <= args.rows <= 100000 and 1 <= args.samples <= 100 and 0.1 <= args.idle_seconds <= 60 and 1 <= args.repeats <= 5):
        cli.error('Use rows 1–100000, samples 1–100, idle seconds 0.1–60, repeats 1–5')
    if sys.platform != 'linux':
        cli.error('Run in Linux, WSL or Raspberry Pi OS')
    if args.worker:
        if args.profile == 'both':
            cli.error('Worker requires one profile')
        print(json.dumps(worker(args), allow_nan=False))
        return
    profiles = ('full', 'minimal') if args.profile == 'both' else (args.profile,)
    runs = []
    for _ in range(args.repeats):
        for profile in profiles:
            with tempfile.TemporaryDirectory(prefix='openrf-benchmark-') as folder:
                root = Path(folder)
                clean_env = {k: v for k, v in os.environ.items()
                             if not k.startswith(('OPENRF_', 'KOLIBRI_', 'FCC_', 'PYTHON'))}
                env = dict(clean_env, HOME=folder, XDG_DATA_HOME=str(root / 'data'),
                           XDG_CONFIG_HOME=str(root / 'config'), XDG_CACHE_HOME=str(root / 'cache'),
                           XDG_RUNTIME_DIR=str(root / 'runtime'), OPENRF_BENCH_ROOT=folder,
                           OPENRF_DISABLE_NATIVE_KIWIX='1', OPENRF_DISABLED_FEATURES='',
                           PYTHONDONTWRITEBYTECODE='1')
                command = [sys.executable, '-B', str(Path(__file__).resolve()), '--worker',
                           '--profile', profile, '--rows', str(args.rows), '--samples', str(args.samples),
                           '--idle-seconds', str(args.idle_seconds)]
                run = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=300)
                if run.returncode:
                    raise RuntimeError(f'{profile} benchmark failed (exit {run.returncode}):\n{run.stderr}')
                runs.append(json.loads(run.stdout))
    report = dict(schema_version=SCHEMA, synthetic=True, environment=dict(
        python=platform.python_version(), sqlite=sqlite3.sqlite_version, system=platform.system(),
        architecture=platform.machine(), logical_cpus=os.cpu_count(),
        available_cpus=len(os.sched_getaffinity(0))),
        parameters=dict(rows=args.rows, samples=args.samples, idle_seconds=args.idle_seconds,
                        repeats=args.repeats, native_kiwix=False), runs=runs)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
