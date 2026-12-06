#!/usr/bin/env python3
"""Run explicitly installed, pinned development tools; never install them here."""
from __future__ import annotations

import importlib.metadata
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def quality_commands() -> tuple[tuple[str, ...], ...]:
    """Use one explicit module scope for both broad lint and strict typing."""
    config = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))
    modules = tuple(config["tool"]["mypy"]["files"])
    if not modules or len(set(modules)) != len(modules):
        raise ValueError("Invalid incremental quality module scope")
    return (("ruff", "check", "openrf", "tests", "tools"),
            ("ruff", "check", "--select", "E9,F,B006,B008,B017,B023,B025,B030", *modules),
            ("mypy", "--config-file", "pyproject.toml"))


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
    for args in quality_commands():
        subprocess.run([sys.executable, '-m', *args], cwd=ROOT, check=True)
    print('PASS: pinned Ruff checks and strict incremental mypy checks')


if __name__ == '__main__':
    main()
