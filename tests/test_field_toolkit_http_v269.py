from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from openrf import __version__
from openrf.server import create_server
from openrf.storage import Repository

class FieldToolkitHTTPTests(unittest.TestCase):
    def test_local_assets(self):
        with TemporaryDirectory() as temp:
            server=create_server(Repository(Path(temp)/'openrf.sqlite3'),port=0, require_auth=False)
            worker=Thread(target=server.serve_forever,daemon=True);worker.start()
            try:
                for path,needle in [('/','page-field-toolkit'),(f'/static/field-calculations.js?v={__version__}','OpenRFFieldCalculations'),(f'/static/field-toolkit.js?v={__version__}','field-toolkit-')]:
                    conn=HTTPConnection('127.0.0.1',server.server_port,timeout=5)
                    try:
                        conn.request('GET',path);reply=conn.getresponse();data=reply.read()
                        self.assertEqual(reply.status,200,path);self.assertIn(needle.encode(),data)
                    finally:conn.close()
            finally:
                server.shutdown();server.server_close();worker.join(timeout=5)
