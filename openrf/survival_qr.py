"""Offline, credential-free QR for the exact temporary guest URL."""
import base64
import ipaddress
import re
import struct
import zlib


def connection_qr(url):
    # Only a literal IPv4 guest root and port; no credentials, query or fragment.
    match = re.fullmatch(r'https?://([0-9.]+):([0-9]{1,5})/', url)
    if not match:
        raise ValueError('Invalid guest address')
    address = ipaddress.IPv4Address(match[1])
    if not any(address in ipaddress.IPv4Network(net) for net in
               ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','127.0.0.0/8')) or not 1 <= int(match[2]) <= 65535:
        raise ValueError('Invalid guest address')
    return _render_png(url)


def _render_png(payload):
    """Shared offline renderer. Only connection_qr accepts browser URLs."""
    from .vendor_qrcode import QRCode, constants
    qr = QRCode(error_correction=constants.ERROR_CORRECT_M, border=4)
    qr.add_data(payload, optimize=0)
    matrix = qr.get_matrix()
    # Render high-contrast grayscale PNG with integer module sizes and quiet zone.
    scale = 8
    width = len(matrix) * scale
    raw = b''.join((b'\0' + b''.join((b'\0' if dark else b'\xff') * scale for dark in row)) * scale for row in matrix)
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    png = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, width, 8, 0, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))
    return 'data:image/png;base64,' + base64.b64encode(png).decode('ascii')
