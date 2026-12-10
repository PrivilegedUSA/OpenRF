"""Local WSL preflight launchers: syntax and CI source-list drift checks."""
from pathlib import Path
import re
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]


class LocalPreflightTests(unittest.TestCase):
    def test_linux_launcher_syntax_and_explicit_no_push(self):
        source = (ROOT / 'tools/test-openrf-linux.sh').read_text('utf-8')
        result = subprocess.run(['bash', '-n', str(ROOT / 'tools/test-openrf-linux.sh')],
                                capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('python_bin="${1:-python3}"', source)
        self.assertIn('unittest discover -s tests -q', source)
        self.assertIn('tests/*.js', source)
        self.assertNotRegex(source, r'git\s+(push|commit|add)|curl\s|wget\s')

    def test_powershell_launcher_targets_wsl_and_project_directory(self):
        source = (ROOT / 'tools/Test-OpenRF.ps1').read_text('utf-8')
        self.assertIn('Join-Path $PSScriptRoot', source)
        self.assertIn('wslpath -u $projectRoot', source)
        self.assertIn('bash ./tools/test-openrf-linux.sh', source)
        self.assertNotRegex(source, r'(?i)git\s+(push|commit|add)|Expand-Archive|Invoke-WebRequest')

    def test_node_syntax_files_match_github_linux_ci(self):
        workflow = (ROOT / '.github/workflows/openrf-linux.yml').read_text('utf-8')
        local = (ROOT / 'tools/test-openrf-linux.sh').read_text('utf-8')
        # The shared core job must use the same preflight as WSL. Optional
        # dependency jobs intentionally run their own focused test suites.
        jobs = dict(re.findall(r'(?ms)^  ([a-z][a-z0-9-]*):\n(.*?)(?=^  [a-z][a-z0-9-]*:\n|\Z)',
                               workflow.split('jobs:\n', 1)[1]))
        core = jobs['test']
        self.assertEqual(core.count('bash tools/test-openrf-linux.sh python3'), 1)
        self.assertNotIn('unittest discover', core)
        for job, patterns in {
            'vault-crypto': ('test_vault_crypto_v353.py', 'test_personal_vault_v354.py',
                             'test_personal_vault_v355.py', 'test_personal_vault_v356.py',
                             'test_personal_vault_v357.py'),
            'satellite-orbit': ('test_satellite_orbit_v359.py', 'test_satellite_passes_v360.py'),
        }.items():
            for pattern in patterns:
                self.assertIn('python -m unittest discover -s tests -p ' + pattern, jobs[job])
        self.assertIn('for source in openrf/static/*.js; do', local)
        self.assertIn('for source in openrf/static/*.mjs tools/openrf-electron/*.js; do', local)
        self.assertIn('node --check "$source"', local)
        self.assertIn('tools/check_project_sources.py', local)
        self.assertIn('tools/build_frontend_html.py --check', local)
        checked = {p.name for p in (ROOT / 'openrf/static').glob('*.js')} | {p.name for p in (ROOT / 'openrf/static').glob('*.mjs')}
        self.assertGreater(len(checked), 8)
        self.assertTrue({'app.js', 'frontend-core.js', 'hardware-workspace.mjs'} <= checked)



if __name__ == '__main__':
    unittest.main()
