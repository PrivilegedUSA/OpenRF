"""Offline cost planning must never authorize or perform a send."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from openrf.request_errors import RequestValidationError
from openrf.satellite_cost import LIMITS, preview
from openrf.satellite_queue import listing
from openrf.server import create_server
from openrf.storage import Repository


def assumptions(**updates):
    return dict(fixed_cents=1200, attempt_cents=35, planned_attempts=20,
                extra_attempts=5, budget_cents=2000, assumptions_confirmed=True) | updates


class CostTests(unittest.TestCase):
    def test_arithmetic_and_boundaries(self):
        report = preview(assumptions())
        self.assertEqual(report['total_attempts'], 25)
        self.assertEqual(report['scenario_total_cents'], 2075)
        self.assertEqual(report['budget_difference_cents'], -75)
        self.assertFalse(report['within_assumed_budget'])
        self.assertTrue(preview(assumptions(budget_cents=2075))['within_assumed_budget'])
        self.assertTrue(preview(assumptions(budget_cents=2100))['within_assumed_budget'])
        self.assertEqual(preview(assumptions(**dict.fromkeys(LIMITS, 0)))['scenario_total_cents'], 0)
        self.assertEqual(preview(assumptions(**LIMITS))['scenario_total_cents'], 2_000_100_000_000)
        for key in ('provider_price_verified','budget_enforced','transport_available','send_authorized','contacts_provider','performs_transmission','opens_serial_ports','persisted'):
            self.assertIs(report[key], False)

    def test_invalid_fields_and_false_authorization(self):
        for key, maximum in LIMITS.items():
            for value in (True, -1, maximum+1, 1.5, '1', None):
                with self.subTest(key=key,value=value), self.assertRaises(RequestValidationError):
                    preview(assumptions(**{key:value}))
        for body in (None, [], {}, assumptions(assumptions_confirmed=1), assumptions(assumptions_confirmed=False), assumptions(send_authorized=True), assumptions(currency='EUR')):
            with self.assertRaises(RequestValidationError): preview(body)
        missing=assumptions();del missing['extra_attempts']
        with self.assertRaises(RequestValidationError): preview(missing)

    def test_authenticated_http_no_side_effects(self):
        with tempfile.TemporaryDirectory() as root:
            repo=Repository(Path(root)/'db')
            server=create_server(repo,port=0,require_auth=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            def req(body,auth=True,cross=False,query=''):
                headers={'Content-Type':'application/json'}
                if auth:headers['Authorization']='Bearer '+server.admin_token
                if cross:headers['Sec-Fetch-Site']='cross-site'
                c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                try:
                    c.request('POST','/api/satellite/cost-preview'+query,json.dumps(body),headers)
                    r=c.getresponse();raw=r.read();return r.status,r.getheader('Cache-Control'),json.loads(raw) if r.status==200 else None
                finally:c.close()
            try:
                with patch('openrf.satellite_cost.preview',wraps=preview) as calc:
                    self.assertEqual(req(assumptions(),auth=False)[0],401)
                    self.assertEqual(req(assumptions(),cross=True)[0],403)
                    self.assertEqual(req(assumptions(),query='?send=1')[0],400)
                    calc.assert_not_called()
                    self.assertEqual(req(assumptions(send_authorized=True))[0],400)
                    code,cache,report=req(assumptions())
                    self.assertEqual(code,200);self.assertIn('no-store',cache)
                    self.assertEqual(report,preview(assumptions()))
                self.assertEqual(listing(repo)['messages'],[])
            finally:server.shutdown();thread.join(5);server.server_close()
