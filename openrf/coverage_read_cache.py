"""Disposable read-side coverage indexes; never modify a source pack or marker."""
from functools import lru_cache
from pathlib import Path
import threading
import time
import sqlite3

from .fcc_coverage import open_pack, pack_metadata


def fingerprint(path):
    st = path.stat()
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def inventory_stamp(folder):
    """Include activation changes and legacy originals, not compiler staging files."""
    files = list(folder.glob('fcc-*.sqlite3'))
    compact = folder / 'compact-v2'
    files += list(compact.glob('fcc-*-shared.active'))
    files += list(compact.glob('fcc-*-shared.sqlite3'))
    result = []
    for path in sorted(files):
        try:
            result.append((str(path), fingerprint(path)))
        except FileNotFoundError:
            # An atomic install/removal may race with enumeration.
            result.append((str(path), None))
    return tuple(result)


class PackMetadataCache:
    def __init__(self):
        self.lock = threading.Lock()
        self.key = None
        self.value = None
        self.checked = 0

    def get(self, folder, force=False):
        folder = Path(folder)
        with self.lock:
            key = inventory_stamp(folder)
            if not force and self.value is not None and self.key == key and time.monotonic()-self.checked < 30:
                return self.value
            value = pack_metadata(folder)
            # Do not cache a snapshot if a compiler/installer changed the inventory.
            if key == inventory_stamp(folder):
                self.key, self.value = key, value
                self.checked = time.monotonic()
            else:
                self.key = self.value = None
            return value


@lru_cache(maxsize=64)
def state_hint(state):
    from .coverage_trip import boundaries
    boxes = [box for _, box in boundaries().get(state, [])]
    if not boxes:
        return (-180, -90, 180, 90)
    # Extra padding accommodates source H3 cells and generalized shorelines.
    # The exact SQL containment check below, not this margin, makes pruning safe.
    margin = 0.25
    return (max(-180, min(b[0] for b in boxes)-margin), max(-90, min(b[1] for b in boxes)-margin),
            min(180, max(b[2] for b in boxes)+margin), min(90, max(b[3] for b in boxes)+margin))


@lru_cache(maxsize=256)
def verified_extent(path, stamp, state):
    """Use a state envelope ONLY after indexed probes prove it contains every
    source R-tree entry. An unexpected/out-of-state shape disables pruning.
    No full scan or geometry decode is necessary to establish containment.
    """
    hint = state_hint(state)
    w, s, e, n = hint
    with open_pack(path) as db:
        for column, op, value in (('west', '<', w), ('south', '<', s),
                                  ('east', '>', e), ('north', '>', n)):
            if db.execute(f'SELECT 1 FROM spatial WHERE {column}{op}? LIMIT 1', (value,)).fetchone():
                return (-180, -90, 180, 90)
    return hint


def intersects(extent, bounds):
    w, s, e, n = extent
    bw, bs, be, bn = bounds
    return s <= bn and n >= bs and ((w <= be and e >= bw) if bw <= be else (e >= bw or w <= be))


def may_intersect(path, state, bounds):
    # Unavailable hints or a racing replacement must never hide coverage.
    try:
        # A hint overlap never excludes anything, so there is no need to open
        # every pack to verify envelopes for a whole-country viewport.
        if intersects(state_hint(state), bounds):
            return True
        path = Path(path).resolve()
        stamp = fingerprint(path)
        extent = verified_extent(path, stamp, state)
        if fingerprint(path) != stamp:
            return True
    except (OSError, ValueError, KeyError, sqlite3.Error):
        return True
    return intersects(extent, bounds)
