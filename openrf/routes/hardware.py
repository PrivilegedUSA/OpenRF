"""Private API domain routes. Dependencies are imported from their owning modules.
Only the HTTP entrypoints dispatch these handlers after request security gates.
"""
from ..request_errors import RequestValidationError
from ..router import Route

def inventory(self, body):
    from ..hardware import status_report
    return self._json(200, status_report())


def manager(self, body):
    from ..hardware_manager import manager_report
    from ..hardware import status_report
    return self._json(200, manager_report(status_report(),
                                           last_probe=self.server.serial_last_probe))


def halow_status(self, body):
    from ..wifi_halow import status_report as halow_status_report
    return self._json(200, halow_status_report())


def network_readiness(self, body):
    from ..field_network import readiness_report as field_network_readiness_report
    from urllib.parse import urlparse
    if urlparse(self.path).query:
        return self._error(400, 'Field network inspection accepts no query parameters')
    return self._json(200, field_network_readiness_report())


def wifi_status_route(self, body):
    from urllib.parse import urlparse
    from ..wifi_connect import wifi_status
    if urlparse(self.path).query:
        return self._error(400, 'Wi-Fi status accepts no query parameters')
    return self._json(200, wifi_status())


def halow_diagnostics(self, body):
    from ..halow_diagnostics import HaLowDiagnosticError
    from ..halow_diagnostics import diagnostic_report as halow_diagnostic_report
    from urllib.parse import parse_qs
    from urllib.parse import urlparse
    query = parse_qs(urlparse(self.path).query, keep_blank_values=True)
    if (set(query) != {'interface'} or len(query['interface']) != 1 or
            not query['interface'][0]):
        return self._error(400, 'Choose exactly one candidate HaLow interface')
    try:
        return self._json(200, halow_diagnostic_report(query['interface'][0]))
    except HaLowDiagnosticError as exc:
        return self._error(exc.status, str(exc))


def readiness(self, body):
    from ..readiness import readiness_report
    from ..hardware import status_report
    return self._json(200, readiness_report(status_report(),
        last_probe=self.server.serial_last_probe,
        last_wifi_scan=self.server.scan_receipts.summary()))


def sensors(self, body):
    from ..sensor_connections import connections
    from ..hardware import status_report
    hardware = status_report()
    return self._json(200, {'schema_version': 2, 'sensors': connections(hardware),
                           'wifi_last_scan': self.server.scan_receipts.summary(),
                           'ble_last_scan': self.server.ble_receipts.summary(),
                           'serial_transport': {'protocol': 'openrf.serial.v1',
                             'ports': hardware['serial_ports'], 'port_details': hardware['serial_port_details'],
                             'last_probe': self.server.serial_last_probe,
                             'mode': 'user-triggered probe and snapshot only; no background acquisition'}})


def diagnostics(self, body):
    from ..hardware import serial_port_diagnostics
    from ..hardware import status_report
    hardware = status_report()
    return self._json(200, {
        'collected_at_utc': hardware['inventory_collected_utc'],
        'wifi': {'prerequisites': hardware['wifi_one_shot'],
                 'last_retrieval': self.server.scan_receipts.summary(),
                 'explanation': 'One-shot NetworkManager retrieval, possibly cached; never equivalent to passive packet capture'},
        'ble': {'prerequisites': hardware.get('bluetooth_readiness'), 'last_retrieval': self.server.ble_receipts.summary(),
                'explanation': 'Opt-in BlueZ LE-only scan; no pairing, device connection, background monitoring or implied stable IDs.'},
        'receiver_status': 'Bounded user-started rtl_power SDR sweep is available when installed with compatible Linux-visible receiver; continuous SDR/cellular capture is unavailable. BLE and USB Serial v1 remain opt-in.',
        'serial_transport': {'protocol': 'openrf.serial.v1', 'ports': hardware['serial_ports'],
           'port_details': hardware['serial_port_details'], 'last_probe': self.server.serial_last_probe, 'port_diagnostics': serial_port_diagnostics()},
        'hardware_is_measurement': False,
    })


def weather_serial_ports(self, body):
    from ..hardware import enumerate_serial_ports
    from ..hardware import serial_port_diagnostics
    from urllib.parse import urlparse
    if urlparse(self.path).query:
        return self._error(400, 'Weather serial inventory takes no query parameters.')
    return self._json(200, {'ports': enumerate_serial_ports(),
                            'diagnostics': serial_port_diagnostics(),
                            'last_snapshot': self.server.weather_serial_receipts.summary(),
                            'protocol': 'openrf.weather.serial.v1',
                            'automatic_connection': False,
                            'note': 'Visible ports are unverified; this read-only listing never opens a device.'})


def weather_serial(self, body):
    from urllib.parse import urlparse
    from ..weather_serial import WeatherSerialError
    from ..serial_access import safe_weather_serial_query
    path = urlparse(self.path).path
    if not isinstance(body, dict) or set(body) != {'port'} or not isinstance(body.get('port'), str):
        return self._error(400, 'Choose exactly one Linux USB serial port.')
    port = body['port']
    try:
        reply = safe_weather_serial_query(self.server, port, snapshot=path.endswith('/read'))
        if path.endswith('/read'):
            return self._json(200, {'capture': self.server.weather_serial_receipts.remember(reply)})
        return self._json(200, {'probe': reply})
    except WeatherSerialError as exc:
        return self._error(exc.status, str(exc), exc.code)


def weather_save(self, body):
    from ..weather_serial import WeatherSerialError
    try:
        return self._json(201, {'reading': self.server.weather_serial_receipts.save(body, self.server.weather_store)})
    except WeatherSerialError as exc:
        return self._error(exc.status, str(exc), exc.code)


def wifi_connection(self, body):
    from urllib.parse import urlparse
    from ..wifi_connect import WifiConnectionError
    from ..wifi_connect import connect_wifi
    from ..wifi_connect import list_wifi
    path = urlparse(self.path).path
    if self.headers.get('X-OpenRF-Wifi-Consent') != ('scan' if path.endswith('/scan') else 'connect'):
        return self._error(403, 'Wi-Fi operations require an explicit local UI action')
    if not self.server.wifi_connection_lock.acquire(blocking=False):
        return self._error(409, 'Another Wi-Fi operation is in progress')
    try:
        if path.endswith('/scan'):
            if body:
                return self._error(400, 'Wi-Fi scan accepts no extra options')
            try:
                return self._json(200, list_wifi())
            except WifiConnectionError as exc:
                return self._error(exc.status, str(exc), exc.code)
        if set(body) != {'ssid', 'password', 'confirm'}:
            return self._error(400, 'Choose a network, enter a password if required, and confirm')
        try:
            return self._json(200, connect_wifi(body['ssid'], body['password'], body['confirm']))
        except WifiConnectionError as exc:
            return self._error(exc.status, str(exc), exc.code)
    finally:
        self.server.wifi_connection_lock.release()


def serial_sensor(self, body):
    from urllib.parse import urlparse
    from ..drivers.serial_openrf import SerialSensorError
    from ..sensor_connections import browser_location_details
    from ..hardware import enumerate_serial_ports
    from ..drivers.serial_openrf import query_port
    import time
    path = urlparse(self.path).path
    # Serialize the physical exchange, but RELEASE the mutex before
    # writing HTTP response bytes. Clients can issue the next request
    # immediately upon receiving a response (probe -> snapshot).
    allowed = {'port'} if path.endswith('/probe') else {'port', 'survey_location', 'session_id'}
    if set(body) - allowed:
        raise RequestValidationError('Unexpected fields: measured data cannot be submitted by the browser.')
    if not self.server.serial_lock.acquire(blocking=False):
        return self._error(409, 'Another USB serial request is in progress.')
    try:
        port = body.get('port')
        current_ports = enumerate_serial_ports()
        if port not in current_ports or not isinstance(port, str):
            reply_status, reply = 409, {'error': 'Selected USB serial port is unavailable; refresh hardware inventory.'}
        else:
            try:
                result = query_port(port, current_ports, snapshot=path.endswith('/snapshot'))
            except SerialSensorError as exc:
                self.server.serial_last_probe = {'port': port, 'status': 'failed',
                    'detail': str(exc), 'error_code': exc.code,
                    'at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
                reply_status, reply = 409, {'error': str(exc), 'error_code': exc.code}
            else:
                self.server.serial_last_probe = {'port': port, 'status': 'responding',
                    'hardware_id': result['hardware_id'], 'firmware_version': result.get('firmware_version'),
                    'at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                    'identity_verified': False}
                if path.endswith('/probe'):
                    reply_status, reply = 200, result
                else:
                    details = browser_location_details(body.get('survey_location'))
                    session_id = body.get('session_id')
                    reply_status, reply = 201, {'capture': self.repo.store_serial_capture(result, session_id, details),
                                                'snapshot': result}
    finally:
        self.server.serial_lock.release()
    return self._json(reply_status, reply)


def ble_scan(self, body):
    from ..drivers.ble_bluez import BleScanUnavailable
    from ..drivers.ble_bluez import scan_once as ble_scan_once
    import time
    if body:
        raise RequestValidationError('BLE scan request takes no client-provided RF data')
    if not self.server.ble_scan_lock.acquire(blocking=False):
        return self._error(409, 'Another BLE scan is already in progress.', 'scan_busy')
    try:
        now = time.monotonic()
        if now - self.server.ble_scan_last < 15:
            return self._error(429, 'Wait 15 seconds before another BLE scan.', 'scan_rate_limited')
        self.server.ble_scan_last = now
        try:
            reply = self.server.ble_receipts.remember(ble_scan_once())
            status_code = 200
        except BleScanUnavailable as exc:
            reply = {'error': str(exc), 'error_code': exc.code}
            status_code = 409
    finally:
        self.server.ble_scan_lock.release()
    return self._json(status_code, reply)


def ble_save(self, body):
    from ..sensor_connections import verified_ble_observation
    if set(body) - {'scan_id', 'address', 'survey_location', 'session_id'}:
        raise RequestValidationError('Unexpected BLE fields. The browser cannot submit measured RF data.')
    def save_ble(scan, device):
        data, timestamp = verified_ble_observation(scan, device,
            body.get('survey_location'), body.get('session_id'))
        return self.repo.add_observation(data, observed_at_utc=timestamp)
    return self._json(201, self.server.ble_receipts.take(body.get('scan_id'), body.get('address'), save_ble))


def wifi_scan(self, body):
    from ..drivers.wifi_nmcli import WifiScanUnavailable
    from ..drivers.wifi_nmcli import scan_once
    import time
    # Explicit foreground scan only. No background process or sensor data storage.
    if not self.server.wifi_scan_lock.acquire(blocking=False):
        return self._error(409, 'A Wi-Fi scan is already in progress.')
    try:
        now = time.monotonic()
        if now - self.server.wifi_scan_last < 15:
            return self._error(429, 'Wait at least 15 seconds before requesting another scan.')
        self.server.wifi_scan_last = now
        try:
            return self._json(200, self.server.scan_receipts.remember(scan_once()))
        except WifiScanUnavailable as exc:
            return self._error(409, str(exc), error_code=exc.code)
    finally:
        self.server.wifi_scan_lock.release()


def wifi_save_scan(self, body):
    from ..sensor_connections import browser_location_details
    from ..sensor_connections import verified_wifi_observation
    # Only server-retrieved network records are accepted; browser does
    # not supply signal values, device identifiers, or capture timestamps.
    def save_capture(scan, rows):
        details = browser_location_details(body.get('survey_location'))
        checked = [verified_wifi_observation(scan, row,
                   body.get('survey_location'), body.get('session_id')) for row in rows]
        return self.repo.store_wifi_capture(scan, checked, body.get('session_id'), details)
    return self._json(201, self.server.scan_receipts.take_all(body.get('scan_id'), save_capture))


def wifi_save(self, body):
    from ..sensor_connections import verified_wifi_observation
    # The client supplies only a reference to a server-observed AP;
    # it cannot submit arbitrary measurements or SENSOR provenance.
    def save(scan, network):
        data, observed_at = verified_wifi_observation(
            scan, network, body.get('survey_location'), body.get('session_id'))
        return self.repo.add_observation(data, observed_at_utc=observed_at)
    return self._json(201, self.server.scan_receipts.take(body.get('scan_id'), body.get('bssid'), save))


ROUTES = (
    Route('GET', '/api/hardware', inventory),
    Route('GET', '/api/hardware/manager', manager),
    Route('GET', '/api/wifi-halow/status', halow_status),
    Route('GET', '/api/network/field-readiness', network_readiness),
    Route('GET', '/api/network/wifi/status', wifi_status_route),
    Route('GET', '/api/wifi-halow/diagnostics', halow_diagnostics),
    Route('GET', '/api/hardware/readiness', readiness),
    Route('GET', '/api/sensors', sensors),
    Route('GET', '/api/sensors/diagnostics', diagnostics),
    Route('GET', '/api/weather/serial/ports', weather_serial_ports),
    Route('POST', '/api/weather/serial/probe', weather_serial),
    Route('POST', '/api/weather/serial/read', weather_serial),
    Route('POST', '/api/weather/serial/save', weather_save),
    Route('POST', '/api/network/wifi/scan', wifi_connection, requires_object=True),
    Route('POST', '/api/network/wifi/connect', wifi_connection, requires_object=True),
    Route('POST', '/api/sensors/serial/probe', serial_sensor, requires_object=True),
    Route('POST', '/api/sensors/serial/snapshot', serial_sensor, requires_object=True),
    Route('POST', '/api/ble/scan', ble_scan, requires_object=True),
    Route('POST', '/api/sensors/linux-ble/save', ble_save, requires_object=True),
    Route('POST', '/api/wifi/scan', wifi_scan, requires_object=True),
    Route('POST', '/api/sensors/networkmanager-wifi/save-scan', wifi_save_scan, requires_object=True),
    Route('POST', '/api/sensors/networkmanager-wifi/save', wifi_save, requires_object=True),
)
