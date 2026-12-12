"""Versioned, metadata-only contract for expansion drivers.

The registry is an allowlist of built-in descriptors, not a plugin loader.
Consumers must use the owning module's existing authorization and lifecycle;
no descriptor confers permission to open, read or control a device.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .sdk import sdk_inventory

Prerequisite = Literal['serial', 'rtl_433', 'manual_gateway', 'future']
Operation = Literal['explicit_read', 'explicit_receive', 'explicit_control', 'planned_read', 'planned_control']


@dataclass(frozen=True, slots=True)
class ExpansionDriver:
    key: str
    title: str
    category: str
    operation: Operation
    prerequisite: Prerequisite
    adapter_module: str | None
    requirements: str


DRIVERS: tuple[ExpansionDriver, ...] = (
    ExpansionDriver('weather_serial', 'USB weather bridge', 'environment', 'explicit_read', 'serial',
                    'openrf.weather_serial', 'Compatible OpenRF Weather Serial v1 firmware and an explicitly selected authorized port.'),
    ExpansionDriver('weather_rtl433', 'Wireless weather receiver', 'environment', 'explicit_receive', 'rtl_433',
                    'openrf.weather_rtl433', 'Compatible authorized SDR and weather sensor; optional weather receiver service enabled.'),
    ExpansionDriver('weather_ecowitt', 'Ecowitt local weather gateway', 'environment', 'explicit_read', 'manual_gateway',
                    'openrf.weather_ecowitt', 'Compatible gateway and operator-selected private LAN IPv4 address.'),
    ExpansionDriver('environment_extra', 'Air-quality weather bridge', 'environment', 'explicit_read', 'serial',
                    'openrf.weather_serial', 'Compatible Weather Serial v1 bridge reporting PM2.5, PM10 or measured CO2; sensor hardware and calibration unverified.'),
    ExpansionDriver('thermal', 'Thermal and infrared imaging', 'optical', 'explicit_read', 'serial',
                    'openrf.thermal_serial', 'Compatible OpenRF Thermal Serial v1 bridge reporting Celsius frames; firmware, sensor and calibration unverified.'),
    ExpansionDriver('lightning', 'Lightning detection', 'environment', 'explicit_read', 'serial',
                    'openrf.hazard_serial', 'Compatible Hazard Serial v1 bridge; reported events only, not a storm warning.'),
    ExpansionDriver('radiation', 'Radiation monitoring', 'environment', 'explicit_read', 'serial',
                    'openrf.hazard_serial', 'Compatible Hazard Serial v1 bridge; detector and calibration unverified, not a safety assessment.'),
    ExpansionDriver('precision_power', 'Precision battery, power and solar', 'power', 'explicit_read', 'serial',
                    'openrf.power_serial', 'Compatible Power Serial v1 read-only bridge; USB/solar/power output telemetry only; hardware and calibration unverified.'),
    ExpansionDriver('ir_remote', 'Infrared remote', 'remote', 'explicit_control', 'serial',
                    'openrf.ir_remote', 'Experimental NEC consumer IR bridge; explicit learning and per-send consent; firmware and hardware unverified.'),
    ExpansionDriver('subghz_remote', 'Authorized sub-GHz remote', 'remote', 'explicit_read', 'serial',
                    'openrf.subghz_pairing', 'Read-only manufacturer enrollment receipt; compatible controller firmware pending; no RF control or capture.'),
    ExpansionDriver('garage_gate', 'Garage and gate controller', 'remote', 'explicit_read', 'serial',
                    'openrf.garage_gate', 'Read-only candidate status controller; motion, pairing and physical safety validation pending.'),
    ExpansionDriver('local_wireless_control', 'Local wireless device control', 'remote', 'explicit_control', 'serial',
                    'openrf.wireless_remote', 'Candidate authorized lamp bridge; authenticated native Wi-Fi/BLE firmware and validation pending.'),
    ExpansionDriver('smart_home', 'Smart home integration', 'remote', 'explicit_control', 'serial',
                    'openrf.smart_home', 'Candidate configured Zigbee/Z-Wave/Matter/Home Assistant lamp bridge; native adapters and hardware unverified.'),
    ExpansionDriver('external_controller', 'External wired or wireless controller', 'remote', 'explicit_control', 'serial',
                    'openrf.external_controller', 'Candidate HMAC-authenticated USB indicator bridge; ESP32/LoRa/wired downstream firmware and physical validation pending.'),
)


def _prerequisite(driver: ExpansionDriver, hardware: dict) -> tuple[str, str]:
    if driver.prerequisite == 'future':
        return 'not_implemented', 'No Phase 12 adapter is implemented for this capability.'
    if driver.prerequisite == 'manual_gateway':
        return 'manual_setup_required', 'No gateway discovery or network request performed.'
    if driver.prerequisite == 'rtl_433':
        tools = hardware.get('command_availability') or {}
        available = tools.get('rtl_433')
        if available is True:
            return 'tool_visible_unverified', 'rtl_433 executable visible; receiver, service and sensor operation unverified.'
        if available is False:
            return 'missing_prerequisites', 'rtl_433 executable not found in the local inventory.'
        return 'inventory_unknown', 'Executable availability not reported.'
    ports = hardware.get('serial_ports')
    if not isinstance(ports, list):
        return 'inventory_unknown', 'Serial inventory not reported.'
    visible = {p for p in ports if isinstance(p, str) and p}
    if not visible:
        return 'missing_prerequisites', 'No Linux USB serial candidate reported.'
    details = hardware.get('serial_port_details') or []
    access = {row.get('port'): row.get('access') for row in details
              if isinstance(row, dict) and isinstance(row.get('port'), str)}
    if all(access.get(port) == 'permission_denied' for port in visible):
        return 'permission_denied', 'All visible serial candidates have reported access denial.'
    return 'candidate_visible_unverified', 'Serial endpoints visible; compatible sensor firmware and access unverified.'


def expansion_report(hardware: dict) -> dict:
    """Project an existing inventory; no I/O, dynamic imports or device actions."""
    entries = []
    for driver in DRIVERS:
        state, evidence = _prerequisite(driver, hardware)
        entries.append(dict(key=driver.key, title=driver.title, category=driver.category,
                            operation=driver.operation, adapter_module=driver.adapter_module,
                            implemented=driver.adapter_module is not None, state=state,
                            evidence=evidence, requirements=driver.requirements,
                            hardware_verified=False, control_authorized=False))
    return dict(schema_version=1, kind='OPENRF_EXPANSION_DRIVER_INVENTORY',
                inventory_collected_utc=hardware.get('inventory_collected_utc'),
                metadata_only=True, hardware_probed=False, control_authorized=False,
                entries=entries, sdk=sdk_inventory())
