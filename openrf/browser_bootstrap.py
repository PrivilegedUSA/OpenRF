"""Explicit local OS-owner bootstrap and bounded, restart-persistent login throttling."""
from __future__ import annotations

import hmac
import json
import math
import secrets
import time
from pathlib import Path

from .browser_policy import _load_private_record
from .local_auth import publish_token

LANES = ('password', 'pin', 'restricted')
LIMIT = 5
COOLDOWN = 300


class LoginThrottle:
    """Caller holds the server credential lock. Reserve an attempt before hashing.

    Wall-clock deadlines survive ordinary restarts; a privileged OS clock change or
    filesystem rollback is outside this boundary. Never store submitted credentials.
    """
    def __init__(self, path: Path):
        self.path = path
        self.state = {lane: [0, 0] for lane in LANES}
        raw = _load_private_record(path, None, max_bytes=2048)
        if raw is not None:
            record = json.loads(raw)
            if not isinstance(record, dict) or set(record) != {'version', 'lanes'} or type(record['version']) is not int or record['version'] != 1:
                raise ValueError('Invalid login throttle; explicit owner recovery required')
            lanes = record['lanes']
            if not isinstance(lanes, dict) or set(lanes) != set(LANES):
                raise ValueError('Invalid login throttle lanes')
            for lane, entry in lanes.items():
                if (not isinstance(entry, list) or len(entry) != 2 or type(entry[0]) is not int
                        or not 0 <= entry[0] < LIMIT or type(entry[1]) not in (int, float)
                        or not math.isfinite(entry[1]) or entry[1] < 0 or (entry[1] and entry[0])):
                    raise ValueError('Invalid login throttle entry')
            self.state = lanes

    def _save(self, state):
        publish_token(self.path, json.dumps({'version': 1, 'lanes': state}, separators=(',', ':'), allow_nan=False), durable=True)
        self.state = state

    def run(self, lane, verify):
        count, until = self.state[lane]
        now = time.time()
        if until > now:
            return None
        previous_count = 0 if until else count
        count = previous_count + 1
        updated = dict(self.state)
        updated[lane] = [0, now + COOLDOWN] if count == LIMIT else [count, 0]
        self._save(updated)  # Crash during verification consumes an attempt.
        result = verify()
        if result:
            updated = dict(self.state)
            # A known restricted account must not reset guesses against other accounts.
            updated[lane] = [previous_count if lane == 'restricted' else 0, 0]
            self._save(updated)
        return result

    @classmethod
    def recover(cls, path):
        # Explicit stopped-server OS-owner recovery, including malformed records.
        publish_token(path, json.dumps({'version': 1, 'lanes': {lane: [0, 0] for lane in LANES}}, separators=(',', ':')), durable=True)
        return cls(path)


class SetupGrant:
    """One process, one explicit setup grant; no credential in URL or persistent state."""
    def __init__(self):
        self.code = secrets.token_hex(16)
        self.expires = time.monotonic() + 900
        self.failures = 0

    def permits(self, code):
        if self.code is None or time.monotonic() >= self.expires or self.failures >= LIMIT:
            return False
        if not hmac.compare_digest(code.encode('utf-8'), self.code.encode('ascii')):
            self.failures += 1
            return False
        return True

    def consume(self):
        self.code = None
