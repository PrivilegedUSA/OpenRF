# Ham Radio phase 8 — integration and validation plan

Status: design and host reference model, **not** a finished PCB, flashable controller, or RF-ready product. All application transmit paths remain locked. The existing isolated AIOC tool is not a transmitter release. Existing received data and drafts remain local. No nationwide compiler changes.

## Architecture to validate

| Block | Design requirement / decision still open |
|---|---|
| Raspberry Pi | USB control and audio; keep loopback API; do not make host software the sole safety control. |
| Dedicated controller | Candidate ESP32-S3; fail-closed state on startup, reset, timeout, interlock failure; verify independent watchdog outside the host process. |
| Native transceiver | SA818S single-band reference driver only; choose documented dual-band alternative or independent modules only after RF, electrical and thermal evaluation. |
| Audio | Separate microphone, radio input and speaker paths with appropriate isolation, level matching and mute during TX. No automatic VOX. |
| PTT | Normally inhibited, local physical hold plus explicit session authorization; independent physical override. No automatic keying on USB reconnect or boot. |
| RF | Separate connector/antenna, correct impedance, filtering, shielding and coexistence tests with SDR, GNSS, Wi-Fi, cellular and mesh modules. |
| Power | Separate regulated rail as required by selected module, sized for measured startup/TX peaks, with protection and brownout recovery; no final ratings without module datasheet and measurements. |
| Enclosure | Reserve radio PCB volume, microphone/speaker access, PTT and inhibit switch, service access, RF connector clearance and separation. Do not finalize cutouts without selected parts and mechanical drawings. |

## Software checks

The C++ reference model has no hardware outputs. Test with `python -m unittest discover -s tests -p 'test_ham_controller_reference_v261.py' -v`. It models explicit arming, local held PTT, a 250 ms renewable lease, 30 s maximum hold, audio readiness, interlock and reset. These are reference parameters, not certified hardware timings. A physical watchdog is essential because a stalled controller cannot call `tick`.

## Physical validation gates (not yet performed)

1. Keep the Toshiba drive disconnected; use the normal local source tree. Inspect adapters using `python -m openrf.ham_bench list` and `python -m openrf.ham_native list`. No hardware writes.
2. For an owned UV-5R/BF-F8HP, identify the exact connector/interface and firmware. A programming cable alone does not carry radio audio. Disable VOX. Disconnect the radio side of the AIOC before isolated output tests; follow the existing bench guide. Validate with suitable test equipment, not a live antenna.
3. Establish hardware fail-closed inhibit and independent watchdog, verify electrical levels and actual PTT release on power loss, reset, USB removal, host stall, timeout and physical switch release before any radio connection. Do not treat software-reported PTT as measured output.
4. Verify audio capture and routing using an authorized radio with physical transmit inhibit. Verify no microphone stream or output can activate the transmitter while locked. Check audio latency and stop behavior.
5. Select and validate internal module, power supply, audio and RF circuitry before layout, firmware pin mapping or enclosure cutouts. Verify receive-only tuning and signal quality. Validate emissions, RF exposure, temperature and coexistence with appropriate equipment before any transmission.
6. Only after those gates, implement and test a real controller transport and microphone-to-radio route for the verified hardware. Add supervised TX bench tests using suitable rated loads/measurement equipment, lawful licensed operation and identification. Test DigiRig-specific PTT separately. Actual on-air APRS sending, CAT/Bluetooth writes and native dual-band behavior remain unimplemented. Do not enable TX simply by editing a flag.

No gate is marked passed by a checkbox, software simulation, USB detection or this document. A physical test report should record exact model/firmware, circuit revision, measurements, conditions, date and pass/fail evidence. Do not represent planned functionality as implemented.
