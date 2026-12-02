import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class ControllerReferenceTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('g++'), 'C++ compiler unavailable')
    def test_host_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'guard-test'
            subprocess.run(['g++', '-std=c++17', '-Wall', '-Wextra', '-Werror', str(ROOT / 'firmware/openrf-radio-controller-reference/test_guard.cpp'), '-o', str(target)], check=True, timeout=30)
            subprocess.run([str(target)], check=True, timeout=5)
