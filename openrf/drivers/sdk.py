"""Experimental OpenRF expansion SDK v1: inert metadata and synthetic lifecycle.

This is not a sandbox for Python code. Only the reviewed built-in fixture is
executable; manifests never select modules, files, commands, or endpoints.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Literal

SDK_VERSION = 1
MAX_MANIFEST_BYTES = 4096
CAPABILITIES = frozenset({'synthetic_read', 'device_read', 'device_receive', 'device_control'})
FIXTURE_ID = 'openrf.synthetic_counter'


@dataclass(frozen=True, slots=True)
class DriverManifest:
    sdk_version: int
    driver_id: str
    title: str
    capabilities: tuple[str, ...]


def _unique_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate manifest field')
        result[key] = value
    return result


def parse_manifest(raw: bytes) -> DriverManifest:
    """Validate bounded, inert JSON; validation never approves execution."""
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_MANIFEST_BYTES:
        raise ValueError('Manifest must be 1–4096 bytes')
    try:
        data = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique_pairs)
    except (ValueError, RecursionError) as exc:
        raise ValueError('Invalid driver manifest JSON') from exc
    if type(data) is not dict or set(data) != {'sdk_version', 'driver_id', 'title', 'capabilities'}:
        raise ValueError('Unexpected manifest fields')
    if type(data['sdk_version']) is not int or data['sdk_version'] != SDK_VERSION:
        raise ValueError('Unsupported SDK version')
    driver_id = data['driver_id']
    if not isinstance(driver_id, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,31}\.[a-z][a-z0-9_]{0,31}', driver_id):
        raise ValueError('Invalid driver ID')
    title = data['title']
    if not isinstance(title, str) or not 1 <= len(title) <= 80 or not title.isprintable() or title != title.strip():
        raise ValueError('Invalid driver title')
    caps = data['capabilities']
    if (type(caps) is not list or not 1 <= len(caps) <= len(CAPABILITIES)
            or any(type(cap) is not str or cap not in CAPABILITIES for cap in caps)
            or len(set(caps)) != len(caps)):
        raise ValueError('Invalid capabilities')
    return DriverManifest(SDK_VERSION, driver_id, title, tuple(caps))


FIXTURE_MANIFEST = DriverManifest(SDK_VERSION, FIXTURE_ID, 'Synthetic counter (DEMO)', ('synthetic_read',))
State = Literal['disabled', 'active', 'closed']


def capability_state(manifest: DriverManifest) -> str:
    """A matching descriptor is eligible only for an explicitly enabled demo."""
    if (type(manifest) is DriverManifest and type(manifest.sdk_version) is int
            and manifest == FIXTURE_MANIFEST):
        return 'synthetic_opt_in_required'
    return 'not_allowlisted'


@dataclass(frozen=True, slots=True)
class SyntheticSample:
    driver_id: str
    sequence: int
    value: int
    unit: str = 'count'
    provenance: str = 'DEMO'
    hardware_verified: bool = False


class SyntheticSession:
    """Bounded, one-shot demo session; no I/O, threads, RF or persistence."""
    def __init__(self, manifest: DriverManifest, *, confirmed: bool = False):
        if capability_state(manifest) != 'synthetic_opt_in_required':
            raise PermissionError('Driver is not in the executable fixture allowlist')
        if confirmed is not True:
            raise PermissionError('Explicit synthetic session confirmation required')
        self._state: State = 'disabled'
        self._sequence = 0

    @property
    def state(self) -> State:
        return self._state

    def start(self) -> None:
        if self._state != 'disabled':
            raise RuntimeError('Session cannot be started again')
        self._state = 'active'

    def read(self) -> SyntheticSample:
        if self._state != 'active':
            raise RuntimeError('Session is not active')
        if self._sequence >= 16:
            self.close()
            raise RuntimeError('Synthetic sample limit reached')
        self._sequence += 1
        return SyntheticSample(FIXTURE_ID, self._sequence, self._sequence)

    def close(self) -> None:
        self._state = 'closed'

    def __enter__(self) -> SyntheticSession:
        self.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def sdk_inventory() -> dict:
    """Public-safe metadata projection, never creates a session."""
    return {'sdk_version': SDK_VERSION, 'state': 'synthetic_opt_in_required',
            'fixture_id': FIXTURE_ID, 'third_party_loading': False,
            'hardware_access': False, 'control_authorized': False}
