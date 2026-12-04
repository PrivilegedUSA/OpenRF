"""Generated offline HTML is byte-identical to ordered local source fragments."""
from pathlib import Path
import subprocess
import sys
import unittest


class FrontendHTMLTests(unittest.TestCase):
    def test_generated_index_is_current(self):
        root = Path(__file__).resolve().parents[1]
        subprocess.run([sys.executable, str(root / 'tools/build_frontend_html.py'), '--check'], check=True)
