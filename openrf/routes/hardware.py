"""Private API domain routes. Dependencies are imported from their owning modules.
Only the HTTP entrypoints dispatch these handlers after request security gates.
"""
from ..request_errors import RequestValidationError
from ..router import Route

def inventory(self, body):
    from ..hardware import status_report
    return self._json(200, status_report())


def satellite_readiness(self, body):
    from urllib.parse import urlparse
    from ..satellite import readiness_report
    if urlparse(self.path).query:
        return self._error(400, 'Satellite readiness accepts no query parameters')
    return self._json(200, readiness_report())


def satellite_predict(self, body):
    from urllib.parse import urlparse
    from ..satellite_orbit import predict, OrbitUnavailable
    if urlparse(self.path).query:
        return self._error(400, 'Satellite prediction accepts no query parameters')
    try:
        return self._json(200, predict(body))
    except OrbitUnavailable as exc:
        return self._error(503, str(exc))


def satellite_passes(self, body):
    from urllib.parse import urlparse
    from ..satellite_passes import predict_passes
    from ..satellite_orbit import OrbitUnavailable
    if urlparse(self.path).query:
        return self._error(400, 'Satellite passes accepts no query parameters')
    try:
        return self._json(200, predict_passes(body))
    except OrbitUnavailable as exc:
        return self._error(503, str(exc))


def digital_telemetry_preview(self, body):
    from urllib.parse import urlparse
    from ..digital_telemetry import preview
    if urlparse(self.path).query:
        return self._error(400, 'Digital telemetry preview accepts no query parameters')
    return self._json(200, preview(body))


def satellite_text_preview(self, body):
    from urllib.parse import urlparse
    from ..satellite_text import preview
    if urlparse(self.path).query:
        return self._error(400, 'Satellite text preview accepts no query parameters')
    return self._json(200, preview(body))


def satellite_checkin_preview(self, body):
    from urllib.parse import urlparse
    from ..satellite_checkin import preview
    if urlparse(self.path).query:
        return self._error(400, 'Satellite check-in preview accepts no query parameters')
    return self._json(200, preview(body))


def satellite_gateway_review(self, body):
    from urllib.parse import urlparse
    from ..satellite_gateway import candidates, validate_request
    from ..reticulum_lan import ReticulumError
    if urlparse(self.path).query:
        return self._error(400, 'Gateway review accepts no query parameters')
    validate_request(body)
    manager = self.server.reticulum_manager
    if manager is None:
        return self._error(503, 'Local LXMF inbox unavailable')
    try:
        return self._json(200, candidates(manager.messages()))
    except ReticulumError as exc:
        return self._error(exc.status, str(exc), exc.code)


def satellite_cost_preview(self, body):
    from urllib.parse import urlparse
    from ..satellite_cost import preview
    if urlparse(self.path).query:
        return self._error(400, 'Satellite cost preview accepts no query parameters')
    return self._json(200, preview(body))


def satellite_outbox(self, body):
    from urllib.parse import urlparse
    from ..satellite_queue import listing, change
    if urlparse(self.path).query:
        return self._error(400, 'Satellite outbox accepts no query parameters')
    return self._json(200, listing(self.repo) if self.command == 'GET' else change(self.repo, body))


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
    return self._json(200, field_network_readiness_report(inspect_relay_roles=True))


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


def thermal_frame(self, body):
    from urllib.parse import urlparse
    from ..thermal_serial import parse_frame, query_thermal_port
    from ..serial_access import safe_serial_query
    from ..weather_serial import WeatherSerialError
    from ..drivers.serial_openrf import SerialSensorError
    path = urlparse(self.path)
    if path.query or body.get('confirm') is not True:
        raise RequestValidationError('Explicit authorization required; query parameters are not accepted.')
    if path.path.endswith('/preview'):
        if set(body) != {'confirm', 'frame'}:
            raise RequestValidationError('Choose exactly one historical frame.')
        return self._json(200, parse_frame(body['frame']))
    if set(body) != {'confirm', 'port'} or not isinstance(body['port'], str):
        raise RequestValidationError('Choose exactly one authorized USB serial port.')
    try:
        frame = safe_serial_query(self.server, body['port'], lambda ports: query_thermal_port(body['port'], ports))
    except WeatherSerialError as exc:
        return self._error(exc.status, str(exc), exc.code)
    except SerialSensorError as exc:
        return self._error(409, str(exc), exc.code)
    return self._json(200, frame)


def hazard_snapshot(self, body):
    from urllib.parse import urlparse
    from ..hazard_serial import KINDS, parse_snapshot, query_hazard_port
    from ..serial_access import safe_serial_query
    from ..weather_serial import WeatherSerialError
    from ..drivers.serial_openrf import SerialSensorError
    path = urlparse(self.path)
    if path.query or body.get('confirm') is not True:
        raise RequestValidationError('Explicit authorization required; query parameters are not accepted.')
    if path.path.endswith('/preview'):
        if set(body) != {'confirm', 'snapshot'}:
            raise RequestValidationError('Choose exactly one historical snapshot.')
        return self._json(200, parse_snapshot(body['snapshot']))
    if set(body) != {'confirm', 'port', 'kind'} or not isinstance(body['port'], str) or body['kind'] not in KINDS:
        raise RequestValidationError('Choose one authorized USB serial port and sensor kind.')
    try:
        snapshot = safe_serial_query(self.server, body['port'], lambda ports: query_hazard_port(body['port'], ports, body['kind']))
    except WeatherSerialError as exc:
        return self._error(exc.status, str(exc), exc.code)
    except SerialSensorError as exc:
        return self._error(409, str(exc), exc.code)
    return self._json(200, snapshot)


def power_snapshot(self, body):
    from urllib.parse import urlparse
    from ..power_serial import parse_snapshot, query_power_port
    from ..serial_access import safe_serial_query
    from ..weather_serial import WeatherSerialError
    from ..drivers.serial_openrf import SerialSensorError
    path = urlparse(self.path)
    reserve = body.get('reserve_percent')
    if path.query or body.get('confirm') is not True or type(reserve) is not int or not 0 <= reserve <= 100:
        raise RequestValidationError('Explicit authorization and a whole reserve percentage (0–100) required; no query parameters.')
    if path.path.endswith('/preview'):
        if set(body) != {'confirm', 'snapshot', 'reserve_percent'}:
            raise RequestValidationError('Choose exactly one historical snapshot and planning reserve.')
        return self._json(200, parse_snapshot(body['snapshot'], reserve_percent=reserve))
    if set(body) != {'confirm', 'port', 'reserve_percent'} or not isinstance(body['port'], str):
        raise RequestValidationError('Choose one authorized USB serial port and planning reserve.')
    try:
        snapshot = safe_serial_query(self.server, body['port'], lambda ports: query_power_port(body['port'], ports, reserve_percent=reserve))
    except WeatherSerialError as exc:
        return self._error(exc.status, str(exc), exc.code)
    except SerialSensorError as exc:
        return self._error(409, str(exc), exc.code)
    return self._json(200, snapshot)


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
    remote_id = body == {'remote_id': True} and type(body.get('remote_id')) is bool
    if body and not remote_id:
        raise RequestValidationError('BLE scan request takes no client-provided RF data')
    if not self.server.ble_scan_lock.acquire(blocking=False):
        return self._error(409, 'Another BLE scan is already in progress.', 'scan_busy')
    try:
        now = time.monotonic()
        if now - self.server.ble_scan_last < 15:
            return self._error(429, 'Wait 15 seconds before another BLE scan.', 'scan_rate_limited')
        self.server.ble_scan_last = now
        try:
            reply = ble_scan_once(remote_id=True) if remote_id else self.server.ble_receipts.remember(ble_scan_once())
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


def remote_profiles(self, body):
    from urllib.parse import urlparse
    from ..remote_profiles import listing, change
    if urlparse(self.path).query:
        raise RequestValidationError('Remote profiles accept no query parameters.')
    return self._json(200, listing(self.repo) if self.command == 'GET' else change(self.repo, body))


def hardware_validation(self, body):
    from urllib.parse import urlparse
    from ..hardware_validation import listing, change
    if urlparse(self.path).query:
        raise RequestValidationError('Hardware validation accepts no query parameters.')
    return self._json(200, listing(self.repo) if self.command == 'GET' else change(self.repo, body))


def remote_layouts(self, body):
    from urllib.parse import urlparse
    from ..remote_layouts import listing, change
    if urlparse(self.path).query:
        raise RequestValidationError('Remote layouts accept no query parameters.')
    return self._json(200, listing(self.repo) if self.command == 'GET' else change(self.repo, body))


def ir_remote(self, body):
    from urllib.parse import urlparse
    from ..ir_remote import listing, change
    from ..weather_serial import WeatherSerialError
    from ..drivers.serial_openrf import SerialSensorError
    if urlparse(self.path).query:
        raise RequestValidationError('IR remote accepts no query parameters.')
    try:
        return self._json(200, listing(self.repo) if self.command == 'GET' else change(self.repo, self.server, body))
    except WeatherSerialError as exc:
        return self._error(exc.status, str(exc), exc.code)
    except SerialSensorError as exc:
        return self._error(409, str(exc) + ' No automatic retry; verify appliance state before retrying.', exc.code)


def subghz_pairing(self, body):
    from urllib.parse import urlparse
    from ..subghz_pairing import listing, change
    from ..weather_serial import WeatherSerialError
    from ..drivers.serial_openrf import SerialSensorError
    if urlparse(self.path).query:
        raise RequestValidationError('Sub-GHz enrollment accepts no query parameters.')
    try:
        return self._json(200, listing(self.repo) if self.command == 'GET' else change(self.repo, self.server, body))
    except WeatherSerialError as exc:
        return self._error(exc.status, str(exc), exc.code)
    except SerialSensorError as exc:
        return self._error(409, str(exc), exc.code)


def garage_status(self, body):
    from urllib.parse import urlparse
    from ..garage_gate import listing, read
    from ..weather_serial import WeatherSerialError
    from ..drivers.serial_openrf import SerialSensorError
    if urlparse(self.path).query:
        raise RequestValidationError('Garage status accepts no query parameters.')
    try:
        return self._json(200, listing(self.repo) if self.command == 'GET' else read(self.repo, self.server, body))
    except WeatherSerialError as exc:
        return self._error(exc.status, str(exc), exc.code)
    except SerialSensorError as exc:
        return self._error(409, str(exc), exc.code)


def wireless_remote(self, body):
    from urllib.parse import urlparse
    from ..wireless_remote import listing, operate
    from ..weather_serial import WeatherSerialError
    from ..drivers.serial_openrf import SerialSensorError
    if urlparse(self.path).query:
        raise RequestValidationError('Wireless remote accepts no query parameters.')
    try:
        return self._json(200, listing(self.repo) if self.command == 'GET' else operate(self.repo, self.server, body))
    except WeatherSerialError as exc:
        return self._error(exc.status, str(exc), exc.code)
    except SerialSensorError as exc:
        return self._error(409, str(exc) + ' No automatic retry; check the lamp before retrying.', exc.code)


def smart_home(self, body):
    from urllib.parse import urlparse
    from ..smart_home import listing, operate
    from ..weather_serial import WeatherSerialError
    from ..drivers.serial_openrf import SerialSensorError
    if urlparse(self.path).query:
        raise RequestValidationError('Smart home accepts no query parameters.')
    try:
        return self._json(200, listing(self.repo) if self.command == 'GET' else operate(self.repo, self.server, body))
    except WeatherSerialError as exc:
        return self._error(exc.status, str(exc), exc.code)
    except SerialSensorError as exc:
        return self._error(409, str(exc) + ' No automatic retry; check the lamp before retrying.', exc.code)


def external_controller(self, body):
    from urllib.parse import urlparse
    from ..external_controller import listing, operate
    from ..weather_serial import WeatherSerialError
    from ..drivers.serial_openrf import SerialSensorError
    if urlparse(self.path).query:
        raise RequestValidationError('External controller accepts no query parameters.')
    try:
        return self._json(200, listing(self.repo) if self.command == 'GET' else operate(self.repo, self.server, body))
    except WeatherSerialError as exc:
        return self._error(exc.status, str(exc), exc.code)
    except SerialSensorError as exc:
        return self._error(409, str(exc) + ' No automatic retry; check the indicator before retrying.', exc.code)



def vehicle_wireless_probe(self, body):
    from urllib.parse import urlparse
    from ..vehicle_diagnostics.wireless import query_wireless
    from ..vehicle_diagnostics.usb import validate_options
    from ..drivers.serial_openrf import SerialSensorError
    if (urlparse(self.path).query or set(body) != {'confirm', 'transport', 'protocol'}
            or body['confirm'] is not True or body['transport'] not in ('bluetooth', 'wifi')):
        raise RequestValidationError('Choose an authorized configured wireless adapter and known protocol.')
    try:
        validate_options(38400, body['protocol'])
    except SerialSensorError as exc:
        raise RequestValidationError(str(exc)) from exc
    if not self.server.serial_lock.acquire(blocking=False):
        return self._error(409, 'Another OpenRF sensor or diagnostic operation is in progress.', 'serial_busy')
    try:
        result = query_wireless(body['transport'], protocol=body['protocol'], cancel=self.server.request_stop)
        return self._json(200, result)
    except SerialSensorError as exc:
        return self._error(409, str(exc) + ' No automatic retry; disconnect adapter before retrying.', exc.code)
    finally:
        self.server.serial_lock.release()


def vehicle_usb_probe(self, body):
    from urllib.parse import urlparse
    from ..vehicle_diagnostics.usb import query_usb_port, validate_options
    from ..serial_access import safe_serial_query
    from ..weather_serial import WeatherSerialError
    from ..drivers.serial_openrf import SerialSensorError
    if (urlparse(self.path).query or set(body) != {'confirm', 'port', 'baud', 'protocol'}
            or body['confirm'] is not True or not isinstance(body['port'], str)):
        raise RequestValidationError('Choose an authorized USB adapter, baud and vehicle protocol; no query parameters.')
    try:
        validate_options(body['baud'], body['protocol'])
    except SerialSensorError as exc:
        raise RequestValidationError(str(exc)) from exc
    try:
        result = safe_serial_query(self.server, body['port'], lambda ports: query_usb_port(
            body['port'], ports, baud=body['baud'], protocol=body['protocol'], cancel=self.server.request_stop))
    except WeatherSerialError as exc:
        return self._error(exc.status, str(exc), exc.code)
    except SerialSensorError as exc:
        return self._error(409, str(exc), exc.code)
    return self._json(200, result)

def vehicle_usb_scan(self, body):
    from urllib.parse import urlparse
    from ..vehicle_diagnostics.usb import query_usb_port, validate_options, validate_scan
    from ..serial_access import safe_serial_query
    from ..weather_serial import WeatherSerialError
    from ..drivers.serial_openrf import SerialSensorError
    required = {'confirm', 'port', 'baud', 'protocol', 'scan'}
    if (urlparse(self.path).query or set(body) not in (required, required | {'record'})
            or ('record' in body and body['record'] is not True)
            or body['confirm'] is not True or not isinstance(body['port'], str)):
        raise RequestValidationError('Choose an authorized USB adapter and supported scan; no query parameters.')
    try:
        validate_options(body['baud'], body['protocol'])
        validate_scan(body['scan'])
    except SerialSensorError as exc:
        raise RequestValidationError(str(exc)) from exc
    try:
        result = safe_serial_query(self.server, body['port'], lambda ports: query_usb_port(
            body['port'], ports, baud=body['baud'], protocol=body['protocol'],
            cancel=self.server.request_stop, kind=body['scan']))
    except WeatherSerialError as exc:
        return self._error(exc.status, str(exc), exc.code)
    except SerialSensorError as exc:
        return self._error(409, str(exc) + ' Disconnect adapter before retrying.', exc.code)
    if body.get('record') is True:
        import sqlite3
        from ..vehicle_diagnostics.history import save
        try:
            record_id = save(self.repo, result)
            result = {**result, 'recording': {'saved': True, 'id': record_id}}
        except RequestValidationError as exc:
            result = {**result, 'recording': {'saved': False, 'detail': str(exc)}}
        except (sqlite3.Error, ValueError):
            result = {**result, 'recording': {'saved': False, 'detail': 'Local recording write failed; scan will not be repeated.'}}
    return self._json(200, result)


def vehicle_history(self, body=None):
    from urllib.parse import urlparse
    from ..vehicle_diagnostics.history import listing, operate
    if urlparse(self.path).query:
        raise RequestValidationError('Vehicle history accepts no query parameters.')
    return self._json(200, listing(self.repo) if self.command == 'GET' else operate(self.repo, body))


def vehicle_garage(self, body=None):
    from urllib.parse import urlparse
    from ..vehicle_diagnostics.garage import listing, change
    if urlparse(self.path).query:
        raise RequestValidationError('Garage accepts no query parameters.')
    return self._json(200, listing(self.repo) if self.command == 'GET' else change(self.repo, body))


def vehicle_backup(self, body=None):
    from urllib.parse import urlparse
    from ..vehicle_diagnostics.backup import operate
    if urlparse(self.path).query:
        raise RequestValidationError('Backup accepts no query parameters.')
    return self._json(200, operate(self.repo, body))


ROUTES = (
    Route('POST', '/api/hardware/vehicle-wireless/probe', vehicle_wireless_probe, requires_object=True),
    Route('POST', '/api/hardware/vehicle-backup', vehicle_backup, requires_object=True),
    Route('GET', '/api/hardware/vehicle-history', vehicle_history),
    Route('POST', '/api/hardware/vehicle-history', vehicle_history, requires_object=True),
    Route('GET', '/api/hardware/vehicle-garage', vehicle_garage),
    Route('POST', '/api/hardware/vehicle-garage', vehicle_garage, requires_object=True),
    Route('POST', '/api/hardware/vehicle-usb/scan', vehicle_usb_scan, requires_object=True),
    Route('POST', '/api/hardware/vehicle-usb/probe', vehicle_usb_probe, requires_object=True),
    Route('GET', '/api/hardware/validation', hardware_validation),
    Route('POST', '/api/hardware/validation', hardware_validation, requires_object=True),
    Route('GET', '/api/hardware/external-controller', external_controller),
    Route('POST', '/api/hardware/external-controller', external_controller, requires_object=True),
    Route('GET', '/api/hardware/smart-home', smart_home),
    Route('POST', '/api/hardware/smart-home', smart_home, requires_object=True),
    Route('GET', '/api/hardware/wireless-remote', wireless_remote),
    Route('POST', '/api/hardware/wireless-remote', wireless_remote, requires_object=True),
    Route('GET', '/api/hardware/garage-status', garage_status),
    Route('POST', '/api/hardware/garage-status', garage_status, requires_object=True),
    Route('GET', '/api/hardware/subghz-enrollment', subghz_pairing),
    Route('POST', '/api/hardware/subghz-enrollment', subghz_pairing, requires_object=True),
    Route('GET', '/api/hardware/ir-remote', ir_remote),
    Route('POST', '/api/hardware/ir-remote', ir_remote, requires_object=True),
    Route('GET', '/api/hardware/remote-layouts', remote_layouts),
    Route('POST', '/api/hardware/remote-layouts', remote_layouts, requires_object=True),
    Route('GET', '/api/hardware/remote-profiles', remote_profiles),
    Route('POST', '/api/hardware/remote-profiles', remote_profiles, requires_object=True),
    Route('GET', '/api/hardware', inventory),
    Route('GET', '/api/hardware/manager', manager),
    Route('POST', '/api/hardware/power/preview', power_snapshot, requires_object=True),
    Route('POST', '/api/hardware/power/read', power_snapshot, requires_object=True),
    Route('POST', '/api/hardware/hazard/preview', hazard_snapshot, requires_object=True),
    Route('POST', '/api/hardware/hazard/read', hazard_snapshot, requires_object=True),
    Route('POST', '/api/hardware/thermal/preview', thermal_frame, requires_object=True),
    Route('POST', '/api/hardware/thermal/read', thermal_frame, requires_object=True),
    Route('GET', '/api/satellite/readiness', satellite_readiness),
    Route('POST', '/api/satellite/predict', satellite_predict, requires_object=True),
    Route('POST', '/api/satellite/passes', satellite_passes, requires_object=True),
    Route('POST', '/api/satellite/digital-preview', digital_telemetry_preview, requires_object=True),
    Route('POST', '/api/satellite/text-preview', satellite_text_preview, requires_object=True),
    Route('POST', '/api/satellite/checkin-preview', satellite_checkin_preview, requires_object=True),
    Route('POST', '/api/satellite/gateway-review', satellite_gateway_review, requires_object=True),
    Route('POST', '/api/satellite/cost-preview', satellite_cost_preview, requires_object=True),
    Route('GET', '/api/satellite/outbox', satellite_outbox),
    Route('POST', '/api/satellite/outbox', satellite_outbox, requires_object=True),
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
