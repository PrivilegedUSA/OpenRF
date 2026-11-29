"""Pinned-key verification of single-file signed coverage catalogs (OpenSSL CLI)."""
import base64
import binascii
import json
import os
from pathlib import Path
import subprocess
import tempfile

MAX_BYTES = 8 * 1024 * 1024
FORMAT = 'openrf-coverage-signed-v1'
DOMAIN = b'OpenRF coverage catalog v1\x00'


def _crypto(args, payload):
    try:
        return subprocess.run(['openssl', *args], input=payload, capture_output=True,
                              check=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError('Coverage catalog signature operation failed (check OpenSSL and key)') from exc


def sign(raw, private_key):
    data = json.loads(raw)
    if data.get('format') != 'openrf-coverage-distribution' or data.get('publication') != 'Operator-approved distribution':
        raise ValueError('Only an approved public catalog may be signed')
    signature = _crypto(['dgst','-sha256','-sign',str(Path(private_key).resolve())], DOMAIN+raw)
    envelope = dict(format=FORMAT, payload=base64.b64encode(raw).decode('ascii'),
                    signature=base64.b64encode(signature).decode('ascii'))
    if len(json.dumps(envelope).encode())+100 > MAX_BYTES:
        raise ValueError('Signed catalog exceeds size limit')
    return envelope


def decode(raw, public_key=None):
    if len(raw)>MAX_BYTES: raise ValueError('Coverage catalog exceeds size limit')
    key = public_key or os.environ.get('OPENRF_COVERAGE_PUBLIC_KEY')
    data = json.loads(raw)
    if not isinstance(data,dict): raise ValueError('Invalid coverage catalog')
    if data.get('format') != FORMAT:
        if key and data.get('format') != 'openrf-coverage-distribution-draft':
            raise ValueError('Pinned key requires a signed coverage catalog')
        return data, False
    if not key: raise ValueError('Signed catalog requires a pinned public key')
    try:
        if set(data) != {'format','payload','signature'}: raise ValueError('Invalid signed envelope')
        payload = base64.b64decode(data['payload'],validate=True)
        sig = base64.b64decode(data['signature'],validate=True)
        if not sig or len(sig)>16384: raise ValueError('Invalid signature size')
    except (TypeError, binascii.Error) as exc:
        raise ValueError('Invalid signed envelope') from exc
    with tempfile.TemporaryDirectory(prefix='openrf-signature-') as tmp:
        path = Path(tmp)/'signature'; path.write_bytes(sig)
        _crypto(['dgst','-sha256','-verify',str(Path(key).resolve()),'-signature',str(path)], DOMAIN+payload)
    inner=json.loads(payload)
    if not isinstance(inner,dict) or inner.get('format')!='openrf-coverage-distribution' or inner.get('publication')!='Operator-approved distribution':
        raise ValueError('Invalid signed catalog payload')
    return inner, True


def read(path, public_key=None):
    with Path(path).open('rb') as f: raw=f.read(MAX_BYTES+1)
    return decode(raw,public_key)
