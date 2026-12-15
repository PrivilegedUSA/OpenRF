"""Audit coverage checks are structural, never claims of feature acceptance."""
import copy
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('feature_completion', ROOT/'tools/check_feature_completion.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

class CompletionRegisterTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT/'docs/FEATURE_COMPLETION_REGISTER.json').read_text())

    def test_checked_in_audit_matches_and_covers_source(self):
        groups,pages,routes = audit.check(ROOT)
        self.assertGreaterEqual(groups, 41)
        self.assertEqual(pages, len(list((ROOT/'tools/frontend_html').glob('page-*.html'))))
        self.assertEqual(routes, len(list((ROOT/'openrf/routes').glob('*.py')))-1)

    def test_missing_page_and_route_detected(self):
        for key in ('pages','routes'):
            with self.subTest(key=key):
                data=copy.deepcopy(self.data)
                victim=next(r[key][0] for r in data['records'] if r[key])
                for row in data['records']:
                    row[key]=[v for v in row[key] if v!=victim]
                with self.assertRaisesRegex(ValueError,'coverage drift'):
                    audit.validate(ROOT,data)

    def test_invalid_evidence_and_duplicate_ids_detected(self):
        for invalid in ('../outside', 'openrf/not-a-real-source.py'):
            data=copy.deepcopy(self.data)
            data['records'][0]['sources']=[invalid]
            with self.assertRaisesRegex(ValueError,'evidence path'):
                audit.validate(ROOT,data)
        data=copy.deepcopy(self.data)
        data['records'].append(data['records'][0])
        with self.assertRaisesRegex(ValueError,'duplicate'):
            audit.validate(ROOT,data)

    def test_missing_phase_and_gate_detected(self):
        data=copy.deepcopy(self.data)
        for row in data['records']:
            row['phase']=', '.join(x.strip() for x in row['phase'].split(',') if x.strip()!='16') or '0'
        with self.assertRaisesRegex(ValueError,'phase coverage drift'):
            audit.validate(ROOT,data)
        data=copy.deepcopy(self.data)
        data['records'][0]['acceptance']=''
        with self.assertRaisesRegex(ValueError,'acceptance gate'):
            audit.validate(ROOT,data)
