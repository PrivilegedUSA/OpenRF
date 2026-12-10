"""Shared ownership guard for on-demand and recorded USB weather queries."""

from .transport_status import transport_status

def safe_weather_serial_query(server, port, *, snapshot):
    """One USB weather transaction with all messaging port owners protected."""
    from .weather_serial import query_weather_port
    return safe_serial_query(server, port, lambda ports: query_weather_port(port, ports, snapshot=snapshot))


def safe_serial_query(server, port, query):
    """Shared messaging ownership and serial mutex for explicit USB queries."""
    from .hardware import enumerate_serial_ports
    from .weather_serial import WeatherSerialError
    with server.messaging_port_lock:
        if not server.serial_lock.acquire(blocking=False):
            raise WeatherSerialError('Another OpenRF USB sensor operation is in progress.', 'serial_busy')
        try:
            mesh = transport_status(server.mesh_manager)
            core = transport_status(server.meshcore_manager)
            reticulum = transport_status(server.reticulum_manager)
            if mesh.get('port') == port and mesh.get('state', 'CONNECTED' if mesh.get('connected') else 'DISCONNECTED') != 'DISCONNECTED':
                raise WeatherSerialError('USB port is occupied by Meshtastic. Disconnect it first.', 'port_owned_by_meshtastic')
            if core.get('port') == port and core.get('state') != 'DISCONNECTED':
                raise WeatherSerialError('USB port is occupied by MeshCore. Disconnect it first.', 'port_owned_by_meshcore')
            if reticulum.get('enabled') and port in reticulum.get('rnode_ports', [reticulum.get('rnode_port')]):
                raise WeatherSerialError('USB port is occupied by a Reticulum RNode. Stop Reticulum first.', 'port_owned_by_reticulum')
            return query(enumerate_serial_ports())
        finally:
            server.serial_lock.release()
