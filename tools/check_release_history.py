#!/usr/bin/env python3
"""Index release records and verify historical changelog/link integrity offline."""
from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECORD = re.compile(r'RELEASE_(\d+)\.(\d+)\.(\d+)_TESTS\.md\Z')
HEADING = re.compile(r'^## (?:OpenRF )?v?(\d+\.\d+\.\d+)\b', re.M)
LINK = re.compile(r'\]\(([^\s)]+)\)')
ARCHIVES = tuple(f'PART_{n:02d}.md' for n in range(1, 7))


def release_index(root: Path) -> tuple[str, list[Path]]:
    docs = root / 'docs'
    records = sorted((*docs.glob('RELEASE_*_TESTS.md'),
                      *(docs / 'releases').rglob('RELEASE_*_TESTS.md')))
    entries = {}
    for path in records:
        match = RECORD.fullmatch(path.name)
        if not match:
            raise ValueError(f'Invalid release record name: {path.name}')
        version = tuple(map(int, match.groups()))
        if version in entries:
            raise ValueError(f'Duplicate release record: {path.name}')
        major, minor, patch = version
        if (major, minor) == (0, 2) and patch < 320:
            first = patch // 100 * 100
            last = min(first + 99, 319)
            expected = docs / 'releases' / f'{first:03d}-{last:03d}' / path.name
        else:
            expected = docs / path.name
        if path != expected or path.is_symlink():
            raise ValueError(f'Invalid release record location: {path.relative_to(root)}')
        entries[version] = path
    lines = ['# Release validation archive', '',
             'Historical validation records are evidence for their own version, not current instructions.',
             'Records before v0.2.320 are grouped by patch range; newer records stay in `docs/`.',
             'Missing version numbers are intentional; the source history did not contain a record for every version.',
             'See the [current changelog](../../CHANGELOG.md) and [documentation index](../README.md).', '',
             f'**{len(entries)} release validation records.**', '']
    for version, path in sorted(entries.items(), reverse=True):
        label = '.'.join(map(str, version))
        rel = path.relative_to(docs).as_posix()
        target = rel.removeprefix('releases/') if rel.startswith('releases/') else '../' + rel
        lines.append(f'- [v{label}]({target})')
    return '\n'.join(lines) + '\n', records


def check(root: Path, *, write: bool = False) -> tuple[int, int, int]:
    index, records = release_index(root)
    if sum(p.is_relative_to(root / 'docs/releases') for p in records) != 237:
        raise ValueError('Historical validation record count changed')
    index_path = root / 'docs/releases/README.md'
    if write:
        index_path.write_text(index, encoding='utf-8')
    if index_path.read_text(encoding='utf-8') != index:
        raise ValueError('Release validation index is stale; run with --write')
    archives = sorted((root / 'docs/changelog').glob('PART_*.md'))
    if tuple(p.name for p in archives) != ARCHIVES:
        raise ValueError('Historical changelog part inventory changed')
    changelog = root / 'CHANGELOG.md'
    current = re.fullmatch(r'__version__\s*=\s*"(\d+\.\d+\.\d+)"\s*',
                           (root / 'openrf/__init__.py').read_text(encoding='utf-8'))
    if current is None:
        raise ValueError('Invalid canonical version')
    version = current[1]
    headings = HEADING.findall(changelog.read_text(encoding='utf-8'))
    if not headings or headings[0] != version or root / f'docs/RELEASE_{version}_TESTS.md' not in records:
        raise ValueError('Current release is missing from changelog or validation index')
    historical = sum(len(HEADING.findall(p.read_text(encoding='utf-8'))) for p in archives)
    if historical != 304:
        raise ValueError('Historical changelog entry count changed')
    # Check local Markdown destinations (not remote URLs, anchors or code examples).
    count = 0
    paths = set(records + archives + [index_path, changelog])
    paths.update(root.glob('*.md'))
    paths.update((root / 'docs').glob('*.md'))
    for path in sorted(paths):
        for link in LINK.findall(path.read_text(encoding='utf-8')):
            target = link.partition('#')[0]
            if not target or ':' in target or target.startswith('/'):
                continue
            dest = (path.parent / target).resolve()
            if not dest.is_relative_to(root.resolve()) or not dest.exists():
                raise ValueError(f'Broken local documentation link: {path.relative_to(root)} -> {link}')
            count += 1
    return len(records), historical, count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true', help='Regenerate the validation index before checking')
    args = parser.parse_args()
    records, entries, links = check(ROOT, write=args.write)
    print(f'PASS: {records} validation records, {entries} archived changelog entries, {links} local links')


if __name__ == '__main__':
    main()
