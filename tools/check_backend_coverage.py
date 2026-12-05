#!/usr/bin/env python3
"""Run the existing Python regression suite once, measuring branch coverage."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory(prefix='openrf-coverage-') as directory:
        env = dict(os.environ, COVERAGE_FILE=str(Path(directory) / '.coverage'))
        for args in (
            ('run', '--branch', '--source=openrf', '--omit=*/vendor_qrcode/*',
             '-m', 'unittest', 'discover', '-s', 'tests', '-q'),
            ('report', '--precision=2', '--sort=cover'),
        ):
            subprocess.run([sys.executable, '-m', 'coverage', *args], cwd=ROOT,
                           env=env, check=True)


if __name__ == '__main__':
    main()
