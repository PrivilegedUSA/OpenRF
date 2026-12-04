"""Shared ownership guard for on-demand and recorded USB weather queries."""

def safe_weather_serial_query(server, port, *, snapshot):
    """One USB weather transaction with all messaging port owners protected."""
    from .hardware import enumerate_serial_ports
    from .weather_serial import WeatherSerialError, query_weather_port
    with server.messaging_port_lock:
        if not server.serial_lock.acquire(blocking=False):
            raise WeatherSerialError('Another OpenRF USB sensor operation is in progress.', 'serial_busy')
        try:
            mesh = server.mesh_manager.status()
            core = server.meshcore_manager.status()
            reticulum = server.reticulum_manager.status()
            if mesh.get('port') == port and mesh.get('state', 'CONNECTED' if mesh.get('connected') else 'DISCONNECTED') != 'DISCONNECTED':
                raise WeatherSerialError('USB port is occupied by Meshtastic. Disconnect it first.', 'port_owned_by_meshtastic')
            if core.get('port') == port and core.get('state') != 'DISCONNECTED':
                raise WeatherSerialError('USB port is occupied by MeshCore. Disconnect it first.', 'port_owned_by_meshcore')
            if reticulum.get('enabled') and port in reticulum.get('rnode_ports', [reticulum.get('rnode_port')]):
                raise WeatherSerialError('USB port is occupied by a Reticulum RNode. Stop Reticulum first.', 'port_owned_by_reticulum')
            return query_weather_port(port, enumerate_serial_ports(), snapshot=snapshot)
        finally:
            server.serial_lock.release()
