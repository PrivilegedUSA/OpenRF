# Vehicle diagnostics — physical acceptance and deferred work

Checkpoint v0.3.99 (Phase 13J). Initial software sequence 13A–13J delivered; no physical adapter or vehicle accepted. All tests below remain **pending** until recorded with actual equipment. Do not promote synthetic fixtures into live observations. Use only owned/authorized vehicles and known compatible adapters, while parked safely. Follow vehicle and adapter manuals, avoid enclosed running engines, and stop at any abnormal warning, unexpected electrical behavior, or communication fault. Do not perform diagnostics while driving. Do not clear codes or perform active tests.

## Physical acceptance register

| Gate | Acceptance evidence | Status |
|---|---|---|
| Host visibility | Linux device node and documented USB serial speed, correct permissions without running entire app as root; test WSL USB passthrough separately from Raspberry Pi OS | Pending |
| USB ownership | Confirm another application or mesh owner is disconnected; OpenRF refuses busy port; verify port reusable after completion, failure and shutdown | Pending |
| Adapter and ECU handshake | Known adapter and vehicle protocol; compare reported adapter ID and PID support reply against trusted independent diagnostic tool; adapter identity alone is not ECU confirmation | Pending |
| Engine scans | Compare stored/pending/permanent codes and readiness with independent tool; confirm empty versus no-data outcomes; never induce faults for testing | Pending |
| Freeze frame | When already available, compare trigger and readings, without claiming common ECU attribution | Pending |
| Sampling | Compare units and timestamps for selected supported PIDs, zero values and missing replies; voltage is ECU-reported, not battery-terminal voltage | Pending |
| Recording | Opt-in only; review original times, persistence after restart, JSON export and deletion; no real identifiers in shared evidence | Pending |
| Bluetooth Classic | Linux-visible controller, existing verified OS pairing and documented RFCOMM channel; compare one-shot probe; verify disconnect handling | Pending |
| Wi-Fi | Isolated owned adapter network and documented private TCP endpoint; verify one-shot probe and timeout behavior; no encryption claim | Pending |
| Recovery | Unplug only when appropriate per manufacturer; verify no automatic retry, failed close not archived, terminal and socket ownership released; inspect adapter before retry | Pending |
| UI | Render at actual 7-inch 1280×800 display; verify scrolling, controls, authorization, missing-data labels and history | Pending |
| Android import | Use a synthetic/consented backup from actual Android app; confirm preview and merge of basic profiles, no overwrites, ignored content counts | Pending |

Record platform/OS, OpenRF version, adapter model and firmware, protocol, test date UTC, expected and observed outcomes, independent reference and pass/fail/blocked. Redact VINs, addresses and personal data. Keep actual records outside Git. A failed or unknown gate stays pending; no compatibility claims for all ELM clones or vehicles.

## Outstanding software, not merely hardware tests

- 13C: automatic protocol detection, interactive cancellation, broader adapter/framing compatibility.
- 13E: verified VIN/ECU identity, multi-frame assembly, reliable cross-request association and broader module coverage.
- 13F: streaming, multi-PID gauges, expanded electrical tests and distinct adapter/battery-terminal measurements.
- 13G: continuous recording, interrupted-session recovery, timed playback, CSV and verified vehicle association.
- 13H: full Android restore, repair document/torque library and source rights/provenance clearance. No factory torque values assumed.
- 13I: full wireless scan/recording, in-app pairing, BLE GATT, encryption assurance and physical compatibility.
- Code clearing, arbitrary commands, actuator tests and enhanced manufacturer-specific writes are not implemented; separate authorization, design and safety validation required.

Phase 14 RoamRF requires the latest standalone source and rights/protocol review. Phase 15 independent platform improvements may proceed while waiting. Phase 16 comprehensive review and Phase 17 physical device development retain the above gates. See [integration plan](OPENAUTODIAG_INTEGRATION.md) and [expansion roadmap](EXPANSION_ROADMAP.md).
