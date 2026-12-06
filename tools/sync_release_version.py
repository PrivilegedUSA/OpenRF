#!/usr/bin/env python3
"""Synchronize managed release identifiers from openrf/__init__.py, without imports."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from build_frontend_html import compose

ROOT = Path(__file__).resolve().parents[1]
VERSION = r'[0-9]+\.[0-9]+\.[0-9]+'


def canonical(root: Path) -> str:
    match = re.fullmatch(r'__version__\s*=\s*"(' + VERSION + r')"\s*',
                         (root / 'openrf/__init__.py').read_text('utf-8'))
    if not match:
        raise ValueError('Invalid canonical release version')
    return match[1]


def synchronize(root: Path = ROOT, *, check: bool = False) -> list[str]:
    version = canonical(root)
    changes: dict[Path, bytes] = {}

    def update(name: str, pattern: str, replacement: str, count: int | None = 1) -> None:
        path = root / name
        text = path.read_bytes().decode('utf-8')
        result, found = re.subn(pattern, replacement, text)
        if not found or (count is not None and found != count):
            raise ValueError(f'Unexpected release marker count in {name}: {found}')
        changes[path] = result.encode('utf-8')

    update('tools/frontend_html/shell-start.html',
           r'(/static/[^"\s?]+\?v=)' + VERSION, r'\g<1>' + version, None)
    # Apply the visible version to the already updated shell, not the original.
    shell = root / 'tools/frontend_html/shell-start.html'
    text, found = re.subn(r'(FIELD CONSOLE · )' + VERSION, r'\g<1>' + version,
                          changes[shell].decode('utf-8'))
    if found != 1:
        raise ValueError('Expected one shell version marker')
    changes[shell] = text.encode('utf-8')
    update('openrf/static/navigation-workspaces.mjs',
           r'(\./[a-z-]+\.mjs\?v=)' + VERSION, r'\g<1>' + version, None)
    update('openrf/static/event-bindings.mjs',
           r'(\./[a-z-]+\.mjs\?v=)' + VERSION, r'\g<1>' + version, None)
    update('openrf/static/weather.js', r'\A(/\* OpenRF v)' + VERSION + r'(?= weather hub)', r'\g<1>' + version)
    update('tools/openrf-electron/backend.js', r"(const EXPECTED_VERSION = ')" + VERSION + r"(?=';)", r'\g<1>' + version)
    update('BUNDLE_FORMAT.md', r'("version": ")' + VERSION + r'(?=")', r'\g<1>' + version)
    for name in ('package.json', 'package-lock.json'):
        path = root / 'tools/openrf-electron' / name
        original = path.read_bytes().decode('utf-8')
        data = json.loads(original)
        # Change only top-level and root-package metadata, never dependency versions.
        old = data['version']
        if not isinstance(old, str) or not re.fullmatch(VERSION, old):
            raise ValueError(f'Invalid Electron version in {name}')
        if name == 'package-lock.json' and data['packages']['']['version'] != old:
            raise ValueError('Electron lockfile root version drift; reconcile manually')
        pattern = r'(?m)^( {2}"version": ")' + re.escape(old) + r'(?=")'
        if name == 'package-lock.json':
            pattern = r'(?m)^( {2}"version": "| {6}"version": ")' + re.escape(old) + r'(?=")'
            # Limit replacement to the root package prefix before dependency entries.
            boundary = original.index('\n    },', original.index('"": {'))
            prefix, suffix = original[:boundary], original[boundary:]
            result, count = re.subn(pattern, r'\g<1>' + version, prefix)
            result += suffix
            expected = 2
        else:
            result, count = re.subn(pattern, r'\g<1>' + version, original)
            expected = 1
        if count != expected:
            raise ValueError(f'Unexpected Electron version marker count in {name}')
        changes[path] = result.encode('utf-8')

    # Generate expected HTML using the prospective shell, including in read-only check mode.
    source = root / 'tools/frontend_html'
    order = json.loads((source / 'order.json').read_text('utf-8'))
    if root == ROOT:
        compose()  # Validate fragment inventory/order using existing generator.
    changes[root / 'openrf/static/index.html'] = b''.join(
        changes[path] if path in changes else path.read_bytes() for path in (source / n for n in order))
    stale = [str(path.relative_to(root)) for path, data in changes.items() if path.read_bytes() != data]
    if not check:
        for path, data in changes.items():
            if path.read_bytes() != data:
                path.write_bytes(data)
    return stale


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Report drift without writing files')
    args = parser.parse_args()
    stale = synchronize(check=args.check)
    if args.check and stale:
        parser.exit(1, 'Release identifier drift: ' + ', '.join(stale) + '\n')
    print('PASS: release identifiers synchronized' if not stale else 'Updated: ' + ', '.join(stale))


if __name__ == '__main__':
    main()
