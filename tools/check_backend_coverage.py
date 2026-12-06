#!/usr/bin/env python3
"""Run Python regression tests once, then enforce conservative branch coverage floors."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
# Combined statement + branch percentages, not rounded display values.
TOTAL_FLOOR = 80.0
CRITICAL_FLOORS = {
    'openrf/local_auth.py': 90.0,
    'openrf/response_security.py': 95.0,
    'openrf/restore.py': 75.0,
    'openrf/receive_lifecycle.py': 85.0,
    'openrf/router.py': 95.0,
    'openrf/request_errors.py': 90.0,
    'openrf/static_resources.py': 90.0,
}


def coverage_percent(summary):
    count = summary['num_statements'] + summary['num_branches']
    covered = summary['covered_lines'] + summary['covered_branches']
    if count <= 0 or not 0 <= covered <= count:
        raise ValueError('Invalid or empty coverage counts')
    return 100 * covered / count


def check_floors(report):
    """Reject missing modules and disabled branch measurement, fail closed."""
    if report['meta']['branch_coverage'] is not True:
        raise ValueError('Branch coverage measurement required')
    files = report['files']
    checks = [('overall', coverage_percent(report['totals']), TOTAL_FLOOR)]
    for name, floor in CRITICAL_FLOORS.items():
        if name not in files:
            raise ValueError(f'Missing coverage for {name}')
        checks.append((name, coverage_percent(files[name]['summary']), floor))
    for name, actual, floor in checks:
        print(f'{name}: {actual:.2f}% (minimum {floor:.2f}%)')
    failed = [name for name, actual, floor in checks if actual < floor]
    if failed:
        raise ValueError('Coverage floor not met: ' + ', '.join(failed))


def main():
    with tempfile.TemporaryDirectory(prefix='openrf-coverage-') as directory:
        env = dict(os.environ, COVERAGE_FILE=str(Path(directory) / '.coverage'))
        report = Path(directory) / 'coverage.json'
        for args in (
            ('run', '--branch', '--source=openrf', '--omit=*/vendor_qrcode/*',
             '-m', 'unittest', 'discover', '-s', 'tests', '-q'),
            ('report', '--precision=2', '--sort=cover'),
            ('json', '-o', str(report)),
        ):
            subprocess.run([sys.executable, '-m', 'coverage', *args], cwd=ROOT,
                           env=env, check=True)
        check_floors(json.loads(report.read_text('utf-8')))
        print('PASS: backend coverage floors')


if __name__ == '__main__':
    main()
