"""Startup-only optional service registry; no dynamic plugin execution.

An initialized service is not evidence of installed hardware or a native daemon.
Expected environmental failures are isolated; programming errors still fail startup.
"""
import logging
import os
import sqlite3

DISABLEABLE = frozenset({'mesh_history', 'survival_migration', 'survival_catalog',
                         'survival_downloads', 'survival_education',
                         'public_mesh', 'public_meshtastic', 'public_reticulum',
                         'cellular_catalog', 'coverage_transfers',
                         'sdr_captures', 'weather_receiver', 'radio_receiver', 'ham_scan',
                         'ham_aprs', 'ham_audio', 'ham_live', 'bluetooth_file_manager',
                         'surveillance_store', 'topo_jobs', 'trip_map_jobs',
                         'camera_import_manager', 'national_alpr_manager', 'national_traffic_manager',
                         'mesh_manager', 'meshcore_manager', 'reticulum_manager'})
EXPECTED_FAILURES = (OSError, ValueError, sqlite3.Error, ImportError)


def disabled_features(value=None):
    if value is None:
        value = os.environ.get('OPENRF_DISABLED_FEATURES', '')
    names = frozenset(part.strip() for part in value.split(',') if part.strip())
    if names - DISABLEABLE:
        raise ValueError('Unknown optional feature in OPENRF_DISABLED_FEATURES')
    return names


class OptionalFeatures:
    def __init__(self, server, disabled):
        self.server = server
        self.disabled = frozenset(disabled)
        self._states = {}
        self._owners = {}
        self._sealed = False

    def initialize(self, name, factory, *, dependencies=(), attributes=None,
                   expected=EXPECTED_FAILURES):
        if self._sealed:
            raise RuntimeError('Optional feature registry is sealed')
        if name in self._states or any(dep not in self._states for dep in dependencies):
            raise RuntimeError('Invalid optional feature registration order')
        attrs = (name,) if attributes is None else tuple(attributes)
        # Validate the entire ownership claim before assigning any attribute.
        if (not attrs or len(set(attrs)) != len(attrs) or any(
                not isinstance(attr, str) or not attr.isidentifier()
                or attr in self._owners or hasattr(self.server, attr) for attr in attrs)):
            raise RuntimeError('Invalid or conflicting optional feature ownership')
        for attr in attrs:
            self._owners[attr] = name
            setattr(self.server, attr, None)
        blocked = [dep for dep in dependencies if self._states[dep]['state'] != 'initialized']
        state = {'state': 'initialized', 'dependencies': list(dependencies)}
        if name in self.disabled:
            state['state'] = 'disabled'
        elif blocked:
            state.update(state='dependency_unavailable', blocked_by=blocked)
        else:
            try:
                result = factory()
            except expected as exc:
                state['state'] = 'unavailable'
                # No exception messages, paths, credentials or user data.
                logging.warning('Optional feature %s unavailable (%s)', name, type(exc).__name__)
            else:
                values = (result,) if len(attrs) == 1 else tuple(result)
                if len(values) != len(attrs) or any(value is None for value in values):
                    raise RuntimeError('Invalid optional feature factory result')
                for attr, value in zip(attrs, values):
                    setattr(self.server, attr, value)
        self._states[name] = state

    def seal(self):
        """Validate the startup allowlist and freeze registration before serving HTTP."""
        if (DISABLEABLE | self.disabled) - self._states.keys():
            raise RuntimeError('Optional feature allowlist contains unregistered services')
        self._sealed = True

    def snapshot(self):
        # Immutable after startup; return fresh containers for callers.
        from copy import deepcopy
        return deepcopy(self._states)


def service_running(manager):
    """An absent startup service has no managed running operation.

    Do not use this as a hardware readiness check. Call under the existing
    receiver arbitration lock when deciding whether to start an operation.
    """
    return manager is not None and manager.status()['running']
