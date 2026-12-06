"""Protect the incremental developer quality gate without installing tools."""
import importlib.metadata
import subprocess
import tomllib
import unittest
from unittest.mock import patch

from tools import check_dev_quality as quality


class QualityGateTests(unittest.TestCase):
    def test_scope_and_rules(self):
        config = tomllib.loads((quality.ROOT / 'pyproject.toml').read_text())
        mypy = config['tool']['mypy']
        self.assertTrue(mypy['strict'])
        self.assertEqual(mypy['python_version'], '3.11')
        modules = {'openrf/router.py', 'openrf/response_security.py',
                   'openrf/local_auth.py', 'openrf/request_errors.py',
                   'openrf/static_resources.py', 'openrf/survival_tls.py'}
        self.assertTrue(modules <= set(mypy['files']))
        baseline, strict, typing = quality.quality_commands()
        self.assertEqual(baseline, ('ruff', 'check', 'openrf', 'tests', 'tools'))
        self.assertEqual(set(strict[4:]), set(mypy['files']))
        self.assertTrue({'E9', 'F', 'B006', 'B008', 'B023'} <= set(strict[3].split(',')))
        self.assertEqual(typing, ('mypy', '--config-file', 'pyproject.toml'))
        for module in modules:
            self.assertTrue((quality.ROOT / module).is_file())

    def test_missing_or_wrong_pin_stops_before_tools(self):
        for error in (None, importlib.metadata.PackageNotFoundError('ruff')):
            with self.subTest(error=error), patch.object(quality.importlib.metadata, 'version', return_value='0', side_effect=error), patch.object(quality.subprocess, 'run') as run:
                with self.assertRaises(SystemExit):
                    quality.main()
                run.assert_not_called()

    def test_all_commands_run_and_tool_failure_is_fatal(self):
        pins = dict(line.split('==') for line in (quality.ROOT / 'requirements-dev.txt').read_text().splitlines() if line and not line.startswith('#'))
        with patch.object(quality.importlib.metadata, 'version', side_effect=pins.__getitem__), patch.object(quality.subprocess, 'run') as run:
            quality.main()
            self.assertEqual(run.call_count, 3)
            for call, command in zip(run.call_args_list, quality.quality_commands()):
                self.assertEqual(call.args[0][1:], ['-m', *command])
                self.assertTrue(call.kwargs['check'])
            run.reset_mock()
            run.side_effect = subprocess.CalledProcessError(1, 'ruff')
            with self.assertRaises(subprocess.CalledProcessError):
                quality.main()
            self.assertEqual(run.call_count, 1)
