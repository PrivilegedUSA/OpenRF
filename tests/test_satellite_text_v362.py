"""Offline SBD codec reference frames, bounds, and private API boundary."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from openrf.request_errors import RequestValidationError
from openrf.satellite_text import PROFILE, decode_inbound, prepare_outbound, preview
from openrf.server import create_server
from openrf.storage import Repository


def request(direction, value):
    return {'profile': PROFILE, 'direction': direction, 'value': value, 'test_only': True}


def frame(payload):
    return (len(payload).to_bytes(2, 'big') + payload + (sum(payload) % 65536).to_bytes(2, 'big')).hex()


class SatelliteTextTests(unittest.TestCase):
    def test_documented_reference(self):
        self.assertEqual(prepare_outbound('Hello World!')['frame_hex'], '48656C6C6F20576F726C6421043D')
        report = decode_inbound('000C48656C6C6F20576F726C6421043D')
        self.assertEqual(report['text'], 'Hello World!')
        self.assertEqual(report['payload_bytes'], 12)
        self.assertEqual(decode_inbound('00000000')['state'], 'empty_test_frame')

    def test_utf8_limits_and_checksum_wrap(self):
        self.assertEqual(prepare_outbound('é'*170)['payload_bytes'], 340)
        self.assertEqual(prepare_outbound('😀'*85)['payload_bytes'], 340)
        self.assertEqual(prepare_outbound('ÿ'*170)['frame_hex'][-4:], f'{(170*(195+191))%65536:04X}')
        self.assertEqual(decode_inbound(frame(('é'*135).encode()))['payload_bytes'], 270)
        self.assertEqual(decode_inbound(frame(b'a\nb'))['text'], 'a\nb')
        for bad in ('é'*171, 'a'*341, '', ' ', '\x00', '\r', '\ud800', '\u202e', None):
            with self.subTest(bad=repr(bad)[:60]), self.assertRaises(RequestValidationError):
                prepare_outbound(bad)

    def test_corrupt_and_nontext_frames(self):
        for bad in ('00010000', '0001610062', '000161006100', '00000001', '000', '0x000000', '0000 0000', frame(b'a'*271), frame(b'\xff'), frame(b'\x00'), frame(b' '), None):
            with self.subTest(bad=str(bad)[:60]), self.assertRaises(RequestValidationError):
                decode_inbound(bad)

    def test_test_only_contract(self):
        for body in (None, {}, {**request('outbound','hi'),'test_only':1}, {**request('outbound','hi'),'profile':'unknown'}, {**request('outbound','hi'),'recipient':'x'}, request('send','hi'), request([], 'hi')):
            with self.subTest(body=body), self.assertRaises(RequestValidationError):
                preview(body)
        report=preview(request('outbound','hi'))
        self.assertEqual(report['state'],'prepared_not_sent')
        for flag in ('live','persisted','opens_serial_ports','contacts_provider','performs_transmission','delivery_verified','monitored_sos_supported'):
            self.assertIs(report[flag],False)

    def test_http_boundary(self):
        with tempfile.TemporaryDirectory() as root:
            server=create_server(Repository(Path(root)/'db'),port=0,require_auth=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            def req(auth=True,cross=False,query='',body=None):
                c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                headers={'Content-Type':'application/json'}
                if auth:headers['Authorization']='Bearer '+server.admin_token
                if cross:headers['Sec-Fetch-Site']='cross-site'
                try:
                    c.request('POST','/api/satellite/text-preview'+query,json.dumps(body if body is not None else request('outbound','hi')),headers)
                    r=c.getresponse();raw=r.read();return r.status,r.getheader('Cache-Control'),json.loads(raw) if r.status==200 else None
                finally:c.close()
            try:
                with patch('openrf.satellite_text.preview',wraps=preview) as adapter:
                    self.assertEqual(req(False)[0],401);self.assertEqual(req(cross=True)[0],403);self.assertEqual(req(query='?send=1')[0],400)
                    adapter.assert_not_called()
                    self.assertEqual(req(body={**request('outbound','hi'),'test_only':False})[0],400)
                    status,cache,result=req();self.assertEqual((status,cache),(200,'no-store'));self.assertEqual(result['state'],'prepared_not_sent')
                    self.assertEqual(req(body=request('inbound','0001610061'))[2]['text'],'a')
            finally:server.shutdown();server.server_close();thread.join(5)
