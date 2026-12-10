"""Location preview requires explicit consent and never writes the outbox."""
import http.client
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from openrf.request_errors import RequestValidationError
from openrf.satellite_checkin import preview
from openrf.satellite_queue import listing, change
from openrf.satellite_text import PROFILE
from openrf.server import create_server
from openrf.storage import Repository


def manual(lat=0, lon=0):
    return {'source': 'manual', 'location_confirmed': True, 'latitude': lat, 'longitude': lon}


def fix(**changes):
    return {'source': 'gpsd', 'status': 'fix', 'latitude': 12.3456789, 'longitude': -45.1234567,
            'accuracy_m': 4.2, 'utc_timestamp': datetime.now(timezone.utc).isoformat(), **changes}


GPS = {'source': 'gpsd', 'location_confirmed': True}


class CheckinTests(unittest.TestCase):
    def test_manual_and_limits(self):
        with patch('openrf.satellite_checkin.read_local_gpsd') as reader:
            report = preview(manual(90, -180))
            self.assertIn('Lat 90.00000, Lon -180.00000', report['text'])
            self.assertIn('not GPS verified', report['text'])
            self.assertIn('Accuracy unknown', report['text'])
            self.assertEqual(report['payload_bytes'], len(report['text'].encode()))
            self.assertLessEqual(report['payload_bytes'], 340)
            for flag in ('persisted', 'performs_transmission', 'contacts_provider', 'delivery_verified', 'monitored_sos_supported'):
                self.assertIs(report[flag], False)
            for body in (None, {}, manual(True), manual(float('nan')), manual(91), manual(0, -181), manual(10**400), manual('0'), {**manual(), 'location_confirmed':1}, {**manual(), 'send':True}, {**GPS, 'latitude':0}):
                with self.assertRaises(RequestValidationError): preview(body)
            reader.assert_not_called()

    def test_gpsd_fresh_only(self):
        with patch('openrf.satellite_checkin.read_local_gpsd', return_value=fix()) as reader:
            report=preview(GPS)
            reader.assert_called_once_with()
            self.assertIn('Lat 12.34568, Lon -45.12346', report['text'])
            self.assertIn('local gpsd reported; unverified', report['text'])
            self.assertIn('Reported horizontal error estimate 5 m', report['text'])
            self.assertIn('Fix UTC', report['text'])
            self.assertFalse(report['persisted'])
        for invalid in (fix(status='no_fix'), fix(status='no_accuracy'), fix(accuracy_m=None), fix(accuracy_m=-1), fix(source='manual'), fix(latitude=True), fix(utc_timestamp='bad'), fix(utc_timestamp='2020-01-01T00:00:00'), fix(utc_timestamp=(datetime.now(timezone.utc)-timedelta(seconds=16)).isoformat()), fix(utc_timestamp=(datetime.now(timezone.utc)+timedelta(seconds=4)).isoformat())):
            with patch('openrf.satellite_checkin.read_local_gpsd', return_value=invalid), self.assertRaises(RequestValidationError): preview(GPS)

    def test_single_read_guard(self):
        from openrf.satellite_checkin import _READ_LOCK
        with _READ_LOCK, patch('openrf.satellite_checkin.read_local_gpsd') as reader:
            with self.assertRaises(RequestValidationError): preview(GPS)
            reader.assert_not_called()
        with patch('openrf.satellite_checkin.read_local_gpsd', return_value=fix()):
            self.assertEqual(preview(GPS)['state'], 'prepared_not_sent')

    def test_http_private_preview_then_explicit_queue(self):
        with tempfile.TemporaryDirectory() as root:
            repo=Repository(Path(root)/'db')
            server=create_server(repo,port=0,require_auth=True)
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            def req(body,auth=True,cross=False,query=''):
                c=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                headers={'Content-Type':'application/json'}
                if auth: headers['Authorization']='Bearer '+server.admin_token
                if cross: headers['Sec-Fetch-Site']='cross-site'
                try:
                    c.request('POST','/api/satellite/checkin-preview'+query,json.dumps(body),headers)
                    r=c.getresponse(); raw=r.read(); return r.status,r.getheader('Cache-Control'),json.loads(raw) if r.status==200 else None
                finally: c.close()
            try:
                with patch('openrf.satellite_checkin.read_local_gpsd',return_value=fix()) as reader:
                    self.assertEqual(req(GPS,auth=False)[0],401)
                    self.assertEqual(req(GPS,cross=True)[0],403)
                    self.assertEqual(req(GPS,query='?send=1')[0],400)
                    self.assertEqual(req({**GPS,'location_confirmed':False})[0],400)
                    reader.assert_not_called()
                    status,cache,report=req(GPS)
                    self.assertEqual((status,cache),(200,'no-store'))
                    reader.assert_called_once()
                self.assertEqual(listing(repo)['messages'],[])
                body={'action':'queue','text':report['text'],'profile':PROFILE,'local_only_confirmed':False}
                with self.assertRaises(RequestValidationError): change(repo,body)
                row=change(repo,{**body,'local_only_confirmed':True})['messages'][0]
                self.assertEqual(row['text'],report['text'])
                self.assertEqual(row['state'],'queued_not_sent')
                self.assertFalse(row['delivery_verified'])
            finally: server.shutdown();server.server_close();thread.join(5)
