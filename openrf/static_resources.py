"""Explicit shipped static-resource manifest; never discover files from requests.

The manifest is trusted application source, not a user-configurable directory list.
The manifest itself is not a public resource. No path component may be a symlink.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import stat
from types import MappingProxyType

_MIME = {'.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
         '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
         '.png': 'image/png', '.svg': 'image/svg+xml; charset=utf-8',
         '.webmanifest': 'application/manifest+json; charset=utf-8'}
_ALIASES = {'/': 'index.html', '/index.html': 'index.html',
            '/favicon.ico': 'assets/openrf-icon-32.png',
            '/manifest.webmanifest': 'manifest.webmanifest'}
_COMPONENT = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]*\Z')
_OVERRIDES = {'vendor/maplibre-gl.js': 'maplibre-gl-5.24.0.js',
              'vendor/maplibre-gl.css': 'maplibre-gl-5.24.0.css'}


@dataclass(frozen=True)
class StaticResource:
    file: str
    mime: str
    cache_control: str
    override: str | None = None


def _parts(file: str) -> list[str]:
    parts = file.split('/')
    if not all(_COMPONENT.fullmatch(part) for part in parts):
        raise ValueError('Invalid static resource path')
    return parts


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate static resource URL')
        result[key] = value
    return result


def load_manifest(raw: str) -> MappingProxyType[str, StaticResource]:
    entries: object = json.loads(raw, object_pairs_hook=_unique)
    if not isinstance(entries, dict) or not entries:
        raise ValueError('Invalid static resource manifest')
    resources: dict[str, StaticResource] = {}
    for url, file in entries.items():
        if not isinstance(url, str) or not isinstance(file, str):
            raise ValueError('Invalid static resource file')
        parts = _parts(file)
        suffix = Path(file).suffix
        if (suffix not in _MIME or (url in _ALIASES and file != _ALIASES[url])
                or (url not in _ALIASES and (url != '/static/' + file or suffix in ('.html', '.webmanifest')))
                or (len(parts) > 1 and parts[0] not in ('assets', 'vendor'))):
            raise ValueError('Invalid static resource registration')
        override = _OVERRIDES.get(file)
        cache = 'private, max-age=86400' if suffix in ('.png', '.svg') or override else 'no-store'
        resources[url] = StaticResource(file, _MIME[suffix], cache, override)
    if any(alias not in resources for alias in _ALIASES):
        raise ValueError('Missing static resource alias')
    return MappingProxyType(resources)


def read_resource(root: Path, file: str) -> bytes:
    """Open relative to pinned directories, rejecting symlinks and special files."""
    parts = _parts(file)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory = os.open(root, flags)
    try:
        for part in parts[:-1]:
            child = os.open(part, flags, dir_fd=directory)
            os.close(directory)
            directory = child
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise OSError('Static resource is not a regular file')
            with os.fdopen(fd, 'rb', closefd=False) as stream:
                return stream.read()
        finally:
            os.close(fd)
    finally:
        os.close(directory)


STATIC_RESOURCES = load_manifest((Path(__file__).parent / 'static' / 'resource-manifest.json').read_text('utf-8'))
