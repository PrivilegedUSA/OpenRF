"""Synthetic Debian archives; never install or execute an executable."""
import io
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import verify_openrf_deb as deb

VERSION = '0.2.322'


def elf(arch):
    data = bytearray(64)
    data[:6] = b'\x7fELF\x02\x01'
    data[18:20] = deb.MACHINES[arch].to_bytes(2, 'little')
    return bytes(data)


def fixture(arch):
    files = {name: b'synthetic test content' for name in deb.REQUIRED}
    files[deb.EXECUTABLE] = elf(arch)
    files[deb.APP + '__init__.py'] = f'__version__ = "{VERSION}"\n'.encode()
    return files


def payload(files, extra=()):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w') as archive:
        for name, data in files.items():
            member = tarfile.TarInfo('./' + name)
            member.mode = 0o755 if name == deb.EXECUTABLE else 0o644
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
        for member, data in extra:
            archive.addfile(member, io.BytesIO(data) if data is not None else None)
    stream.seek(0)
    return stream


class PayloadTests(unittest.TestCase):
    def test_architectures_and_mismatch(self):
        for arch in deb.MACHINES:
            self.assertEqual(deb.verify_payload(payload(fixture(arch)), VERSION, arch), 0)
        with self.assertRaisesRegex(ValueError, 'ELF architecture'):
            deb.verify_payload(payload(fixture('amd64')), VERSION, 'arm64')

    def test_missing_notice_and_stale_version(self):
        files = fixture('amd64')
        del files[deb.RESOURCE + 'docs/THIRD_PARTY.md']
        with self.assertRaisesRegex(ValueError, 'THIRD_PARTY'):
            deb.verify_payload(payload(files), VERSION, 'amd64')
        files = fixture('amd64')
        files[deb.APP + '__init__.py'] = b'__version__ = "0.1.0"'
        with self.assertRaisesRegex(ValueError, 'version mismatch'):
            deb.verify_payload(payload(files), VERSION, 'amd64')

    def test_private_files_and_path_traversal(self):
        for name in ('../outside', 'opt/OpenRF/local-data/a', deb.APP + 'private.sqlite'):
            files = fixture('amd64')
            files[name] = b'not real data'
            with self.assertRaisesRegex(ValueError, 'Unsafe|Forbidden'):
                deb.verify_payload(payload(files), VERSION, 'amd64')

    def test_links_and_duplicate_paths(self):
        files = fixture('amd64')
        link = tarfile.TarInfo('./usr/bin/openrf')
        link.type = tarfile.SYMTYPE
        link.linkname = '/opt/OpenRF/openrf'
        deb.verify_payload(payload(files, [(link, None)]), VERSION, 'amd64')
        link.linkname = '/outside'
        with self.assertRaisesRegex(ValueError, 'target is absent'):
            deb.verify_payload(payload(files, [(link, None)]), VERSION, 'amd64')
        duplicate = tarfile.TarInfo('./' + deb.EXECUTABLE)
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            deb.verify_payload(payload(files, [(duplicate, b'')]), VERSION, 'amd64')
        link.name = './' + deb.APP + 'link'
        with self.assertRaisesRegex(ValueError, 'Unexpected link'):
            deb.verify_payload(payload(files, [(link, None)]), VERSION, 'amd64')

    def test_source_match_and_modified_payload(self):
        files = fixture('amd64')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, data in files.items():
                if name.startswith(deb.APP):
                    relative = 'openrf/' + name.removeprefix(deb.APP)
                elif name.startswith(deb.RESOURCE) and name.removeprefix(deb.RESOURCE) in deb.NOTICES:
                    relative = name.removeprefix(deb.RESOURCE)
                elif name == deb.RESOURCE + 'pi-startup.py':
                    relative = 'tools/openrf-electron/pi-startup.py'
                else:
                    continue
                p = root / relative
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)
            count = deb.verify_payload(payload(files), VERSION, 'amd64', root)
            self.assertGreater(count, 5)
            files[deb.APP + 'static/index.html'] += b'changed'
            with self.assertRaisesRegex(ValueError, 'source mismatch'):
                deb.verify_payload(payload(files), VERSION, 'amd64', root)

    @unittest.skipUnless(shutil.which('dpkg-deb'), 'dpkg-deb unavailable')
    def test_real_debian_container_both_architectures(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for arch in deb.MACHINES:
                stage = root / arch
                (stage / 'DEBIAN').mkdir(parents=True)
                (stage / 'DEBIAN/control').write_text(
                    f'Package: openrf\nVersion: {VERSION}\nArchitecture: {arch}\n'
                    'Maintainer: PrivilegedUSA <test@example.invalid>\n'
                    'Homepage: https://github.com/PrivilegedUSA/OpenRF\n'
                    'Description: Synthetic packaging test only\n'
                    'Depends: libnss3, python3 (>= 3.11), libgtk-3-0 | libgtk-3-0t64, '
                    'libatspi2.0-0 | libatspi2.0-0t64, libasound2 | libasound2t64\n')
                for name, data in fixture(arch).items():
                    path = stage / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                    if name == deb.EXECUTABLE:
                        path.chmod(0o755)
                output = root / f'OpenRF-{VERSION}-{arch}.deb'
                subprocess.run(['dpkg-deb', '--build', '--root-owner-group', str(stage), str(output)],
                               check=True, capture_output=True)
                self.assertEqual(deb.verify(output, VERSION, arch)['status'],
                                 'metadata, ELF and contents passed')


if __name__ == '__main__':
    unittest.main()
