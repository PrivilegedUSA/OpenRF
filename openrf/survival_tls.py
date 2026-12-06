"""Offline, per-session TLS identity. No CA or trust-store changes."""
from .request_errors import RequestValidationError
from datetime import datetime, timedelta, timezone
import hashlib
import ipaddress
from pathlib import Path
import secrets
import shutil
import ssl
import subprocess
import tempfile

# TLS 1.3 suites are already AEAD with ephemeral key agreement by default.
TLS12_CIPHERS = ':'.join(('ECDHE-RSA-AES128-GCM-SHA256',
                         'ECDHE-RSA-AES256-GCM-SHA384',
                         'ECDHE-RSA-CHACHA20-POLY1305'))


def available() -> bool:
    return shutil.which('openssl') is not None


def session_context(address: str) -> tuple[ssl.SSLContext, str]:
    address = str(ipaddress.IPv4Address(address))
    executable = shutil.which('openssl')
    if not executable:
        raise RequestValidationError('HTTPS requires the optional openssl executable. No HTTP fallback was started.')
    executable = str(Path(executable).absolute())
    # Private temporary directory; no key, cert, CSR or signing database is persisted.
    with tempfile.TemporaryDirectory(prefix='openrf-guest-tls-') as directory:
        root = Path(directory)
        key = root / 'key.pem'
        cert = root / 'cert.pem'
        try:
            # Use the widely supported ca -selfsign date options rather than
            # newer x509 date-setting flags. This is not a reusable CA.
            (root / 'index').touch()
            (root / 'serial').write_text('01' + secrets.token_hex(15) + '\n', encoding='ascii')
            (root / 'identity.cnf').write_text(f'''[ca]
default_ca = local
[local]
database = index
serial = serial
new_certs_dir = .
private_key = key.pem
default_md = sha256
policy = policy
x509_extensions = extensions
[policy]
commonName = supplied
[extensions]
subjectAltName = IP:{address}
basicConstraints = critical,CA:FALSE
extendedKeyUsage = serverAuth
keyUsage = critical,digitalSignature,keyEncipherment
''', encoding='ascii')
            subprocess.run([executable, 'req', '-new', '-newkey', 'rsa:2048',
                            '-nodes', '-sha256', '-subj', '/CN=OpenRF temporary library',
                            '-keyout', 'key.pem', '-out', 'request.pem'], cwd=directory, check=True, timeout=15,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            key.chmod(0o600)
            now = datetime.now(timezone.utc)
            # Accommodate modest offline clock skew, not arbitrary wrong dates.
            start = (now - timedelta(days=1)).strftime('%Y%m%d%H%M%SZ')
            end = (now + timedelta(days=2)).strftime('%Y%m%d%H%M%SZ')
            subprocess.run([executable, 'ca', '-selfsign', '-batch', '-notext',
                            '-config', 'identity.cnf', '-in', 'request.pem',
                            '-out', 'cert.pem', '-startdate', start, '-enddate', end], cwd=directory, check=True, timeout=15,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.set_ciphers(TLS12_CIPHERS)
            context.options |= ssl.OP_CIPHER_SERVER_PREFERENCE
            context.load_cert_chain(str(cert), str(key))
            der = ssl.PEM_cert_to_DER_cert(cert.read_text(encoding='ascii'))
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            raise RequestValidationError('Unable to create a local TLS identity. Check OpenSSL; no HTTP fallback was started.') from exc
        fingerprint = ':'.join(f'{byte:02X}' for byte in hashlib.sha256(der).digest())
        return context, fingerprint
