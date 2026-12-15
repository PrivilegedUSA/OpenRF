"""Stable reference digest of the authorized shared-route record.

The digest binds the exact server record, not a claim of route accuracy.
Native clients can compare opaque revisions from the two server responses.
"""
from hashlib import sha256
import json


def route_revision(route):
    canonical = json.dumps(route, sort_keys=True, ensure_ascii=True,
                           separators=(',', ':'), allow_nan=False)
    return sha256(canonical.encode('ascii')).hexdigest()
