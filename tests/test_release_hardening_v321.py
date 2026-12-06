"""Structural and complete-release checks using disposable, synthetic fixtures."""
from __future__ import annotations

import json
from pathlib import Path
import stat
import sys
import tempfile
import unittest
import warnings
from zipfile import ZipFile, ZipInfo
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'tools'
sys.path.insert(0, str(TOOLS))
try:
    import build_release_zip as builder
    import sync_release_version as sync
finally:
    sys.path.remove(str(TOOLS))


class ReleaseHardeningTests(unittest.TestCase):
    def test_windows_paths_and_collision_rejection(self):
        for entries in [
            ['project/../escape'], ['project/a\\b'], ['project/a:stream'],
            ['project//double'], ['project/a.'], ['project/a '], ['project/COM1.txt'],
            ['project/NUL'], ['project/LPT¹.txt'], ['project/.GIT/a'],
            ['project/Credentials/x'], ['project/keys/private.pem'], ['project/.env.local'],
            ['project/A.txt', 'project/a.txt'], ['project/Foo/a', 'project/foo/b'],
            ['project/a', 'project/a/b'], ['project/a/', 'project/a'],
            ['project/a', 'project/a'], ['outside.txt'], ['project/a\x00b'],
        ]:
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                builder.check_paths(entries)
        builder.check_paths(['openrf-bundle.json', 'project/', 'project/a/', 'project/a/b.txt'])

    def test_manifest_type_and_duplicate_key_rejection(self):
        for value in [b'{"project":"OpenRF","formatVersion":true,"version":"0.2.321"}',
                      b'{"project":"OpenRF","formatVersion":1.0,"version":"0.2.321"}',
                      b'{"project":"OpenRF","project":"OpenRF","formatVersion":1,"version":"0.2.321"}',
                      b'{"project":"OpenRF","formatVersion":1,"version":"../0.2.321"}', b'[]']:
            with self.subTest(value=value), self.assertRaises(ValueError):
                builder.read_manifest(value)

    def test_verify_rejects_duplicate_and_symlink_zip_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'OpenRF-v0.2.321.zip'
            for kind in ('duplicate', 'symlink'):
                with self.subTest(kind=kind), ZipFile(path, 'w') as archive:
                    archive.writestr('openrf-bundle.json', '{"project":"OpenRF","formatVersion":1,"version":"0.2.321"}')
                    archive.writestr('project/', b'')
                    archive.writestr('project/a', b'x')
                    if kind == 'duplicate':
                        with warnings.catch_warnings():
                            warnings.simplefilter('ignore', UserWarning)
                            archive.writestr('project/a', b'y')
                    else:
                        info = ZipInfo('project/link')
                        info.create_system = 3
                        info.external_attr = (stat.S_IFLNK | 0o777) << 16
                        archive.writestr(info, 'a')
                with self.assertRaises(ValueError):
                    builder.verify(path, complete=False)

    def test_atomic_build_preserves_previous_output_and_rejects_incomplete_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            stage = base / 'stage'
            (stage / 'project').mkdir(parents=True)
            (stage / 'project/hello.txt').write_text('hello')
            (stage / 'openrf-bundle.json').write_text('{"project":"OpenRF","formatVersion":1,"version":"0.2.321"}')
            path = base / 'OpenRF-v0.2.321.zip'
            builder.build(stage, path, complete=False)
            original = path.read_bytes()
            with self.assertRaisesRegex(ValueError, 'Missing release files'):
                builder.build(stage, path, complete=True)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(base.glob('.openrf-build-*.zip')), [])
            with patch.object(builder, 'verify', side_effect=ValueError('simulated failure')):
                with self.assertRaisesRegex(ValueError, 'simulated failure'):
                    builder.build(stage, path, complete=False)
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(base.glob('.openrf-build-*.zip')), [])
            with self.assertRaisesRegex(ValueError, 'under installable'):
                builder.build(stage, stage / 'project/nested' / path.name, complete=False)

    def test_source_symlinks_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            stage = base / 'stage'
            (stage / 'project').mkdir(parents=True)
            (stage / 'openrf-bundle.json').write_text('{"project":"OpenRF","formatVersion":1,"version":"0.2.321"}')
            (stage / 'project/link').symlink_to(base / 'missing')
            with self.assertRaisesRegex(ValueError, 'symlinks'):
                builder.build(stage, base / 'OpenRF-v0.2.321.zip', complete=False)

    def test_release_sync_is_read_only_and_preserves_dependency_versions(self):
        self.assertEqual(sync.synchronize(ROOT, check=True), [])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            names = ['openrf/__init__.py', 'openrf/static/index.html', 'openrf/static/weather.js', 'openrf/static/navigation-workspaces.mjs', 'openrf/static/event-bindings.mjs',
                     'tools/openrf-electron/backend.js', 'tools/openrf-electron/package.json',
                     'tools/openrf-electron/package-lock.json', 'BUNDLE_FORMAT.md']
            names += [str(p.relative_to(ROOT)) for p in (ROOT / 'tools/frontend_html').glob('*.html')]
            names.append('tools/frontend_html/order.json')
            for name in names:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((ROOT / name).read_bytes())
            old = (root / 'openrf/static/index.html').read_bytes()
            lock = json.loads((root / 'tools/openrf-electron/package-lock.json').read_bytes())
            (root / 'openrf/__init__.py').write_text('__version__ = "9.8.7"\n')
            stale = sync.synchronize(root, check=True)
            self.assertIn('openrf/static/index.html', stale)
            self.assertIn('openrf/static/event-bindings.mjs', stale)
            self.assertEqual((root / 'openrf/static/index.html').read_bytes(), old)
            sync.synchronize(root)
            self.assertEqual(sync.synchronize(root, check=True), [])
            self.assertIn('?v=9.8.7', (root / 'openrf/static/event-bindings.mjs').read_text())
            new_lock = json.loads((root / 'tools/openrf-electron/package-lock.json').read_bytes())
            lock['version'] = lock['packages']['']['version'] = '9.8.7'
            self.assertEqual(new_lock, lock)
            self.assertIn(b'FIELD CONSOLE \xc2\xb7 9.8.7', (root / 'openrf/static/index.html').read_bytes())


if __name__ == '__main__':
    unittest.main()
