"""Opt-in ephemeral, shared guest bulletin board. No private mail or dispatch."""
from datetime import datetime, timezone
import secrets
import threading
from html import escape
from .request_errors import RequestValidationError

MAX_MESSAGE = 500
MAX_MESSAGES = 40
MAX_BODY = 8192


def clean_text(value, *, empty=False):
    if not isinstance(value, str) or len(value) > MAX_MESSAGE:
        raise RequestValidationError('Use at most 500 characters')
    if any(ord(c) < 32 and c not in '\n\r\t' or 127 <= ord(c) < 160 or 0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise RequestValidationError('Invalid text characters')
    value = value.strip()
    if not value and not empty:
        raise RequestValidationError('Enter a message')
    return value


class GuestBoard:
    def __init__(self, bulletin, allow_posts=True):
        self.bulletin = clean_text(bulletin, empty=True)
        if type(allow_posts) is not bool:
            raise RequestValidationError("Posting permission must be a boolean")
        self.allow_posts = allow_posts
        self.session_id = secrets.token_hex(16)
        self.token = secrets.token_urlsafe(32)
        self.lock = threading.Lock()
        self.messages = []
        self.last_post = None

    def add(self, text, session):
        text = clean_text(text)
        with self.lock:
            if not session.alive() or not session.available.is_set():
                return 410
            if not self.allow_posts:
                return 403
            now = session.clock()
            if len(self.messages) >= MAX_MESSAGES or (self.last_post is not None and now - self.last_post < 1):
                return 429
            self.messages.append({'id': secrets.token_hex(16), 'text': text, 'time': datetime.now(timezone.utc).isoformat(timespec='seconds')})
            self.last_post = now
            return 303

    def snapshot(self):
        with self.lock:
            return {'session_id': self.session_id, 'allow_posts': self.allow_posts,
                    'bulletin': self.bulletin, 'messages': [dict(m) for m in self.messages]}

    def moderate(self, session, session_id, action, value=None):
        """Host-only commands, serialized with guest posts and checked against session identity."""
        with self.lock:
            if session_id != self.session_id or not session.alive() or not session.available.is_set():
                raise RequestValidationError('Board session changed or unavailable; refresh status')
            if action == 'set_posting' and type(value) is bool:
                self.allow_posts = value
            elif action == 'set_notice':
                self.bulletin = clean_text(value, empty=True)
            elif action == 'remove' and isinstance(value, str) and any(m['id'] == value for m in self.messages):
                self.messages = [m for m in self.messages if m['id'] != value]
            elif action == 'clear' and value is None:
                self.messages.clear()
            else:
                raise RequestValidationError('Invalid moderation action or message no longer present')

    def clear(self):
        with self.lock:
            self.bulletin = ''
            self.allow_posts = False
            self.messages.clear()


def render_board(board):
    data = board.snapshot()
    bulletin = escape(data['bulletin']) or 'No host notice supplied.'
    entries = ''.join(f'<li><strong>Guest (unverified)</strong><p>{escape(m["time"])}</p><p style="white-space:pre-wrap">{escape(m["text"])}</p></li>' for m in data['messages'])
    form = (f'<form action="/messages" method="post"><input type="hidden" name="token" value="{escape(board.token)}">'
            '<label for="message">Shared message (500 characters maximum)</label><textarea id="message" name="message" maxlength="500" required rows="4" style="display:block;width:100%;font:inherit"></textarea>'
            '<button type="submit" style="font:inherit;min-height:44px;margin-top:8px">Post to everyone</button></form>'
            if len(data['messages']) < MAX_MESSAGES else '<p>Board full. Ask the host to remove messages.</p>')
    if not data['allow_posts']:
        form = '<p>Guest posting is disabled by the host. Read-only announcements and messages.</p>'
    return ('<section id="bulletins"><h2>Local bulletin board</h2><p class="muted">Session-only, visible to every authenticated guest. '
            'Not an emergency dispatch service. Notices are not verified; do not post private information. Refresh to see updates.</p>'
            f'<div class="notice"><strong>Host notice</strong><p style="white-space:pre-wrap">{bulletin}</p></div>'
            f'<h3>Shared guest messages ({len(data["messages"])}/{MAX_MESSAGES})</h3><ul>{entries}</ul>{form}</section>')
