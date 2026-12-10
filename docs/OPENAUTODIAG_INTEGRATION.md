# Phase 13 — OpenAutoDiag integration

Checkpoint: v0.3.90 is a CI stabilization release between 13A and 13B. Phase 13B is planned for v0.3.91, subject to CI confirmation.

## 13A source review and architecture (v0.3.89)

Reviewed the supplied standalone OpenAutoDiag v0.31.8 Android source archive (versionCode 48, `org.openautodiag.scanner` source namespace). Input archive SHA-256: `b927482283df16e5e374ec43f80f05c104f658730e9044a468b34e6fa1167f9e`. Source inventory: 73 main Kotlin files and 26 Kotlin test files under `app/src/test`. This is a targeted architecture and feature review, not an exhaustive security audit or Android build. The archive includes `.git`; neither that repository metadata nor its source files, test fixtures, Android dependencies, credentials or personal data are incorporated into OpenRF. Keep the standalone project intact.

### Observed source and proposed Linux mapping

| Source area (relative to `app/src/main/java/org/openautodiag/scanner/`) | What exists in the supplied source | Proposed OpenRF implementation |
|---|---|---|
| `connection/BluetoothSppTransport.kt`, `Elm327Connection.kt` | Already-paired Bluetooth Classic SPP; ELM prompt exchange, bounded replies/timeouts, adapter initialization, ECU support bitmap, serialized polling | Optional Linux USB serial first, then paired RFCOMM if supported; Wi-Fi adapter support later and only explicitly configured. Neither USB nor Wi-Fi is implemented in the supplied Android transport. BLE is not interchangeable with SPP. |
| `domain/ElmResponseFrames.kt`, `ObdParsers.kt`, `ObdCapabilities.kt`, `ScanQuality.kt` | Response parsing, DTCs, PID discovery, numeric measurements, VIN, readiness and freeze frames | Native Python parser and typed outcomes, independently tested against verified protocol definitions and synthetic fixtures. Preserve no-data versus valid empty responses. |
| `domain/Mode06Monitors.kt`, `ManufacturerDiagnostics.kt`, `VehicleCoverage.kt` | Monitor and capability/coverage reporting | Generic engine/emissions first; enhanced manufacturer, ABS, SRS and other module coverage are not implied. |
| `data/ScannerDatabase.kt`, `SnapshotArchive.kt`, `Repositories.kt` | Room v1 vehicles and scans, snapshot storage | Separate namespaced SQLite tables, revision/identity checks, private local storage, no direct Android Room database migration. |
| `domain/RecordingFormat.kt`, `RecordingReview.kt`, `data/RecordingRepository.kt`, `LiveSessionManager.kt` | Versioned CSV, recording/recovery, review | Preserve source and sample/observation time; bounded file import, local history and separate historical replay. |
| `domain/ElectricalTelemetry.kt`, `ChargingVoltage.kt`, `ElectricalDiagnostics.kt` | Distinguishes adapter supply voltage and ECU-reported voltage; O2 voltage channels when advertised | Separate measurements, explicit units and provenance; no unsupported alternator percentage or component diagnosis. |
| `domain/DiagnosticKnowledge.kt`, `DiagnosticRuleEngine.kt`, `OfflineAssistant.kt`, `RepairCatalog.kt`, `BuiltinTorqueCatalog.kt` | Offline code explanations, guided checks, repair links and starter references | Rights/provenance review before reuse; independent reviewed references, no copied factory manuals or fabricated torque specs. |
| `data/LocalBackup.kt`, `RepairDocumentStore.kt`, `TorqueSpecStore.kt`, `ReportExporter.kt` | Local backup, imported documents, torque notes and reports | Explicit private import/export, no auto-sharing; validate format/limits and ownership of imported documents. |
| `ui/ScannerApp.kt`, `ScannerViewModel.kt`, `LiveRecordingService.kt` | Android Compose UI, ViewModel, foreground recording service | Native touchscreen HTML/JS and Python session worker; no Android runtime, APK, Room, Compose or Android permissions in OpenRF. |
| `domain/EngineCodeClear.kt`, `connection/Elm327Connection.kt` | Explicitly gated standard engine/emissions Mode 04 clear flow in Android | Deferred entirely; do not expose clearing, coding, actuator tests or raw commands in initial Linux module. Separate review and testing if later authorized. |

The supplied release notes identify v0.31.8 changes to Sensors, Electrical and Recordings, standard oxygen-sensor voltage readings and an unavailable Honda enhanced alternator percentage. These are source-reported features, not evidence of real vehicle verification here. The source includes camera VIN capture, garage identity matching, guided cases, local repair notes and recording exports; parity requires staged implementation rather than copying the Android UI.

### Licensing gate

No LICENSE/COPYING/NOTICE file was found in the supplied working tree or tracked-file inventory. OpenRF is GPL-3.0-or-later; confirm OpenAutoDiag authorship/redistribution permission and compatible license and audit individual data/reference provenance before copying or translating protected implementation or assets into a public distribution. Do not copy `.git`, signing configuration/secrets, user backups, third-party manuals, or Android build artifacts. This batch contains only original OpenRF planning documentation and no copied OpenAutoDiag code/data. A standalone license decision does not automatically clear third-party material. Independent protocol implementation using appropriately licensed/public definitions can proceed without copying the Android implementation.

### Integration architecture and safety boundaries

- Dedicated Vehicle Diagnostics sidebar workspace: Garage, Connect, Scan, Live (Sensors/Electrical/Recordings), Reference, History; follow stacked touchscreen UI and current app theme. Future UI only exposes implemented capabilities; no fake readings.
- Proposed `openrf/vehicle_diagnostics/` domain package, dedicated `openrf/routes/vehicle_diagnostics.py`, generated HTML fragment and registered static module. All endpoints remain authenticated loopback admin only, with route-specific body limits and origin checks; never expose vehicle data in guest portal or automatic peer exchanges.
- Transport owns exactly one explicit adapter session; shared serial ownership must account for persistent OBD sessions in both directions, not just existing single-query `safe_serial_query`. Use bounded response size, deadlines, cancellation, no automatic reconnect or command retries after ambiguous results; close handles on shutdown and errors. Detect Linux-visible adapters without assuming WSL has native Bluetooth. Distinguish disconnected, adapter-connected, ECU-confirmed, stale, failed and unsupported. Only supported, explicit read-only diagnostic requests; no arbitrary user-supplied command strings, raw CAN injection, security access or actuator commands. Adapter setup is not vehicle control.
- Snapshot contract: schema version, origin (`vehicle_reported`, `historical_import`, `test_fixture` only in test harness), adapter identity, optional confirmed vehicle profile, UTC acquisition time, source request/PID, measurement unit and sample timestamp, outcome (`valid`, `unsupported`, `no_data`, `timeout`, `malformed`, `error`), freshness. Valid empty DTC response differs from no response. Preserve raw evidence only with explicit local retention policy. Never infer a confirmed vehicle from camera/manual VIN alone or attribute unconfirmed data to garage history. Distinguish measured from calculated data.
- Proposed separate namespaced vehicle, scan, measurement and recording tables, additive transactional migrations, foreign keys, local retention/export/deletion and backup tests; no personal VINs or history in Git. Do not run diagnostics automatically on connection or drive using touchscreen; park safely for setup and troubleshooting.
- Backup compatibility: source `BACKUP_FORMAT.md` specifies manifest format `openautodiag-backup` version 1 with vehicles/scans, snapshots, CSV recordings, guided/assistant sessions, repair logs, library, torque specs and electrical cases. CSV v1 header `sample,timeMillis,pid,value`; v2 adds `observedAtMillis`. Import later via explicit preview and bounded allowlists, reject path traversal/symlinks/duplicates, preserve original IDs or map conflicts without overwriting, transactional metadata, no automatic trust or live classification. Legacy simulated imports explicitly historical/simulated. Never request signing keys or Android app-private directory copies.

### Delivery gates (one scoped subphase per cumulative patch)

| Batch | Scope and acceptance |
|---|---|
| 13A | Delivered: source review, license gate, architecture, migration and release sequence; no runtime integration. |
| 13B | Native read-only protocol foundation and synthetic parser tests; invalid, empty, unsupported and multi-response cases; explicit command allowlist; no device access yet. |
| 13C | Linux-visible USB ELM-compatible adapter discovery/session, ownership, cancellation and adapter versus ECU handshake; fake transport regression; physical validation pending. |
| 13D | Garage and dedicated sidebar, local vehicle identity/profile storage, no live attribution until confirmed. |
| 13E | Read-only engine scan: supported DTC categories, readiness, VIN, freeze-frame and coverage outcomes; local snapshots. |
| 13F | Live PID dashboard, electrical distinctions, freshness, graphs and bounded polling. |
| 13G | Recording, recovery, historical playback and reports; local retention, no background live fiction. |
| 13H | Offline references, repair/electrical notes and backup compatibility; license/source clearance before importing protected content. |
| 13I | Paired RFCOMM and optional explicit Wi-Fi adapter work, interoperability and acceptance; supported hardware only. |
| 13J | Integration regression and physical-test checklist; outstanding real hardware and any separately reviewed write features remain deferred. |

Phase 14 RoamRF follows when its standalone source is ready; Phase 15 platform improvements can be advanced independently while waiting; Phase 16 comprehensive review and Phase 17 physical device development follow integrated software. See master roadmap. All existing Phase 12 hardware gaps remain open. No device connection, ECU request, Android build, diagnostic result or on-car validation occurred in 13A.
