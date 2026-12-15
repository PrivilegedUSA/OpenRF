"""Tests for the shared preflight and Python packaging metadata."""
import importlib.util
from pathlib import Path
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('check_project_sources', ROOT / 'tools/check_project_sources.py')
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)


class ProjectToolingTests(unittest.TestCase):
    def test_core_metadata_and_optional_integrations(self):
        checker.check_metadata(ROOT)
        config = tomllib.loads((ROOT / 'pyproject.toml').read_text('utf-8'))
        extras = config['project']['optional-dependencies']
        self.assertEqual(set(extras), {'meshtastic', 'meshcore', 'reticulum', 'serial',
                                      'radio-bluetooth', 'encrypted-backup', 'coverage-compiler', 'packaging',
                                      'personal-vault', 'satellite-orbit', 'offline-update', 'community-media'})
        self.assertEqual(extras['community-media'], ['Pillow>=12.0,<13'])
        self.assertEqual(extras['personal-vault'], ['cryptography'])
        self.assertEqual(extras['offline-update'], ['cryptography'])
        self.assertEqual(extras['satellite-orbit'], ['sgp4>=2.23,<3'])
        self.assertEqual(config['project']['scripts']['openrf'], 'openrf.server:main')

    def test_grammar_check_includes_tests_and_tools_but_excludes_builds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for folder in ('openrf', 'tests', 'tools', 'tools/openrf-electron/node_modules'):
                (root / folder).mkdir(parents=True, exist_ok=True)
            for name in ('openrf/core.py', 'tests/test_core.py', 'tools/check.py'):
                (root / name).write_text('value = 1\n')
            (root / 'tools/openrf-electron/node_modules/bad.py').write_text('broken =\n')
            self.assertEqual(checker.check_python(root), 3)
            # A 3.12 type alias must fail the best-effort 3.11 grammar check.
            (root / 'tests/test_core.py').write_text('type NewAlias = int\n')
            with self.assertRaises(SyntaxError):
                checker.check_python(root)

    def test_metadata_rejects_new_mandatory_dependency(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'openrf').mkdir()
            (root / 'openrf/__init__.py').write_text('__version__ = "0.2.320"\n')
            config = (ROOT / 'pyproject.toml').read_text('utf-8')
            (root / 'pyproject.toml').write_text(config.replace('dependencies = []', 'dependencies = ["unexpected"]'))
            with self.assertRaisesRegex(ValueError, 'runtime dependencies'):
                checker.check_metadata(root)
