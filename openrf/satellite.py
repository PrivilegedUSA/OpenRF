"""Phase 10A: offline capability contract and passive USB serial inventory.

No provider client, serial open, decoder invocation, or transmission path exists here.
"""
from datetime import datetime, timezone
from pathlib import Path
from shutil import which

from .hardware import is_wsl, serial_port_diagnostics

# Stable identifiers for later adapters; these describe planned integrations,
# not the availability of other independent radio features in OpenRF.
CAPABILITIES = (
    ('orbital_prediction', 'Satellite tracking and passes', 'local_compute',
     'Validated orbital elements, epoch, observer coordinates and propagation engine'),
    ('satellite_receive', 'Satellite telemetry reception', 'receive_only',
     'Compatible receiver, antenna, frequency coverage and validated decoder'),
    ('digital_receive', 'Digital radio reception', 'receive_only',
     'Compatible receiver and protocol-specific lawful decoder'),
    ('satellite_text', 'Two-way satellite text messaging', 'service_transmit',
     'Offline SBD text codec preview; real modem, active service and explicit cost authorization still required'),
    ('satellite_checkin', 'Satellite GPS check-ins', 'service_transmit',
     'Local check-in preview from manual coordinates or fresh local gpsd fix; actual transport and recipient authorization required'),
    ('satellite_gateway', 'Satellite-to-mesh / Pocket gateway', 'service_transmit',
     'Local operator-reviewed LXMF text handoff; trusted pairing, live transport and explicit forwarding policy still required'),
)


def readiness_report(root: Path = Path('/dev')) -> dict:
    """Inspect only OS metadata, never identify a modem from a generic tty."""
    from .satellite_orbit import available
    orbital_state = 'local_compute_available' if available() else 'optional_dependency_missing'
    ports = []
    for item in serial_port_diagnostics(root):
        # The existing bounded inventory may contain regular files or vanished
        # entries. Distinguish them from actual character device candidates.
        device_type = item['device_type']
        access = item['access']
        if device_type == 'character_device':
            state = ('visible_unverified' if access == 'permission_ok_unverified'
                     else 'permission_denied')
        elif device_type == 'other':
            state = 'not_character_device'
        else:
            state = 'metadata_unavailable'
        ports.append({'port': item['port'], 'state': state,
                      'identity_verified': False})
    return {
        'schema_version': 1,
        'kind': 'SATELLITE_PASSIVE_READINESS',
        'inspected_at_utc': datetime.now(timezone.utc).isoformat(),
        'environment': 'wsl' if is_wsl() else 'linux',
        'read_only': True,
        'performs_transmission': False,
        'opens_serial_ports': False,
        'contacts_provider': False,
        'service_status': 'not_configured',
        'monitored_sos_supported': False,
        'serial_endpoints': ports,
        'rtl_433_on_path': which('rtl_433') is not None,
        'capabilities': [dict(id=key, label=label, transport=transport,
                              state=(orbital_state if key == 'orbital_prediction' else
                                     'historical_import_available' if key == 'digital_receive' else
                                     'test_codec_available' if key == 'satellite_text' else
                                     'local_preview_available' if key == 'satellite_checkin' else
                                     'local_handoff_available' if key == 'satellite_gateway' else 'not_implemented'), prerequisites=needs)
                         for key, label, transport, needs in CAPABILITIES],
    }
