"""Offline, per-session TLS identity. No CA or trust-store changes."""
import hashlib
import ipaddress
from pathlib import Path
import shutil
import ssl
import subprocess
import tempfile


def available():
    return shutil.which('openssl') is not None


def session_context(address):
    address = str(ipaddress.IPv4Address(address))
    executable = shutil.which('openssl')
    if not executable:
        raise ValueError('HTTPS requires the optional openssl executable. No HTTP fallback was started.')
    # Private temporary directory; no key or cert is persisted in the library.
    with tempfile.TemporaryDirectory(prefix='openrf-guest-tls-') as directory:
        key = Path(directory) / 'key.pem'
        cert = Path(directory) / 'cert.pem'
        try:
            subprocess.run([executable, 'req', '-x509', '-newkey', 'rsa:2048',
                            '-nodes', '-sha256', '-days', '1', '-subj', '/CN=OpenRF temporary library',
                            '-addext', f'subjectAltName=IP:{address}',
                            '-addext', 'basicConstraints=critical,CA:FALSE',
                            '-addext', 'extendedKeyUsage=serverAuth',
                            '-keyout', str(key), '-out', str(cert)],
                           check=True, timeout=15, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            key.chmod(0o600)
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.load_cert_chain(str(cert), str(key))
            der = ssl.PEM_cert_to_DER_cert(cert.read_text(encoding='ascii'))
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            raise ValueError('Unable to create a local TLS identity. Check OpenSSL; no HTTP fallback was started.') from exc
        fingerprint = ':'.join(f'{byte:02X}' for byte in hashlib.sha256(der).digest())
        return context, fingerprint
