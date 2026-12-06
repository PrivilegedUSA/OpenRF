"""History layout and generated-file hygiene regressions."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
try:
    import build_release_zip as builder
    import check_release_history as history
finally:
    sys.path.remove(str(ROOT / 'tools'))


class ReleaseHistoryTests(unittest.TestCase):
    def test_current_history_index_and_links(self):
        records, entries, links = history.check(ROOT)
        self.assertGreaterEqual(records, 268)
        self.assertEqual(entries, 304)
        self.assertGreaterEqual(links, 750)

    def test_invalid_and_duplicate_record_locations(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            docs = root / 'docs'
            archive = docs / 'releases/200-299'
            archive.mkdir(parents=True)
            old = archive / 'RELEASE_0.2.268_TESTS.md'
            old.write_text('Historical record')
            index, records = history.release_index(root)
            self.assertEqual(records, [old])
            self.assertIn('(200-299/RELEASE_0.2.268_TESTS.md)', index)
            duplicate = docs / old.name
            duplicate.write_text('duplicate')
            with self.assertRaisesRegex(ValueError, 'location|Duplicate'):
                history.release_index(root)
            duplicate.unlink()
            old.rename(docs / old.name)
            with self.assertRaisesRegex(ValueError, 'location'):
                history.release_index(root)

    def test_generated_files_excluded_and_direct_zip_rejected(self):
        paths = ['.coverage', 'tests/.coverage.worker.123', 'tests/coverage.xml',
                 'tools/HTMLCOV/index.html', 'tests/.tox/bin/tool', 'tests/.nox/build',
                 'tools/out.whl', 'tools/out.DEB', 'legacy/out.apk', 'legacy/out.aab',
                 'tools/openrf-electron/dist/out.exe', 'dist/pkg.tar.gz',
                 'openrf.egg-info/PKG-INFO', 'tests/Thumbs.db', 'tests/.DS_Store',
                 'tests/__PYCACHE__/main.PYC']
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            stage = root / 'stage'
            project = stage / 'project'
            project.mkdir(parents=True)
            manifest = json.dumps({'project': 'OpenRF', 'formatVersion': 1, 'version': '0.2.350'})
            (stage / 'openrf-bundle.json').write_text(manifest)
            (project / 'source.py').write_text('pass\n')
            for name in paths:
                p = project / name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text('generated output')
            # Real source fixture types (including the required map asset) are not blanket-excluded.
            (project / 'fixture.mbtiles').write_text('fixture')
            out = root / 'OpenRF-v0.2.350.zip'
            builder.build(stage, out, complete=False)
            with ZipFile(out) as z:
                self.assertEqual(set(z.namelist()), {'openrf-bundle.json', 'project/',
                    'project/source.py', 'project/fixture.mbtiles', 'project/tests/',
                    'project/tools/', 'project/tools/openrf-electron/', 'project/legacy/'})
            for name in paths:
                with self.subTest(name=name):
                    with ZipFile(out, 'w') as z:
                        z.writestr('openrf-bundle.json', manifest)
                        z.writestr('project/', '')
                        z.writestr('project/' + name, 'generated')
                    with self.assertRaises(ValueError):
                        builder.verify(out, complete=False)


if __name__ == '__main__':
    unittest.main()
