#!/usr/bin/env python3
"""Offline, dependency-free preflight for managed Python and generated HTML."""
from __future__ import annotations

import ast
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDED = {'__pycache__', 'node_modules', 'node_modules.windows-backup', 'dist', 'release', 'build', '.venv'}


def python_sources(root: Path = ROOT) -> list[Path]:
    return sorted(p for folder in ('openrf', 'tests', 'tools')
                  for p in (root / folder).rglob('*.py')
                  if not EXCLUDED.intersection(p.relative_to(root).parts))


def check_python(root: Path = ROOT) -> int:
    paths = python_sources(root)
    if not paths:
        raise ValueError('No managed Python sources found')
    for path in paths:
        data = path.read_bytes()
        relative = str(path.relative_to(root))
        ast.parse(data, filename=relative, feature_version=(3, 11))
        compile(data, relative, 'exec', dont_inherit=True)
    return len(paths)


def check_metadata(root: Path = ROOT) -> None:
    config = tomllib.loads((root / 'pyproject.toml').read_text('utf-8'))
    project = config['project']
    if project['requires-python'] != '>=3.11' or project['dependencies'] != []:
        raise ValueError('Unexpected core Python version or runtime dependencies')
    if project['license'] != 'GPL-3.0-or-later':
        raise ValueError('Unexpected original source license')
    if config['tool']['setuptools']['dynamic']['version'] != {'attr': 'openrf.__version__'}:
        raise ValueError('Package version must derive from openrf.__version__')
    if not re.fullmatch(r'__version__\s*=\s*"\d+\.\d+\.\d+"\s*',
                        (root / 'openrf/__init__.py').read_text('utf-8')):
        raise ValueError('Invalid canonical release version')


def main() -> None:
    if sys.version_info < (3, 11):
        raise SystemExit('OpenRF requires Python 3.11 or newer')
    count = check_python()
    check_metadata()
    from build_frontend_runtime import render, STATIC, OUTPUT
    if OUTPUT.read_text('utf-8') != render(lambda name: (STATIC / name).read_text('utf-8')):
        raise ValueError('Generated navigation runtime is stale')
    print(f'PASS: {count} Python sources compile and pass best-effort Python 3.11 grammar checks; package metadata checked')


if __name__ == '__main__':
    main()
