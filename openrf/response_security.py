"""HTTP response policies for the private loopback listener only."""
from typing import Protocol


class HeaderWriter(Protocol):
    def send_header(self, keyword: str, value: str) -> None: ...

SHELL_POLICY = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self' https://tiles.openfreemap.org https://*.openfreemap.org https://basemap.nationalmap.gov; img-src 'self' data: blob: https://*.openfreemap.org https://basemap.nationalmap.gov; media-src 'self' blob:; font-src 'self' data: https://*.openfreemap.org; frame-src https: http://127.0.0.1:*; worker-src 'self' blob:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
# Only the shell can host website and Kiwix frames. Generated reports need
# their inline CSS, not application scripts or network access.
INERT_POLICY = "default-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
REPORT_POLICY = INERT_POLICY + "; style-src 'unsafe-inline'"
# Keep existing worker network permissions for any local JS worker while
# removing document framing privileges. Blob workers inherit shell policy.
SCRIPT_POLICY = SHELL_POLICY.replace("frame-src https: http://127.0.0.1:*", "frame-src 'none'")
DOCUMENT_MEDIA_POLICY = "sandbox; " + INERT_POLICY


def response_policy(path: str, mime: str, status: int) -> str:
    kind = mime.split(';', 1)[0].strip().lower()
    if status == 200 and kind == 'text/html':
        if path in ('/login', '/account', '/users', '/profile'):
            return REPORT_POLICY.replace("form-action 'none'", "form-action 'self'").replace("default-src 'none'", "default-src 'none'; img-src 'self'; script-src 'self'; connect-src 'self'")
        return SHELL_POLICY if path in ('/', '/index.html') else REPORT_POLICY
    if kind in ('text/javascript', 'application/javascript'):
        return SCRIPT_POLICY
    return INERT_POLICY


def send_security_headers(handler: HeaderWriter, policy: str) -> None:
    for key, value in (
        ('X-Content-Type-Options', 'nosniff'),
        ('X-Frame-Options', 'DENY'),
        ('Referrer-Policy', 'no-referrer'),
        ('Cross-Origin-Resource-Policy', 'same-origin'),
        ('Content-Security-Policy', policy),
    ):
        handler.send_header(key, value)
