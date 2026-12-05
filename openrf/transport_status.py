"""Status and port ownership for independently optional managed transports.

Absent services own no OpenRF-managed port; this does not establish that the
hardware is free of external applications or independently running daemons.
"""


def transport_status(manager):
    if manager is None:
        return {'service_available': False, 'connected': False, 'enabled': False,
                'state': 'UNAVAILABLE', 'mode': 'unknown', 'port': None,
                'rnode_ports': [], 'sdk_available': False,
                'dependencies_available': False}
    return {**manager.status(), 'service_available': True}
