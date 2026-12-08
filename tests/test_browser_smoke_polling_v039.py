"""Regression protection for polling under the strict application CSP."""
import ast
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

SOURCE = Path(__file__).resolve().parents[1] / 'tools/check_browser.py'
SPEC = importlib.util.spec_from_file_location('openrf_browser_smoke', SOURCE)
assert SPEC and SPEC.loader
smoke = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(smoke)


class BrowserPollingTests(unittest.TestCase):
    def test_delayed_condition_uses_separate_evaluations(self):
        page = Mock()
        page.evaluate.side_effect = [False, False, True]
        with patch.object(smoke.time, 'sleep') as sleep:
            smoke.wait_for_condition(page, 'selector => !!document.querySelector(selector)', arg='#late')
        self.assertEqual(page.evaluate.call_count, 3)
        self.assertEqual(sleep.call_count, 2)
        page.evaluate.assert_called_with('selector => !!document.querySelector(selector)', '#late')
        page.wait_for_function.assert_not_called()

    def test_timeout_and_real_errors_not_swallowed(self):
        page = Mock()
        page.evaluate.return_value = False
        with self.assertRaisesRegex(AssertionError, 'timed out'):
            smoke.wait_for_condition(page, 'false', timeout=0)
        page.evaluate.side_effect = RuntimeError('browser failure')
        with self.assertRaisesRegex(RuntimeError, 'browser failure'):
            smoke.wait_for_condition(page, 'true')

    def test_no_in_document_polling_and_image_decode_assertion_preserved(self):
        source = SOURCE.read_text()
        tree = ast.parse(source)
        self.assertFalse(any(isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                             and n.func.attr == 'wait_for_function' for n in ast.walk(tree)))
        self.assertIn("expect(page.locator('#journal-media-preview img')).to_have_js_property('naturalWidth', 1)", source)
        self.assertIn("window.__openrfTestInlineExecuted === false", source)
        self.assertNotIn('bypass_csp=True', source)


if __name__ == '__main__':
    unittest.main()
