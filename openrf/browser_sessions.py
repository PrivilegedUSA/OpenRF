"""Bounded, revocable role-bound browser sessions on the private loopback listener."""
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
        self._principals: dict[bytes, tuple[str, str]] = {}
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
                self._principals.pop(key, None)

    def valid(self, headers):
        key = self._key(headers)
        with self._lock:
            self._prune(time.monotonic())
            return key in self._sessions

    def principal(self, headers):
        key = self._key(headers)
        with self._lock:
            self._prune(time.monotonic())
            return self._principals.get(key) if key in self._sessions else None

    def activity(self, headers):
        key = self._key(headers)
        with self._lock:
            now = time.monotonic()
            self._prune(now)
            if key not in self._sessions:
                return False
            self._sessions[key] = (self._sessions[key][0], now)
            return True

    def issue(self, headers, principal=('owner', 'administrator')):
        token = secrets.token_urlsafe(32)
        key = hashlib.sha256(token.encode('ascii')).digest()
        with self._lock:
            now = time.monotonic()
            self._prune(now)
            old = self._key(headers)
            self._sessions.pop(old, None)
            self._principals.pop(old, None)
            while len(self._sessions) >= MAX_SESSIONS:
                oldest = min(self._sessions, key=self._sessions.__getitem__)
                del self._sessions[oldest]
                self._principals.pop(oldest, None)
            self._sessions[key] = (now + SESSION_SECONDS, now)
            self._principals[key] = principal
        return f'{self.cookie_name}={token}; Path=/; HttpOnly; SameSite=Strict'

    def revoke(self, headers):
        with self._lock:
            key = self._key(headers)
            self._sessions.pop(key, None)
            self._principals.pop(key, None)
        return f'{self.cookie_name}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0'

    def configure_idle(self, seconds):
        if type(seconds) is not int or not 0 <= seconds <= SESSION_SECONDS:
            raise ValueError('Invalid idle timeout')
        with self._lock:
            self.idle_seconds = seconds
            self._sessions.clear()
            self._principals.clear()

    def revoke_all(self):
        with self._lock:
            self._sessions.clear()
            self._principals.clear()

    def revoke_user(self, name):
        with self._lock:
            for key, principal in list(self._principals.items()):
                if principal[0] == name:
                    self._sessions.pop(key, None)
                    self._principals.pop(key, None)

    def shared_form(self, raw, fields):
        try:
            values = parse_qs(raw.decode('ascii'), strict_parsing=True, keep_blank_values=True, errors='strict', max_num_fields=8)
            if set(values) != set(fields) | {'csrf'} or any(len(v) != 1 for v in values.values()):
                return None
            if not hmac.compare_digest(values['csrf'][0].encode(), self.form_token.encode()):
                return None
            return {k: v[0] for k, v in values.items()}
        except (ValueError, UnicodeError):
            return None

    def account_form(self, raw: bytes):
        try:
            values = parse_qs(raw.decode('ascii'), strict_parsing=True, keep_blank_values=True,
                              errors='strict', max_num_fields=5)
            if any(len(v) != 1 for v in values.values()):
                return None
            data = {k: v[0] for k, v in values.items()}
            if not hmac.compare_digest(data.get('csrf', '').encode(), self.form_token.encode()):
                return None
            expected = {'csrf', 'action', 'current'}
            if data.get('action') in ('pin', 'password'):
                expected |= {'new', 'confirm'}
            elif data.get('action') != 'remove-pin':
                return None
            return data if set(data) == expected else None
        except (ValueError, UnicodeError):
            return None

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

    def expired_login_form(self, raw: bytes, *, shared: bool = False) -> bool:
        """Recognize a well-shaped but stale login form without accepting it."""
        try:
            values = parse_qs(raw.decode('ascii'), strict_parsing=True,
                              keep_blank_values=True, errors='strict', max_num_fields=3)
            expected = {'csrf', 'password', 'username'} if shared else {'csrf', 'password'}
            return (set(values) == expected and all(len(v) == 1 for v in values.values())
                    and not hmac.compare_digest(values['csrf'][0].encode('utf-8'), self.form_token.encode('ascii')))
        except (ValueError, UnicodeError):
            return False

    def page(self, signed_in: bool, failed: bool = False, *, pin_enabled: bool = False, open_mode: bool = False, locked: bool = False, medical_enabled: bool = False, shared_mode: bool = False, device_name: str = "OpenRF", dim_minutes: int = 0, expired: bool = False):
        from html import escape
        if open_mode:
            content = '<h1>Open mode</h1><p>Anyone using this local browser can access the owner console. Choose Personal mode in Security &amp; users to require sign-in.</p><a class="button" href="/">Return to field console</a>'
        elif signed_in:
            content = f'''<h1>Owner session</h1><p>You are signed in on this browser.</p>
<a class="button" href="/">Return to field console</a>
<form method="post" action="/logout"><input type="hidden" name="csrf" value="{self.form_token}">
<button type="submit">Sign out</button></form>'''
        else:
            message = '<p role="alert" class="error">Sign-in failed. Check your password or wait before retrying.</p>' if failed else ''
            if expired:
                message = '<p role="alert" class="error">Your sign-in form expired. Please enter your credential again.</p>'
            credential = 'Owner password or PIN' if pin_enabled else 'Owner password'
            heading = 'Device locked' if locked else 'Sign in'
            medical = '<a class="button secondary" href="/medical-id">Emergency Medical ID</a>' if medical_enabled else ''
            keypad = ''
            if pin_enabled:
                keys = ''.join(f'<button type="button" data-pin-key="{n}">{n}</button>' for n in range(1, 10))
                keypad = f'<div id="pin-pad" hidden><div class="pin-keys">{keys}<button type="button" data-pin-key="clear">Clear</button><button type="button" data-pin-key="0">0</button><button type="button" data-pin-key="back" aria-label="Delete last digit">⌫</button></div><p class="hint">Enter 4–10 digits, then select Unlock or Sign in.</p></div><button type="button" class="secondary" id="pin-toggle" hidden>Use password instead</button>'
            username = '<label for="username">Username</label><input id="username" name="username" value="owner" maxlength="24" autocomplete="username" required><p class="hint">Use owner for the owner password/PIN. Other accounts use their own password.</p>' if shared_mode else ''
            content = f'''<div class="clock" id="owner-clock" aria-label="Device local time"></div><div id="owner-date"></div><h1>{heading}</h1><p>Use your configured local credential.</p>{message}
<form method="post" action="/login"><input type="hidden" name="csrf" value="{self.form_token}">
{username}<label id="credential-label" for="password">{credential}</label><input id="password" name="password" type="password" autocomplete="current-password" required maxlength="128" autofocus>
{keypad}<button type="submit">{'Unlock' if locked else 'Sign in'}</button></form>{medical}'''
        name = f'<p class="device-name">{escape(device_name)}</p>'
        dim = f'<span id="lock-dim-minutes" hidden>{dim_minutes}</span>' if not signed_in and not open_mode and dim_minutes else ''
        return self.document(name + content + dim, session_mode=('open' if open_mode else 'personal') if signed_in else None)

    def setup_page(self, error=''):
        from html import escape
        notice = f'<p role="alert" class="error">{escape(error)}</p>' if error else ''
        return self.document(f'''<h1>Set up your OpenRF</h1><p>Choose a device name and owner password. Enter the one-time setup code displayed in the local terminal. This code expires after 15 minutes and cannot be reused after setup.</p>{notice}
<form method="post" action="/login"><input type="hidden" name="csrf" value="{self.form_token}">
<label>Setup code<input name="code" type="password" required maxlength="32" autocomplete="off" spellcheck="false"></label>
<label>Device name<input name="name" required maxlength="48" value="OpenRF"></label>
<label>Owner password<input name="password" type="password" required minlength="12" maxlength="128" autocomplete="new-password"></label>
<label>Confirm owner password<input name="confirm" type="password" required minlength="12" maxlength="128" autocomplete="new-password"></label>
<p>Use at least 12 characters. Personal mode requires sign-in; PIN and mode settings are available after setup.</p><button type="submit">Create owner account</button></form>''')

    def account_page(self, pin_enabled, open_mode, error='', shared_mode=False):
        from html import escape
        notice = f'<p role="alert" class="error">{escape(error)}</p>' if error else ''
        forms = []
        for action, title, label, hint in [('pin', 'Set or change PIN', 'New PIN', '4–10 digits; 6 or more recommended. Avoid obvious sequences and repeated patterns.'), ('password', 'Change owner password', 'New password', 'At least 12 characters, maximum 128 UTF-8 bytes.')]:
            attrs = 'inputmode="numeric" pattern="[0-9]{4,10}" minlength="4" maxlength="10"' if action == 'pin' else 'minlength="12" maxlength="128"'
            forms.append(f'''<details><summary>{title}</summary><p>{hint}</p><form action="/account" method="post"><input type="hidden" name="csrf" value="{self.form_token}"><input type="hidden" name="action" value="{action}"><label>Current owner password<input type="password" name="current" maxlength="128" autocomplete="current-password" required></label><label>{label}<input type="password" name="new" {attrs} autocomplete="new-password" required></label><label>Confirm {label.lower()}<input type="password" name="confirm" {attrs} autocomplete="new-password" required></label><button type="submit">Save</button></form></details>''')
        if pin_enabled:
            forms.append(f'''<details><summary>Remove PIN</summary><form action="/account" method="post"><input type="hidden" name="csrf" value="{self.form_token}"><input type="hidden" name="action" value="remove-pin"><label>Current owner password<input type="password" name="current" maxlength="128" autocomplete="current-password" required></label><button type="submit">Remove PIN</button></form></details>''')
        mode = 'Open — no routine sign-in' if open_mode else ('Shared — individual accounts' if shared_mode else 'Personal — credential required')
        return self.document(f'<h1>My Account</h1><p>{mode}. PIN {"enabled" if pin_enabled else "not configured"}.</p><p>Changes require the owner password and revoke all browser sessions. Open mode remains open.</p>{notice}' + ''.join(forms) + '<a class="button secondary" href="/">Return to OpenRF</a>', session_mode='open' if open_mode else 'personal')

    def users_page(self, users, mode, error='', *, device_name='OpenRF', idle_minutes=10, dim_minutes=0):
        from html import escape
        csrf = f'<input type="hidden" name="csrf" value="{self.form_token}">'
        current = '<label>Current owner password<input type="password" name="current" required maxlength="128" autocomplete="current-password"></label>'
        roles = '<label>Role<select name="role"><option value="standard">Standard</option><option value="guest">Guest</option></select></label>'
        secret = '<label>New password<input type="password" name="new" required minlength="12" maxlength="128" autocomplete="new-password"></label><label>Confirm password<input type="password" name="confirm" required minlength="12" maxlength="128" autocomplete="new-password"></label>'
        def form(action, body, label):
            return f'<form action="/users" method="post">{csrf}<input type="hidden" name="action" value="{action}">{body}{current}<button type="submit">{label}</button></form>'
        notice = f'<p role="alert" class="error">{escape(error)}</p>' if error else ''
        entries = []
        for name, role in users:
            hidden = f'<input type="hidden" name="username" value="{escape(name)}">'
            entries.append(f'<details><summary>{escape(name)} — {escape(role)}</summary>' + form('reset', hidden + secret, 'Reset account password') + form('role', hidden + roles, 'Change role') + form('delete', hidden, 'Delete account and revoke sessions') + '</details>')
        mode_form = form('mode', '<label>Security mode<select name="mode"><option value="shared">Shared</option><option value="personal">Personal</option></select></label>', 'Apply mode and sign out')
        device = form('name', f'<label>Device name<input name="name" maxlength="48" required value="{escape(device_name, quote=True)}"></label>', 'Save device name')
        idle = form('idle', f'<label>Automatic lock (minutes, 0 = off)<input name="minutes" type="number" min="0" max="120" step="1" value="{idle_minutes}" required></label><p>Applies in Personal/Shared mode; changes sign out all sessions. Startup requires sign-in after a restart in these modes.</p>', 'Save timeout and sign out')
        dim = form('dim', f'<label>Dim locked page after (minutes, 0 = off)<input name="minutes" type="number" min="0" max="120" step="1" value="{dim_minutes}" required></label><p>Visual dimming in the browser only. Touch or press a key to restore. Does not change screen power or backlight.</p>', 'Save dim timeout')
        open_form = form('open', '<p>Open mode grants anyone using this local OS/browser owner access without a password. Never expose the owner listener to Wi-Fi or the Internet.</p><label>Type OPEN to confirm<input name="confirmation" maxlength="4" required autocomplete="off"></label>', 'Enable Open mode and sign out')
        create = form('create', '<label>Username<input name="username" required maxlength="24" pattern="[a-z][a-z0-9_-]{2,23}"></label>' + roles + secret, 'Create account')
        return self.document(f'<h1>Security &amp; users</h1><p>Current mode: {escape(mode)}. Owner is the sole administrator. Restricted accounts cannot access the private console.</p>{notice}<details><summary>Device name and lock settings</summary>{device}{idle}{dim}</details><details><summary>Switch Personal / Shared mode</summary>{mode_form}</details><details><summary>Open mode (trusted local device only)</summary>{open_form}</details><details><summary>Create local account</summary>{create}</details><h2>Local accounts</h2><p>{len(users)} of 16 accounts. Changes revoke affected sessions.</p>' + ''.join(entries) + '<a class="button secondary" href="/">Return to OpenRF</a>', session_mode=mode)

    def profile_page(self, principal, error=''):
        from html import escape
        name, role = principal
        csrf = f'<input type="hidden" name="csrf" value="{self.form_token}">'
        notice = f'<p role="alert" class="error">{escape(error)}</p>' if error else ''
        change = ''
        if role == 'standard':
            change = f'<details><summary>Change my password</summary><form method="post" action="/profile">{csrf}<label>Current password<input type="password" name="current" required maxlength="128" autocomplete="current-password"></label><label>New password<input type="password" name="new" required minlength="12" maxlength="128" autocomplete="new-password"></label><label>Confirm new password<input type="password" name="confirm" required minlength="12" maxlength="128" autocomplete="new-password"></label><button type="submit">Change password and sign out</button></form></details>'
        return self.document(f'<h1>My local profile</h1><p>Signed in as <strong>{escape(name)}</strong> ({escape(role)}).</p><p>This restricted workspace does not have access to owner records, hardware controls or administrative settings. Shared services will be enabled separately in future releases.</p>{notice}{change}<form method="post" action="/logout">{csrf}<button type="submit">Sign out</button></form>', footer='Local device · Restricted account', session_mode='shared')

    def document(self, content, footer='Local device · No online account · Owner access only', *, session_mode=None):
        guard = (f'<form id="owner-lock-form" data-session-mode="{session_mode}" hidden><input name="csrf" type="hidden" value="{self.form_token}"></form><script src="/static/frontend-core.js" defer></script>' if session_mode else '')

        return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>OpenRF — Owner access</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#101d27;color:#e6eef5;font:17px system-ui,sans-serif;min-height:100vh;display:grid;place-items:center;padding:20px}}main{{width:min(100%,440px);background:#192b38;border:1px solid #3b5060;border-radius:16px;padding:28px}}img{{width:180px;max-width:100%;height:auto}}h1{{font-size:26px}}p{{line-height:1.5;color:#bacbd8}}label{{display:block;margin:18px 0 8px}}input,select,button,.button{{width:100%;min-height:48px;border:1px solid #536879;border-radius:8px;padding:12px;font:inherit}}input,select{{background:#101d27;color:#fff}}button,.button{{display:block;text-align:center;background:#27b7a0;color:#082622;font-weight:700;margin-top:16px;text-decoration:none;cursor:pointer}}:focus-visible{{outline:3px solid #f4bf68;outline-offset:3px}}.clock{{font-size:clamp(36px,9vw,64px);font-variant-numeric:tabular-nums;font-weight:600;margin-top:18px}}.secondary{{background:transparent;color:#e6eef5}}.error{{color:#ffb7ae}}[hidden]{{display:none!important}}.pin-keys{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:12px}}.pin-keys button{{margin:0;min-height:48px;padding:6px;background:#233746;color:#e6eef5;font-size:22px}}.pin-keys button[data-pin-key=clear]{{font-size:15px}}.hint{{font-size:14px;margin:8px 0}}details{{border-top:1px solid #3b5060;padding:14px 0}}summary{{cursor:pointer;min-height:32px;font-weight:700}}#pin-toggle{{margin-top:8px}}body.lock-dimmed{{background:#080b0e}}body.lock-dimmed main{{filter:brightness(.28)}}small{{display:block;margin-top:24px;color:#bacbd8}}
</style></head><body><main><img src="/static/assets/openrf-wordmark-light.png" alt="OpenRF">{content}<small>{footer}</small></main>{guard}<script src="/static/owner-lock.js" defer></script></body></html>'''.encode('utf-8')
