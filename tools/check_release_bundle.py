#!/usr/bin/env python3
"""Exercise the complete ZIP builder on a disposable managed-source staging tree."""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from build_release_zip import build, verify
from check_release_history import check as check_history
from sync_release_version import canonical

ROOT = Path(__file__).resolve().parents[1]
MANAGED = ('.github', 'docs', 'firmware', 'legacy', 'openrf', 'scripts', 'tests', 'tools',
           'BUNDLE_FORMAT.md', 'CHANGELOG.md', 'CONTRIBUTING.md', 'COPYRIGHT', 'LICENSE', 'PROJECT_INSTRUCTIONS.md',
           'README.md', 'README_HISTORY.md', 'ROADMAP.md', 'Start-OpenRF.ps1', 'pyproject.toml', 'requirements-dev.txt', 'requirements-browser.txt', 'run-openrf.sh')


def main() -> None:
    version = canonical(ROOT)
    with tempfile.TemporaryDirectory(prefix='openrf-release-check-') as temp:
        base = Path(temp)
        stage = base / 'stage'
        project = stage / 'project'
        project.mkdir(parents=True)
        for name in MANAGED:
            source = ROOT / name
            target = project / name
            if source.is_symlink():
                raise ValueError(f'Symlink in managed source: {name}')
            if source.is_dir():
                shutil.copytree(source, target, symlinks=True, ignore=shutil.ignore_patterns(
                    '__pycache__', '*.pyc', '.pytest_cache', '.mypy_cache', '.ruff_cache',
                    'node_modules', 'node_modules.windows-backup', '.venv'))
            else:
                shutil.copy2(source, target)
        (stage / 'openrf-bundle.json').write_text(json.dumps(
            {'project': 'OpenRF', 'formatVersion': 1, 'version': version}), 'utf-8')
        check_history(project)
        output = base / f'OpenRF-v{version}.zip'
        first = build(stage, output, complete=True)
        second = build(stage, output, complete=True)
        if first != second or second != verify(output):
            raise ValueError('Release build is not reproducible in this environment')
        print(f'PASS: complete archive verified; {first["entries"]} entries; deterministic SHA-256 {first["sha256"]}')


if __name__ == '__main__':
    main()
