"""Bounded, revocable single-owner browser sessions on the private loopback listener."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from urllib.parse import parse_qs

SESSION_SECONDS = 12 * 3600
MAX_SESSIONS = 8
DEFAULT_IDLE_SECONDS = 600


class BrowserSessions:
    def __init__(self, port: int, idle_seconds: int = DEFAULT_IDLE_SECONDS):
        if type(idle_seconds) is not int or not 0 <= idle_seconds <= SESSION_SECONDS:
            raise ValueError('Invalid idle timeout')
        self.idle_seconds = idle_seconds
        self.cookie_name = f'openrf_session_{port}'
        self.form_token = secrets.token_urlsafe(32)
        self._sessions: dict[bytes, tuple[float, float]] = {}
        self._lock = threading.Lock()

    def _key(self, headers):
        values = headers.get_all('Cookie', [])
        if len(values) != 1 or len(values[0]) > 8192:
            return None
        matches = [v.partition('=')[2] for v in values[0].split(';')
                   if v.strip().partition('=')[0] == self.cookie_name]
        if len(matches) != 1 or len(matches[0]) != 43 or not matches[0].isascii():
            return None
        return hashlib.sha256(matches[0].encode('ascii')).digest()

    def _prune(self, now):
        for key, (expiry, activity) in list(self._sessions.items()):
            if expiry <= now or (self.idle_seconds and activity + self.idle_seconds <= now):
                del self._sessions[key]

    def valid(self, headers):
        key = self._key(headers)
        with self._lock:
            self._prune(time.monotonic())
            return key in self._sessions

    def activity(self, headers):
        key = self._key(headers)
        with self._lock:
            now = time.monotonic()
            self._prune(now)
            if key not in self._sessions:
                return False
            self._sessions[key] = (self._sessions[key][0], now)
            return True

    def issue(self, headers):
        token = secrets.token_urlsafe(32)
        key = hashlib.sha256(token.encode('ascii')).digest()
        with self._lock:
            now = time.monotonic()
            self._prune(now)
            self._sessions.pop(self._key(headers), None)
            while len(self._sessions) >= MAX_SESSIONS:
                del self._sessions[min(self._sessions, key=self._sessions.__getitem__)]
            self._sessions[key] = (now + SESSION_SECONDS, now)
        return f'{self.cookie_name}={token}; Path=/; HttpOnly; SameSite=Strict'

    def revoke(self, headers):
        with self._lock:
            self._sessions.pop(self._key(headers), None)
        return f'{self.cookie_name}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0'

    def form(self, raw: bytes, *, login: bool):
        try:
            values = parse_qs(raw.decode('ascii'), strict_parsing=True,
                              keep_blank_values=True, errors='strict', max_num_fields=2)
            expected = {'csrf', 'password'} if login else {'csrf'}
            if set(values) != expected or any(len(v) != 1 for v in values.values()):
                return None
            if not hmac.compare_digest(values['csrf'][0].encode('utf-8'), self.form_token.encode('ascii')):
                return None
            return values['password'][0] if login else True
        except (ValueError, UnicodeError):
            return None

    def page(self, signed_in: bool, failed: bool = False, *, pin_enabled: bool = False, open_mode: bool = False, locked: bool = False, medical_enabled: bool = False):
        if open_mode:
            content = '<h1>Open mode</h1><p>Anyone using this local browser can access the owner console. Stop the server and select Personal mode to require sign-in.</p><a class="button" href="/">Return to field console</a>'
        elif signed_in:
            content = f'''<h1>Owner session</h1><p>You are signed in on this browser.</p>
<a class="button" href="/">Return to field console</a>
<form method="post" action="/logout"><input type="hidden" name="csrf" value="{self.form_token}">
<button type="submit">Sign out</button></form>'''
        else:
            message = '<p role="alert" class="error">Sign-in failed. Check your password or wait before retrying.</p>' if failed else ''
            credential = 'Owner password or PIN' if pin_enabled else 'Owner password'
            heading = 'Device locked' if locked else 'Sign in'
            medical = '<a class="button secondary" href="/medical-id">Emergency Medical ID</a>' if medical_enabled else ''
            content = f'''<div class="clock" id="owner-clock" aria-label="Device local time"></div><div id="owner-date"></div><h1>{heading}</h1><p>Use your configured local credential.</p>{message}
<form method="post" action="/login"><input type="hidden" name="csrf" value="{self.form_token}">
<label for="password">{credential}</label><input id="password" name="password" type="password" autocomplete="current-password" required maxlength="128" autofocus>
<button type="submit">{'Unlock' if locked else 'Sign in'}</button></form>{medical}'''
        return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>OpenRF — Owner access</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#101d27;color:#e6eef5;font:17px system-ui,sans-serif;min-height:100vh;display:grid;place-items:center;padding:20px}}main{{width:min(100%,440px);background:#192b38;border:1px solid #3b5060;border-radius:16px;padding:28px}}img{{width:180px;max-width:100%;height:auto}}h1{{font-size:26px}}p{{line-height:1.5;color:#bacbd8}}label{{display:block;margin:18px 0 8px}}input,button,.button{{width:100%;min-height:48px;border:1px solid #536879;border-radius:8px;padding:12px;font:inherit}}input{{background:#101d27;color:#fff}}button,.button{{display:block;text-align:center;background:#27b7a0;color:#082622;font-weight:700;margin-top:16px;text-decoration:none;cursor:pointer}}:focus-visible{{outline:3px solid #f4bf68;outline-offset:3px}}.clock{{font-size:clamp(36px,9vw,64px);font-variant-numeric:tabular-nums;font-weight:600;margin-top:18px}}.secondary{{background:transparent;color:#e6eef5}}.error{{color:#ffb7ae}}small{{display:block;margin-top:24px;color:#bacbd8}}
</style></head><body><main><img src="/static/assets/openrf-wordmark-light.png" alt="OpenRF">{content}<small>Local device · No online account · Owner access only</small></main><script src="/static/owner-lock.js" defer></script></body></html>'''.encode('utf-8')
