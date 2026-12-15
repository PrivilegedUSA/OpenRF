"""Offline TLS identities: temporary library or persistent participant. No CA changes."""
from .request_errors import RequestValidationError
from datetime import datetime, timedelta, timezone
import hashlib
import ipaddress
import os
import stat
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


def private_directory(path: Path) -> Path:
    """Owner-only authorization directory, never a configured content root."""
    path.mkdir(mode=0o700, exist_ok=True)
    info = path.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
            or info.st_mode & 0o077):
        raise RequestValidationError('Guest security directory must be private and owner-controlled')
    return path


def _context(cert: Path, key: Path) -> tuple[ssl.SSLContext, str]:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.set_ciphers(TLS12_CIPHERS)
    context.options |= ssl.OP_CIPHER_SERVER_PREFERENCE
    context.load_cert_chain(str(cert), str(key))
    # Combined PEM files store the certificate first.
    pem = cert.read_text(encoding='ascii').split('-----END CERTIFICATE-----', 1)[0] + '-----END CERTIFICATE-----'
    der = ssl.PEM_cert_to_DER_cert(pem)
    return context, ':'.join(f'{byte:02X}' for byte in hashlib.sha256(der).digest())


def public_certificate(identity: Path, fingerprint: str) -> str:
    """Return only the validated public leaf, never the combined private PEM."""
    try:
        fd = os.open(identity, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_mode & 0o077 or info.st_nlink != 1):
                raise ValueError('Unsafe identity')
            data = stream.read(16385)
        if len(data) > 16384 or not data.startswith(b'-----BEGIN CERTIFICATE-----'):
            raise ValueError('Invalid identity')
        pem = data.split(b'-----END CERTIFICATE-----', 1)[0].decode('ascii') + '-----END CERTIFICATE-----\n'
        der = ssl.PEM_cert_to_DER_cert(pem)
        actual = ':'.join(f'{byte:02X}' for byte in hashlib.sha256(der).digest())
        if actual != fingerprint:
            raise ValueError('Identity changed')
        return pem
    except (OSError, ValueError) as exc:
        raise RequestValidationError('Cannot export the validated public guest certificate') from exc


def session_context(address: str, identity: Path | None = None) -> tuple[ssl.SSLContext, str]:
    address = str(ipaddress.IPv4Address(address))
    executable = shutil.which('openssl')
    if not executable:
        raise RequestValidationError('HTTPS requires the optional openssl executable. No HTTP fallback was started.')
    executable = str(Path(executable).absolute())
    # A pairing identity is retained per address; legacy library sessions stay ephemeral.
    if identity is not None and (identity.exists() or identity.is_symlink()):
        try:
            fd = os.open(identity, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, 'rb') as stream:
                info = os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                        or info.st_mode & 0o077 or info.st_nlink != 1):
                    raise ValueError('Unsafe identity')
                data = stream.read(16385)
                if len(data) > 16384:
                    raise ValueError('Identity too large')
            with tempfile.TemporaryDirectory(prefix='openrf-guest-check-') as directory:
                pem = Path(directory) / 'identity.pem'
                pem.write_bytes(data)
                # Fail closed on expiry or wrong SAN; do not silently replace a pinned identity.
                for args in (['-checkend', '86400'], ['-checkip', address]):
                    result = subprocess.run([executable, 'x509', '-in', str(pem), '-noout', *args],
                                            capture_output=True, timeout=5, check=True, env={**os.environ, "LC_ALL": "C"})
                    if args[0] == '-checkip' and b'does match certificate' not in result.stdout:
                        raise ValueError('Wrong address')
                return _context(pem, pem)
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            raise RequestValidationError('Stored guest certificate is invalid or near expiry. Stop OpenRF and rotate the identity as documented; no fallback.') from exc
    # Private temporary directory for generation.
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
                            '-nodes', '-sha256', '-subj', '/CN=OpenRF participant service' if identity is not None else '/CN=OpenRF temporary library',
                            '-keyout', 'key.pem', '-out', 'request.pem'], cwd=directory, check=True, timeout=15,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            key.chmod(0o600)
            now = datetime.now(timezone.utc)
            # Accommodate modest offline clock skew, not arbitrary wrong dates.
            start = (now - timedelta(days=1)).strftime('%Y%m%d%H%M%SZ')
            end = (now + timedelta(days=365 if identity is not None else 2)).strftime('%Y%m%d%H%M%SZ')
            subprocess.run([executable, 'ca', '-selfsign', '-batch', '-notext',
                            '-config', 'identity.cnf', '-in', 'request.pem',
                            '-out', 'cert.pem', '-startdate', start, '-enddate', end], cwd=directory, check=True, timeout=15,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            tls_result = _context(cert, key)
            if identity is not None:
                # Publish atomically without overwriting an existing identity.
                fd, name = tempfile.mkstemp(prefix='.identity-', dir=identity.parent)
                try:
                    with os.fdopen(fd, 'wb') as stream:
                        stream.write(cert.read_bytes() + key.read_bytes())
                        stream.flush()
                        os.fsync(stream.fileno())
                    os.link(name, identity)
                finally:
                    os.unlink(name)
            return tls_result
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            raise RequestValidationError('Unable to create a local TLS identity. Check OpenSSL; no HTTP fallback was started.') from exc
