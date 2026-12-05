#!/usr/bin/env python3
"""Run explicitly installed, pinned development tools; never install them here."""
from __future__ import annotations

import importlib.metadata
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    for line in (ROOT / 'requirements-dev.txt').read_text('utf-8').splitlines():
        if not line or line.startswith('#'):
            continue
        name, expected = line.split('==')
        try:
            installed = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            installed = 'not installed'
        if installed != expected:
            raise SystemExit(f'{name}: expected {expected}, found {installed}. '
                             'Install requirements-dev.txt in an isolated development environment.')
    for args in (('ruff', 'check', 'openrf', 'tests', 'tools'),
                 ('ruff', 'check', '--select', 'E9,F', 'openrf/router.py', 'openrf/response_security.py'),
                 ('mypy', '--config-file', 'pyproject.toml')):
        subprocess.run([sys.executable, '-m', *args], cwd=ROOT, check=True)
    print('PASS: pinned Ruff checks and strict incremental mypy checks')


if __name__ == '__main__':
    main()
