import base64
import struct
import zlib
import unittest
from unittest.mock import patch
from openrf.survival_qr import connection_qr
from openrf.vendor_qrcode import QRCode, constants

class ConnectionQRTests(unittest.TestCase):
    def test_png_matrix_and_quiet_zone(self):
        url = 'http://192.168.100.255:65535/'
        qr = QRCode(error_correction=constants.ERROR_CORRECT_M, border=4)
        qr.add_data(url, optimize=0)
        matrix = qr.get_matrix()
        uri = connection_qr(url)
        self.assertTrue(uri.startswith('data:image/png;base64,'))
        raw = base64.b64decode(uri.split(',', 1)[1], validate=True)
        self.assertEqual(raw[:8], b'\x89PNG\r\n\x1a\n')
        width, height, depth, color, *_ = struct.unpack('>IIBBBBB', raw[16:29])
        self.assertEqual((width,height,depth,color),(len(matrix)*8,len(matrix)*8,8,0))
        at=8; compressed=b''
        while at<len(raw):
            length,kind=struct.unpack('>I4s',raw[at:at+8]); payload=raw[at+8:at+8+length]
            self.assertEqual(struct.unpack('>I',raw[at+8+length:at+12+length])[0],zlib.crc32(kind+payload))
            if kind==b'IDAT':compressed+=payload
            at+=length+12
        pixels=zlib.decompress(compressed)
        self.assertEqual(len(pixels),(width+1)*height)
        for y,row in enumerate(matrix):
            self.assertEqual(pixels[y*8*(width+1):(y*8+1)*(width+1)],b'\0'+b''.join((b'\0' if dark else b'\xff')*8 for dark in row))
        self.assertTrue(all(not any(row) for row in matrix[:4]+matrix[-4:]))
        self.assertTrue(all(not any(row[:4]+row[-4:]) for row in matrix))
    def test_reject_non_guest_urls(self):
        for url in ['http://openrf:secret@192.168.0.2:80/','http://192.168.0.2:80/?password=x','https://example.com/','http://8.8.8.8:80/','http://192.168.0.2:65536/','http://192.168.0.2:0/','http://192.168.0.2:80/#secret','http://192.168.0.2:80/path']:
            with self.subTest(url=url), self.assertRaises(ValueError):connection_qr(url)
    def test_generated_locally(self):
        with patch('socket.socket',side_effect=AssertionError('QR must not use network')):
            self.assertEqual(connection_qr('http://10.0.0.1:1/'),connection_qr('http://10.0.0.1:1/'))
