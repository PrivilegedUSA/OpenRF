"""Synthetic release fixtures; does not collect personal investigation data."""
import importlib.util
import json
import tempfile
import sys
import unittest
import zlib
from pathlib import Path
from zipfile import ZipFile


spec = importlib.util.spec_from_file_location('openrf_release_builder',
    Path(__file__).resolve().parents[1]/'tools'/'build_release_zip.py')
builder = importlib.util.module_from_spec(spec)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
try:
    spec.loader.exec_module(builder)
finally:
    sys.path.pop(0)


class ReleaseBuilderTests(unittest.TestCase):
    def test_valid_manifest_only_managed_files_and_crc(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base/'source'
            project = root/'project'
            project.mkdir(parents=True)
            (root/'openrf-bundle.json').write_text(json.dumps({
                'project':'OpenRF','formatVersion':1,'version':'0.2.177'}))
            (project/'app.py').write_text('print("hello")\n')
            (project/'__pycache__').mkdir()
            (project/'__pycache__'/'bad.pyc').write_bytes(b'NOT A SOURCE FILE')
            (root/'Update-OpenRF.ps1').write_text('LOCAL UPDATER STAYS OUTSIDE BUNDLE')
            output=base/'OpenRF-v0.2.177.zip'
            result=builder.build(root,output, complete=False)
            self.assertEqual(result['version'],'0.2.177')
            with ZipFile(output) as archive:
                self.assertIsNone(archive.testzip())
                self.assertIn('project/app.py',archive.namelist())
                self.assertNotIn('project/__pycache__/bad.pyc',archive.namelist())
                self.assertNotIn('Update-OpenRF.ps1',archive.namelist())
                self.assertTrue(all(not entry.extra for entry in archive.infolist()))

    def test_filename_and_reserved_paths_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp)
            root=base/'source'
            project=root/'project'
            project.mkdir(parents=True)
            (root/'openrf-bundle.json').write_text(json.dumps({
                'project':'OpenRF','formatVersion':1,'version':'0.2.177'}))
            with self.assertRaisesRegex(ValueError,'filename'):
                builder.build(root,base/'wrong.zip', complete=False)
            (project/'local-data').mkdir()
            (project/'local-data'/'private.log').write_text('PRIVATE')
            with self.assertRaisesRegex(ValueError,'Reserved'):
                builder.build(root,base/'OpenRF-v0.2.177.zip', complete=False)

    def test_electron_generated_build_files_are_excluded(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base/'source'
            project = root/'project'
            shell = project/'tools'/'openrf-electron'
            shell.mkdir(parents=True)
            (root/'openrf-bundle.json').write_text(json.dumps({
                'project':'OpenRF','formatVersion':1,'version':'0.2.177'}))
            (shell/'package.json').write_text('{"name":"openrf-native-shell"}')
            for folder in ('node_modules', 'node_modules.windows-backup', 'dist', 'release'):
                generated = shell/folder/'nested'
                generated.mkdir(parents=True)
                (generated/'giant.bin').write_bytes(b'EXCLUDED')
            target = base/'OpenRF-v0.2.177.zip'
            builder.build(root,target, complete=False)
            with ZipFile(target) as archive:
                names = archive.namelist()
                self.assertIn('project/tools/openrf-electron/package.json',names)
                self.assertFalse(any('giant.bin' in name for name in names))
                self.assertFalse(any('/node_modules/' in name or '/dist/' in name
                                     for name in names))

    def test_python_build_outputs_excluded_and_gitignore_reserved(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = base / 'source'
            project = root / 'project'
            project.mkdir(parents=True)
            (root / 'openrf-bundle.json').write_text(json.dumps({
                'project': 'OpenRF', 'formatVersion': 1, 'version': '0.2.177'}))
            (project / 'pyproject.toml').write_text('[project]\nname="openrf"\n')
            for folder in ('build', 'dist', '.venv', 'openrf.egg-info', '.ruff_cache', '.mypy_cache'):
                (project / folder).mkdir()
                (project / folder / 'generated.bin').write_bytes(b'EXCLUDED')
            output = base / 'OpenRF-v0.2.177.zip'
            builder.build(root, output, complete=False)
            with ZipFile(output) as archive:
                self.assertIn('project/pyproject.toml', archive.namelist())
                self.assertFalse(any('generated.bin' in n for n in archive.namelist()))
            (project / '.gitignore').write_text('local-only')
            with self.assertRaisesRegex(ValueError, 'Reserved'):
                builder.build(root, output, complete=False)

    def test_site_icon_variants_have_real_transparent_rounded_corners(self):
        asset_dir=Path(__file__).resolve().parents[1]/'openrf'/'static'/'assets'
        for size in (32,180,192,512):
            with self.subTest(size=size):
                data=(asset_dir/f'openrf-icon-{size}.png').read_bytes()
                self.assertEqual(data[:8],b'\x89PNG\r\n\x1a\n')
                self.assertEqual(data[25],6,'PNG must use true RGBA, not opaque RGB')
                self.assertEqual((int.from_bytes(data[16:20],'big'),
                                  int.from_bytes(data[20:24],'big')),(size,size))
                offset,parts=8,[]
                while offset<len(data):
                    length=int.from_bytes(data[offset:offset+4],'big')
                    typ=data[offset+4:offset+8]
                    if typ==b'IDAT':
                        parts.append(data[offset+8:offset+8+length])
                    offset+=length+12
                    if typ==b'IEND':
                        break
                first_row=zlib.decompress(b''.join(parts))[:5]
                self.assertIn(first_row[0],range(5))
                self.assertLess(first_row[4],16,'Outside tile corner must be transparent')


if __name__=='__main__':
    unittest.main()
