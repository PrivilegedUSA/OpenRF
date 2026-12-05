# Hardware integration development

Start with the [sensor connections](SENSOR_CONNECTIONS.md), [serial protocol](USB_SERIAL_PROTOCOL.md), [native Wi-Fi](NATIVE_WIFI_DRIVER.md) and [architecture](ARCHITECTURE.md). Existing adapters live in `openrf/drivers/`; specialized device managers and native command wrappers also live in the main package. This is an internal adapter convention, not an external dynamically loaded plugin SDK.

| Existing adapter | Source and scope |
|---|---|
| Wi-Fi | [wifi_nmcli.py](../openrf/drivers/wifi_nmcli.py): Linux-visible interfaces, bounded NetworkManager scan and parsing |
| BLE | [ble_bluez.py](../openrf/drivers/ble_bluez.py), [ble_readiness.py](../openrf/drivers/ble_readiness.py): BlueZ discovery and readiness |
| USB module | [serial_openrf.py](../openrf/drivers/serial_openrf.py): allowlisted inventoried serial port, HELLO/SNAPSHOT validation and bounded exchanges |

## Integration checklist

- Separate detection/capabilities, explicit connect or capture, parsing and persistence. Do not open devices, scan or transmit on import. Use explicit timeouts, finite limits, cleanup and shared receiver/serial arbitration. Report unsupported, unavailable, connected and stale states separately.
- Follow the existing observation contract in [storage.py](../openrf/storage.py); preserve source identity, UTC timestamp, units, measurement quality and coordinates/accuracy when available. Survey coordinates are receiver position, not estimated transmitter position. Record actual supported bands and calibration limitations. Do not manufacture values for missing measurements.
- Validate untrusted device output (lengths, types, finite numbers, timestamp bounds, negotiated capabilities). Fail without persisting invalid captures. Mark demo/replayed data explicitly. An empty valid scan and a failed scan are different outcomes.
- Use startup-only [optional service registration](PHASE_0I_OPTIONAL_FEATURES.md) when appropriate, respecting its dependency and ownership rules. Add availability responses without silently changing another module's state. No arbitrary import names or remote driver execution.
- Keep transmit/pairing operations separate from passive measurements and require existing operator confirmation and interlocks; never bypass authorized access or PTT guardrails. See [radio hardware validation](HAM_HARDWARE_VALIDATION.md) and [operating notes](HAM_OPERATING.md).
- Test parsers with deterministic fixtures, native subprocess errors/timeouts, disconnects and cleanup, plus authenticated route behavior. Test actual supported devices separately; identify hardware, firmware, antenna, OS/kernel and driver, and label any simulated input. WSL visibility does not imply monitor-mode or RF capability. A Pi is not a general-purpose RF receiver without suitable hardware.

Firmware examples under [firmware](../firmware/) are experimental; use their own README instructions and do not claim they compile or run until verified with the appropriate board and toolchain.
