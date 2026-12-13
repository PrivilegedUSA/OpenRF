"""Exact and full-match pattern registry for incremental migration of the loopback API.

The HTTP handler owns security gates, decoding and exception translation. A
matched route is handled even if its response writer returns None. No path
normalization, automatic method fallback, or implicit public access.
"""
import re
from .request_errors import RequestValidationError
from dataclasses import dataclass
from types import MappingProxyType
from typing import Callable, Iterable, Mapping

DEFAULT_JSON_LIMIT = 16384
# Legacy and migrated JSON endpoints retain their original byte ceilings.
JSON_LIMITS: Mapping[str, int] = MappingProxyType({
    '/api/device/record-search': 4096,
    '/api/device/offline-speech': 520 * 1024,
    '/api/device/storage-cleanup': 4096,
    '/api/hardware/validation': 8192,
    '/api/hardware/vehicle-wireless/probe': 4096,
    '/api/hardware/vehicle-usb/probe': 4096,
    '/api/hardware/vehicle-usb/scan': 4096,
    '/api/hardware/vehicle-garage': 4096,
    '/api/animals/exchange': 12 * 1024 * 1024,
    '/api/animals/profiles': 8192,
    '/api/animals/history': 4096,
    '/api/animals/zones': 8192,
    '/api/animals/alerts': 4096,
    '/api/animals/configuration': 4096,
    '/api/animals/gateway': 8192,
    '/api/animals/direct-wifi': 16384,
    '/api/animals/cellular-relay': 16384,
    '/api/hardware/vehicle-history': 4096,
    '/api/hardware/vehicle-backup': 6 * 1024 * 1024,
    '/api/hardware/remote-layouts': 4096,
    '/api/hardware/remote-profiles': 4096,
    '/api/hardware/ir-remote': 4096,
    '/api/hardware/subghz-enrollment': 4096,
    '/api/hardware/garage-status': 4096,
    '/api/hardware/external-controller': 4096,
    '/api/hardware/smart-home': 4096,
    '/api/hardware/wireless-remote': 4096,
    '/api/hardware/power/preview': 16 * 1024,
    '/api/hardware/power/read': 4096,
    '/api/hardware/hazard/preview': 16 * 1024,
    '/api/hardware/hazard/read': 4096,
    '/api/hardware/thermal/preview': 64 * 1024,
    '/api/vault': 768 * 1024,
    '/api/maps/intelligence/elevation-points/import': 4 * 1024 * 1024,
    '/api/maps/intelligence/hiking-trails/import': 4 * 1024 * 1024,
    '/api/maps/intelligence/hospitals/import': 4 * 1024 * 1024,
    '/api/maps/intelligence/emergency-shelters/import': 4 * 1024 * 1024,
    '/api/maps/intelligence/road-closures/import': 4 * 1024 * 1024,
    '/api/maps/intelligence/water-sources/import': 4 * 1024 * 1024,
    '/api/maps/intelligence/public-lands/import': 4 * 1024 * 1024,
    '/api/maps/intelligence/campgrounds/import': 4 * 1024 * 1024,
    '/api/maps/intelligence/wildfires/import': 4 * 1024 * 1024,
    '/api/maps/intelligence/earthquakes/import': 4 * 1024 * 1024,
    '/api/maps/intelligence/floods/import': 4 * 1024 * 1024,
    '/api/maps/intelligence/evacuation/import': 4 * 1024 * 1024,
    '/api/maps/intelligence/repeaters/import': 2 * 1024 * 1024,
    '/api/journal/media': 6 * 1024 * 1024,
    '/api/journal/entries': 128 * 1024,
    '/api/journal/entries/update': 128 * 1024,
    '/api/emergency/backup/inspect': 25 * 1024 * 1024,
    '/api/radio/profiles/import': 300000,
    '/api/radio/ham-logbook': 128 * 1024,
    '/api/emergency/packs/install': 200000,
    '/api/emergency/library': 24576,
    '/api/radio/aprs/import': 200000,
    '/api/reticulum/send': 180000,
    '/api/reticulum/files/send': 2850000,
    '/api/weather/import/csv': 190000,
    '/api/weather/import/weewx': 190000,
    '/api/bluetooth/send': 2850000,
    '/api/cellular/coverage/downloads/trip-plan': 1500000,
    '/api/navigation/trails/import': 750000,
    '/api/emergency/survival-library/sharing/start': 512 * 1024,
    '/api/emergency/survival-library/portable/export': 512 * 1024,
    '/api/emergency/survival-library/portable/restore': 512 * 1024,
    '/api/emergency/survival-library/peer/export': 512 * 1024,
    '/api/emergency/survival-library/peer/compare': 512 * 1024,
    '/api/emergency/survival-library/migration/preview': 512 * 1024,
    '/api/emergency/survival-library/migration/start': 512 * 1024,
    '/api/emergency/survival-library/ai/history/save': 512 * 1024,
})

@dataclass(frozen=True)
class Route:
    method: str
    path: str
    handler: Callable[..., object]
    requires_object: bool = False
    pattern: bool = False
    stage: str = "normal"

class Router:
    def __init__(self, routes: Iterable[Route]) -> None:
        entries: dict[tuple[str, str], Route] = {}
        patterns: list[tuple[Route, re.Pattern[str]]] = []
        seen: set[tuple[str, str]] = set()
        for route in routes:
            if (route.method not in ('GET', 'POST', 'DELETE')
                    or not route.path.startswith('/api/')
                    or (not route.pattern and ('?' in route.path or '#' in route.path))
                    or route.stage not in ('normal', 'early')
                    or (route.stage == 'early' and (route.method != 'POST' or route.requires_object))):
                raise ValueError('Invalid API route')
            key = (route.method, route.path)
            if key in seen:
                raise ValueError(f'Duplicate route: {key}')
            seen.add(key)
            if route.pattern:
                patterns.append((route, re.compile(route.path)))
            else:
                entries[key] = route
        self.routes = MappingProxyType(entries)
        self.patterns = tuple(patterns)

    def resolve(self, method: str, path: str, stage: str = 'normal') -> tuple[Route | None, re.Match[str] | None]:
        route = self.routes.get((method, path))
        if route is not None and route.stage == stage:
            return route, None
        for candidate, expression in self.patterns:
            if candidate.method == method and candidate.stage == stage:
                match = expression.fullmatch(path)
                if match is not None:
                    return candidate, match
        return None, None

    def match(self, method: str, path: str, stage: str = 'normal') -> Route | None:
        return self.resolve(method, path, stage)[0]

    def dispatch(self, method: str, path: str, handler: object, body: object = None, *, stage: str = 'normal') -> bool:
        route, match = self.resolve(method, path, stage)
        if route is None:
            return False
        if route.requires_object and not isinstance(body, dict):
            raise RequestValidationError('Expected a JSON object')
        if route.pattern:
            route.handler(handler, body, match)
        else:
            route.handler(handler, body)
        return True

    @staticmethod
    def json_limit(path: str) -> int:
        return JSON_LIMITS.get(path, DEFAULT_JSON_LIMIT)
