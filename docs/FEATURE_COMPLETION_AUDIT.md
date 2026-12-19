# Module maturity audit and completion register

Baseline v0.3.164; initial audit delivered in v0.3.165. This is a source-and-documentation triage of requirement groups, not an independent line-by-line audit, test-coverage report or operational certification.

The register covers every Phase 0–19, Device Security and Community, all current page fragments and all private route handler groups. Representative code paths and existing acceptance documents underpin the classifications. The grouping is not a count of individual features or completed requirements. No acceptance gate below is claimed passed by this audit. Earlier release results remain historical; full behavior must be verified in the assigned batch.

| Classification | Requirement groups |
|---|---:|
| Usable bounded core; acceptance open | 3 |
| Partial; essential software work or validation open | 33 |
| Hardware/provider-dependent; software gates also open | 4 |
| Requested integration not implemented | 0 |
| Explicitly deferred optional work | 1 |

## Proposed completion sequence

The sequence is a dependency-based planning decision, not a fixed patch count. Each batch can be subdivided into one cumulative release per subphase. B and C establish the authorization foundation before E–I share data; D protects recovery before durable data expansion. H starts browser-first and uses the approved same-repository independently versioned Companion project and separate CI. No group is accepted without concrete evidence or explicit owner disposition. Phase 20 and 21 stay unchanged.

| Batch | Scope | Groups |
|---|---|---|
| A | Module maturity audit and completion register (v0.3.165) | Audit |
| B | Owner trust bootstrap, recovery and persistent authentication protections (initial v0.3.166; acceptance open) | F01 |
| C | Isolated guest service, identities, permissions and pairing foundation (C1 v0.3.167; C2 security v0.3.168; C3 recovery v0.3.169; acceptance open) | F02, F14 |
| D | Backup/recovery, Vault and verified update trust boundaries (D1 isolated rehearsal v0.3.170; D2 guarded main restore v0.3.171; D3 Vault recovery checks v0.3.172; D4 pinned update trust v0.3.173; acceptance open) | F03, F16 |
| E | Community feed, profiles, comments, reactions, direct messages and moderation (E1 text feed v0.3.174; E2 comments/reactions/editing v0.3.175; E3 direct messaging/blocking/reporting v0.3.176; E4 owner workspace/export/retention v0.3.177; acceptance open) | F38 |
| F | Community media, polls, slideshows and existing games integration (F1 photos v0.3.178; F2 shared albums v0.3.179; F3 polls v0.3.180; acceptance open) | F37 |
| G | Group events, hikes, RSVP, route sharing and check-ins (G1 events v0.3.183; G2 shared trail snapshots v0.3.184; G3 voluntary check-ins v0.3.185; acceptance open) | F39 |
| H | Mobile browser, PWA evaluated/not selected, versioned guest API; Android/iOS companion development (H1 responsive portal and capability discovery v0.3.190; H2 public trust profiles and reference client v0.3.191; H3 opt-in remembered-base discovery and architecture v0.3.192; H4 opt-in offline event snapshot v0.3.193; H5 opt-in offline shared geometry and idempotency design v0.3.194; H6 explicit atomic RSVP receipts v0.3.195; H7 Flutter source foundation and shared guest contract v0.3.196; H8A base participant management v0.3.198, H8B saved HTTPS ports v0.3.199 and Companion v0.1.2 diagnostics, H8C QR enrollment and saved communities v0.3.200 and Companion v0.1.3, Samsung preview partially verified, both-phone trust gate open; acceptance open) | F40 |
| I | Team consent/location, local calling and rooms | F32, F33 |
| J | Reliable peer and mesh exchange, Pocket interoperability | F18, F31 |
| K | Calendar, inventory, trip reminders and emergency notification integration | F15, F25 |
| L | Offline media/audio, NOAA, weather, survival library, speech/translation | F24, F26, F27, F34, F35 |
| M | Ham study, logbook, Winlink/Pat integration | F30 |
| N | Hardware-facing adapters and safe simulated acceptance | F17, F19, F20, F36 |
| O | Vehicle diagnostics and animal tracking completion | F21, F22 |
| P | Offline maps, route data, reference imports and navigation acceptance | F07, F08, F11, F12 |
| Q | RF, wireless, propagation, observations and exports | F05, F06, F13, F28, F29 |
| R | Remaining standalone tools, browser, diagnostics and platform usability | F04, F09, F10, F23 |
| S | Reconcile acceptance and explicitly deferred scope before Phase 20 | F41 |

## Requirement groups and acceptance gates

Each entry records present source scope, remaining essential behavior and planned verification. Hardware-dependent status does not excuse software tests. All gates remain open unless explicitly deferred; no new owner acceptance is assumed.

### F01 — Owner authentication, lock, recovery

Phase(s): 0, Security · Batch B · Partial; essential software work or validation open

- **Observed:** Loopback owner gate, role-bound sessions, keypad and graphical policy; v0.3.166 adds OS-authorized one-time browser provisioning, persistent per-category throttle, and OS-owner recovery.
- **Acceptance / disposition:** Initial B implementation delivered in v0.3.166; independent review, native kiosk/bootstrap and physical controls, full browser acceptance, low-entropy verifier protection and residual recovery/lock surface checks remain.
- **Source anchors:** [server.py](../openrf/server.py), [browser_policy.py](../openrf/browser_policy.py), [browser_password.py](../openrf/browser_password.py), [browser_sessions.py](../openrf/browser_sessions.py), [browser_users.py](../openrf/browser_users.py), [local_auth.py](../openrf/local_auth.py), [owner-lock.js](../openrf/static/owner-lock.js), [browser_bootstrap.py](../openrf/browser_bootstrap.py)

### F02 — Restricted accounts and guest service isolation

Phase(s): 0, 7, Security · Batch C · Partial; essential software work or validation open

- **Observed:** Restricted local profiles have no owner API access; separate temporary guest sharing and board. v0.3.167 adds isolated HTTPS pairing, durable hashed participant credentials and revocation, and self-profile-only grant/API. v0.3.168 adds persistent per-address TLS, suspend/resume, revoke-all, forget, browser logout and separate authorization storage. v0.3.169 adds public-only certificate export, stopped-only certificate reset with global revocation and same-identity key recovery.
- **Acceptance / disposition:** Separate durable participant identities/grants and revocation, authenticated guest-only API, cross-role and cross-listener negative tests, trusted HTTPS pairing; no owner data in guest exports. Initial C1 tests cover cross-listener credentials and restart; C2 loopback tests cover persistent certificate trust, grant lifecycle and content rollback; C3 tests exercise lost-key invalidation and rotation; full OS snapshot recovery, mobile trust enrollment and real mobile acceptance remain open.
- **Source anchors:** [browser_users.py](../openrf/browser_users.py), [survival_sharing.py](../openrf/survival_sharing.py), [survival_guest_portal.py](../openrf/survival_guest_portal.py), [survival_tls.py](../openrf/survival_tls.py), [survival_guest_board.py](../openrf/survival_guest_board.py), [guest_pairing.py](../openrf/guest_pairing.py), [GUEST_PAIRING.md](../docs/GUEST_PAIRING.md)

### F03 — Backup, restore, encryption and updates

Phase(s): 0, 15 · Batch D · Partial; essential software work or validation open

- **Observed:** Stopped-app archive; isolated recovery; encrypted optional archive and signed release staging. v0.3.170 adds read-only exact inventory, receipt, hashes, permissions and SQLite revalidation. v0.3.171 adds explicit reviewed main-database replacement and rollback with durable private safety copies, exact schema match, and launcher locking before initialization. v0.3.172 validates encrypted outer archive recovery and separately authenticates the inner Vault. v0.3.173 adds persistent independently pinned Ed25519 trust, locked monotonic staging and same-version digest protection.
- **Acceptance / disposition:** D1 rehearsal, scoped D2 main-database replacement/rollback, D3 Vault recovery checks and D4 operator-pinned verified staging delivered; no automatic overwrite or multi-store transaction. Linked-store migration, official signing/key rotation and installer enforcement/rollback remain open. Real storage, independent review and operational acceptance remain open.
- **Source anchors:** [local_backup.py](../openrf/local_backup.py), [local_recovery.py](../openrf/local_recovery.py), [local_backup_crypto.py](../openrf/local_backup_crypto.py), [local_auth.py](../openrf/local_auth.py), [restore.py](../openrf/restore.py), [offline_release.py](../tools/offline_release.py), [local_restore.py](../openrf/local_restore.py), [trusted_release.py](../tools/trusted_release.py)

### F04 — Shell, browser, diagnostics and packaging

Phase(s): 0, 15 · Batch R · Partial; essential software work or validation open

- **Observed:** Feature directory, dashboard, self-test, restricted browser and optional Electron shell.
- **Acceptance / disposition:** Authenticated browser journeys including navigation, resource limits, accessibility, offline startup and safe cleanup; reproducible packaging and upgrade; native kiosk acceptance in Phase 21.
- **Source anchors:** [app-settings.js](../openrf/static/app-settings.js), [feature-search.js](../openrf/static/feature-search.js), [overview-layout.js](../openrf/static/overview-layout.js), [browser-workspace.js](../openrf/static/browser-workspace.js), [device_diagnostics.py](../openrf/device_diagnostics.py), [optional_features.py](../openrf/optional_features.py), [storage_inventory.py](../openrf/storage_inventory.py)

### F05 — Observations, sessions and investigation exports

Phase(s): 0, 17 · Batch Q · Partial; essential software work or validation open

- **Observed:** Private local records, survey maps and export paths.
- **Acceptance / disposition:** Round-trip create/search/link/export/delete; preserve receiver vs source provenance and invalid/stale evidence; no guest leakage; test large histories.
- **Source anchors:** [storage.py](../openrf/storage.py), [reports.py](../openrf/reports.py), [history-analysis.js](../openrf/static/history-analysis.js), [survey_map.js](../openrf/static/survey_map.js), [investigations-workspace.mjs](../openrf/static/investigations-workspace.mjs)

### F06 — Wireless and local network discovery

Phase(s): 0, 3 · Batch Q · Partial; essential software work or validation open

- **Observed:** Explicit Linux-visible inventory, channel analysis, diagnostics and history. Explicit Bluetooth file sharing is a separate optional local path.
- **Acceptance / disposition:** Verify no-hardware/unavailable states, time bounds, disconnect, history opt-in; test compatible USB Wi-Fi/BLE on Pi, no Windows monitor-mode claim. Validate authorized file transfer, size limits and cancellation.
- **Source anchors:** [wifi_nmcli.py](../openrf/drivers/wifi_nmcli.py), [ble_bluez.py](../openrf/drivers/ble_bluez.py), [network_inventory.py](../openrf/network_inventory.py), [network_diagnostics.py](../openrf/network_diagnostics.py), [network_history.py](../openrf/network_history.py), [wireless_channels.py](../openrf/wireless_channels.py), [bluetooth_files.py](../openrf/bluetooth_files.py)

### F07 — Maps, routing, GNSS and offline navigation

Phase(s): 0, 4, 5 · Batch P · Partial; essential software work or validation open

- **Observed:** Local map data and explicit providers, route review/follow and GPSd bridge.
- **Acceptance / disposition:** Disconnected real regional routing with installed data, route failure/recovery, downloaded map provenance, stale GPS, re-route and camera overlay uncertainty; verify walking route usability.
- **Source anchors:** [navigation.py](../openrf/navigation.py), [routing.py](../openrf/routing.py), [gnss.py](../openrf/gnss.py), [offline_maps.py](../openrf/offline_maps.py), [vector_maps.py](../openrf/vector_maps.py), [offline_navigation_readiness.py](../openrf/offline_navigation_readiness.py), [navigation.js](../openrf/static/navigation.js)

### F08 — Camera and cellular reference catalogs

Phase(s): 0, 4 · Batch P · Partial; essential software work or validation open

- **Observed:** Explicit imports and reference datasets, coverage compiler; not live detections.
- **Acceptance / disposition:** Interrupt/resume imports and verify integrity, source/date and attribution, large nationwide DB workload, actual availability of datasets, no guaranteed route avoidance.
- **Source anchors:** [camera_catalog.py](../openrf/camera_catalog.py), [camera_jobs.py](../openrf/camera_jobs.py), [national_alpr.py](../openrf/national_alpr.py), [national_traffic.py](../openrf/national_traffic.py), [cellular_catalog.py](../openrf/cellular_catalog.py), [fcc_coverage.py](../openrf/fcc_coverage.py), [coverage_nationwide.py](../openrf/coverage_nationwide.py)

### F09 — Offline calculators and field estimates

Phase(s): 1, 16 · Batch R · Usable bounded core; acceptance open

- **Observed:** Offline standard/scientific, conversions, camping, construction and natural-building calculations with bounded estimate scope.
- **Acceptance / disposition:** Independent numerical/unit fixtures and touch UI; reject impossible inputs, preserve estimate warnings; physical compass/material verification separate.
- **Source anchors:** [field-calculations.js](../openrf/static/field-calculations.js), [field-toolkit.js](../openrf/static/field-toolkit.js), [gnss.py](../openrf/gnss.py), [terrain_hgt.py](../openrf/terrain_hgt.py)

### F10 — Field Journal

Phase(s): 2 · Batch R · Usable bounded core; acceptance open

- **Observed:** Private local entries, links, bounded media, map and explicit export.
- **Acceptance / disposition:** Offline end-to-end create/attach/link/export/reopen/delete, no path escape, backup recovery and physical audio/photo capture.
- **Source anchors:** [field_journal.py](../openrf/field_journal.py), [journal_links.py](../openrf/journal_links.py), [journal_export.py](../openrf/journal_export.py), [field-journal.js](../openrf/static/field-journal.js)

### F11 — Map Intelligence reference layers

Phase(s): 4 · Batch P · Partial; essential software work or validation open

- **Observed:** Offline imports and source status across hazard/facility/reference layers and trails.
- **Acceptance / disposition:** Show missing/stale source distinctly; validate representative data and offline trail downloads; automatic feeds separately authorized, no live claim from snapshots.
- **Source anchors:** [map_intelligence.py](../openrf/map_intelligence.py), [map_intelligence_status.py](../openrf/map_intelligence_status.py), [map_hazards.py](../openrf/map_hazards.py), [offline_trails.py](../openrf/offline_trails.py), [terrain_hgt.py](../openrf/terrain_hgt.py), [map-intelligence.js](../openrf/static/map-intelligence.js)

### F12 — Offline Area Manager

Phase(s): 5 · Batch P · Partial; essential software work or validation open

- **Observed:** Area manifests, estimates, resumable regional raster work and readiness reports.
- **Acceptance / disposition:** Full regional acquisition/resume/cancel/integrity and deletion without harming other packs; offline launch, disk exhaustion, no false readiness.
- **Source anchors:** [offline_area_manager.py](../openrf/offline_area_manager.py), [area_region_presets.py](../openrf/area_region_presets.py), [map_areas.py](../openrf/map_areas.py), [regional_raster_update.py](../openrf/regional_raster_update.py), [area_readiness.py](../openrf/area_readiness.py)

### F13 — Radio propagation

Phase(s): 6 · Batch Q · Usable bounded core; acceptance open

- **Observed:** Terrain, line-of-sight and modeled link-budget tools, not measured coverage.
- **Acceptance / disposition:** Cross-check numerical fixtures and missing terrain; distinguish modeled vs surveyed values, field comparisons later.
- **Source anchors:** [radio_propagation.py](../openrf/radio_propagation.py), [route_elevation.py](../openrf/route_elevation.py), [terrain_hgt.py](../openrf/terrain_hgt.py)

### F14 — Hotspot, sharing and local networking

Phase(s): 7 · Batch C · Partial; essential software work or validation open

- **Observed:** Explicit AP control/readiness, sharing and manual peer-copy foundations. v0.3.167 adds explicitly started participant-only HTTPS listener, reusing bounded guest connection handling; legacy library mode separate.
- **Acceptance / disposition:** Actual guest isolation, authenticated access and constrained resource use on LAN; native AP/HaLow/relay and mesh failover Phase 21, no promise of multi-hop reach.
- **Source anchors:** [field_hotspot.py](../openrf/field_hotspot.py), [field_network.py](../openrf/field_network.py), [wifi_halow.py](../openrf/wifi_halow.py), [halow_diagnostics.py](../openrf/halow_diagnostics.py), [survival_peer_sync.py](../openrf/survival_peer_sync.py), [survival_guest_zim.py](../openrf/survival_guest_zim.py), [guest_pairing.py](../openrf/guest_pairing.py)

### F15 — Automation, inventory, calendar and trip reminders

Phase(s): 8, 16 · Batch K · Partial; essential software work or validation open

- **Observed:** Armed storage checks, persistent local reminders and overdue monitoring.
- **Acceptance / disposition:** Reliable scheduling through restart, sleep/time changes, duplicate suppression and cancellation; link trip/calendar/inventory notifications, explicit device-off limits.
- **Source anchors:** [automation.py](../openrf/automation.py), [automation_scheduler.py](../openrf/automation_scheduler.py), [automation_notifications.py](../openrf/automation_notifications.py), [supply_inventory.py](../openrf/supply_inventory.py), [field_schedule.py](../openrf/field_schedule.py), [trip_planning.py](../openrf/trip_planning.py)

### F16 — Personal Vault

Phase(s): 9 · Batch D · Partial; essential software work or validation open

- **Observed:** Experimental encrypted private records and recovery/rotation. v0.3.172 adds offline backup authentication, strict schema checks and comparison of independently encrypted recovered records; disposable outer archive recovery and rotation tested.
- **Acceptance / disposition:** D3 scoped software checks delivered; independent crypto/security review, rendered-browser and native ARM64/Pi testing, storage durability, KDF calibration and operational acceptance remain open. No freshness or rollback guarantee, no full-disk encryption; disposable data only.
- **Source anchors:** [personal_vault.py](../openrf/personal_vault.py), [vault_crypto.py](../openrf/vault_crypto.py), [vault_records.py](../openrf/vault_records.py), [vault_recovery.py](../openrf/vault_recovery.py)

### F17 — Satellite and digital radio

Phase(s): 10 · Batch N · Hardware/provider-dependent; software gates also open

- **Observed:** Optional SGP4, historical decoder and candidate SBD codec, local draft queue and manual handoff.
- **Acceptance / disposition:** Validate offline engine against known reference; transport adapter with simulated acknowledgments, explicit cost/authorization; real compatible modem/service and RF Phase 21, not monitored SOS.
- **Source anchors:** [satellite_orbit.py](../openrf/satellite_orbit.py), [satellite_passes.py](../openrf/satellite_passes.py), [digital_telemetry.py](../openrf/digital_telemetry.py), [satellite_text.py](../openrf/satellite_text.py), [satellite_queue.py](../openrf/satellite_queue.py), [satellite_checkin.py](../openrf/satellite_checkin.py), [satellite_gateway.py](../openrf/satellite_gateway.py), [satellite_cost.py](../openrf/satellite_cost.py)

### F18 — Device ecosystem and Pocket

Phase(s): 11 · Batch J · Partial; essential software work or validation open

- **Observed:** Local profiles, manual peer cards, pair-key envelopes and historical exchange; not discovery or verified delivery.
- **Acceptance / disposition:** Authenticated opt-in pairing, replay/duplicate rejection, transport and restart-safe queue; distinguish manual transfer and receipt; real Pocket compatibility later.
- **Source anchors:** [device_profile.py](../openrf/device_profile.py), [device_peers.py](../openrf/device_peers.py), [device_messages.py](../openrf/device_messages.py), [device_sync.py](../openrf/device_sync.py), [device_sensors.py](../openrf/device_sensors.py)

### F19 — Hardware and sensors

Phase(s): 12 · Batch N · Hardware/provider-dependent; software gates also open

- **Observed:** Optional typed drivers and telemetry readers, no hardware implied by inventory.
- **Acceptance / disposition:** Capability negotiation, valid/stale/error units/timestamps, safe disconnect and mocked failures; actual sensors, calibration, power and firmware Phase 21.
- **Source anchors:** [hardware.py](../openrf/hardware.py), [hardware_manager.py](../openrf/hardware_manager.py), [sensor_connections.py](../openrf/sensor_connections.py), [expansion.py](../openrf/drivers/expansion.py), [thermal_serial.py](../openrf/thermal_serial.py), [hazard_serial.py](../openrf/hazard_serial.py), [power_serial.py](../openrf/power_serial.py), [hardware_validation.py](../openrf/hardware_validation.py)

### F20 — Universal remote and device control

Phase(s): 12 · Batch N · Hardware/provider-dependent; software gates also open

- **Observed:** Profiles and selected authorized bridge/control scaffolding.
- **Acceptance / disposition:** Owned equipment only; validate explicit pairing and confirmations, fail-safe timeouts and no replay/bypass; actual manufacturer-compatible hardware and safety acceptance later.
- **Source anchors:** [remote_profiles.py](../openrf/remote_profiles.py), [remote_layouts.py](../openrf/remote_layouts.py), [ir_remote.py](../openrf/ir_remote.py), [subghz_pairing.py](../openrf/subghz_pairing.py), [garage_gate.py](../openrf/garage_gate.py), [smart_home.py](../openrf/smart_home.py), [external_controller.py](../openrf/external_controller.py), [wireless_remote.py](../openrf/wireless_remote.py)

### F21 — Vehicle diagnostics

Phase(s): 13 · Batch O · Partial; essential software work or validation open

- **Observed:** Native read-only OBD foundation, configured probes, bounded samples/history.
- **Acceptance / disposition:** Continuous bounded sampling, VIN/multi-frame and reference coverage where supported, reconnect and private export; actual ELM/vehicle compatibility and safety gates.
- **Source anchors:** [protocol.py](../openrf/vehicle_diagnostics/protocol.py), [usb.py](../openrf/vehicle_diagnostics/usb.py), [wireless.py](../openrf/vehicle_diagnostics/wireless.py), [history.py](../openrf/vehicle_diagnostics/history.py), [vehicle-garage.js](../openrf/static/vehicle-garage.js)

### F22 — Animal tracking and RoamRF

Phase(s): 14 · Batch O · Partial; essential software work or validation open

- **Observed:** Native animal data and map layer; manual/polling gateway and safe-zone records.
- **Acceptance / disposition:** Authorized automatic transport with stale/fix provenance and duplicate handling, alerts and map focus, compatible RoamRF exchange; collar firmware and field tests Phase 21.
- **Source anchors:** [positions.py](../openrf/animal_tracking/positions.py), [direct_wifi.py](../openrf/animal_tracking/direct_wifi.py), [gateway.py](../openrf/animal_tracking/gateway.py), [zones.py](../openrf/animal_tracking/zones.py), [animal-tracking.js](../openrf/static/animal-tracking.js), [animal-map.js](../openrf/static/animal-map.js)

### F23 — Platform storage, search and extensibility

Phase(s): 15 · Batch R · Partial; essential software work or validation open

- **Observed:** Bounded private search, storage inventory and experimental source-level SDK.
- **Acceptance / disposition:** Resource and permission regression, real large-data workloads and explicit cleanup; external runtime SDK support deferred until safe boundary defined.
- **Source anchors:** [record_search.py](../openrf/record_search.py), [storage_inventory.py](../openrf/storage_inventory.py), [coverage_manage.py](../openrf/coverage_manage.py), [sdk.py](../openrf/drivers/sdk.py), [feature-search.js](../openrf/static/feature-search.js)

### F24 — Local media and audio arbitration

Phase(s): 16 · Batch L · Partial; essential software work or validation open

- **Observed:** Browser-local file queue, explicit re-selection; no server media library.
- **Acceptance / disposition:** Durable authorized local media catalog, offline playback/error handling, priority audio and no private media exposed to guests; actual codec/device tests.
- **Source anchors:** [field-media.js](../openrf/static/field-media.js)

### F25 — Emergency Medical ID and readiness

Phase(s): 16 · Batch K · Partial; essential software work or validation open

- **Observed:** Local opt-in Medical ID and emergency readiness/records, not monitored dispatch.
- **Acceptance / disposition:** Validate privacy defaults, limited emergency view and revocation; verify local alerts and backup recovery; distinguish sent/queued and no emergency-service guarantee.
- **Source anchors:** [medical_id.py](../openrf/medical_id.py), [emergency_dashboard.py](../openrf/emergency_dashboard.py), [emergency_protocol.py](../openrf/emergency_protocol.py), [emergency_sos.py](../openrf/emergency_sos.py), [emergency_packs.py](../openrf/emergency_packs.py), [emergency_backup.py](../openrf/emergency_backup.py)

### F26 — NOAA/SAME weather warnings

Phase(s): 16 · Batch L · Partial; essential software work or validation open

- **Observed:** Bounded local RTL-FM audio sample and experimental decode, no continuous monitor.
- **Acceptance / disposition:** Long-running receive lifecycle with synthetic known frames, stale/error visibility and audio arbitration; actual NOAA receiver and alarm audibility later.
- **Source anchors:** [weather_same.py](../openrf/weather_same.py), [radio.py](../openrf/radio.py), [weather-same.js](../openrf/static/weather-same.js)

### F27 — Weather, storm/fire and tide references

Phase(s): 0, 16 · Batch L · Partial; essential software work or validation open

- **Observed:** Compatible readings and sessions, on-demand estimates, explicit NOAA station-year downloads.
- **Acceptance / disposition:** Background source-age checks, offline tide cache/station and timezone accuracy, validation against published fixtures; no automatic official warning or navigation safety claim.
- **Source anchors:** [weather.py](../openrf/weather.py), [weather_recording.py](../openrf/weather_recording.py), [weather_ecowitt.py](../openrf/weather_ecowitt.py), [weather_serial.py](../openrf/weather_serial.py), [tide_tables.py](../openrf/tide_tables.py), [weather-storm.js](../openrf/static/weather-storm.js), [weather-tides.js](../openrf/static/weather-tides.js)

### F28 — SDR, spectrum and radio receiver

Phase(s): 0, 17 · Batch Q · Partial; essential software work or validation open

- **Observed:** Bounded rtl_power sweeps and rtl_fm clips; saved baseline comparison and observer location association.
- **Acceptance / disposition:** Receiver identity, units, settings and comparable measurements, cancellation/restart and calibrated hardware checks; no inferred range/direction.
- **Source anchors:** [sdr.py](../openrf/sdr.py), [sdr_capture.py](../openrf/sdr_capture.py), [sdr_survey.py](../openrf/sdr_survey.py), [radio.py](../openrf/radio.py), [spectrum-analysis.js](../openrf/static/spectrum-analysis.js), [sdr-history.js](../openrf/static/sdr-history.js)

### F29 — Bearing, unwanted tracker and Remote ID

Phase(s): 17 · Batch Q · Partial; essential software work or validation open

- **Observed:** Manual authorized beacon bearings, temporary aggregate tracker-marker review, aircraft-only cached sample.
- **Acceptance / disposition:** Validate uncertainty and stale state, authorized fixed beacon and compatible receive hardware, privacy limits and no tracking identities; no safety guarantee.
- **Source anchors:** [rf-bearing.js](../openrf/static/rf-bearing.js), [tracker-safety.js](../openrf/static/tracker-safety.js), [drone-remote-id.js](../openrf/static/drone-remote-id.js), [drone_remote_id.py](../openrf/drivers/drone_remote_id.py)

### F30 — Ham radio, Winlink and study

Phase(s): 0, 17 · Batch M · Partial; essential software work or validation open

- **Observed:** Operating plans, optional CAT/APRS paths, local log and manual Pat handoff, sample study and pool import.
- **Acceptance / disposition:** Complete permitted official pool distribution/versioning; real Pat local handoff/receipt with explicit send, authorized bench PTT/interlocks and receive/audio test; no license or transmission assumption.
- **Source anchors:** [ham_native.py](../openrf/ham_native.py), [ham_operating.py](../openrf/ham_operating.py), [ham_cat.py](../openrf/ham_cat.py), [ham_aprs.py](../openrf/ham_aprs.py), [ham_logbook.py](../openrf/ham_logbook.py), [winlink_mail.py](../openrf/winlink_mail.py), [ham-study.js](../openrf/static/ham-study.js)

### F31 — Mesh messaging and histories

Phase(s): 0, 11, 18 · Batch J · Partial; essential software work or validation open

- **Observed:** Separate optional transport managers and local histories/public directories.
- **Acceptance / disposition:** Test lifecycle, restart, addressing and receipt semantics, bounded queues, reconnect and explicit gateways; real radios and Pocket interoperability later.
- **Source anchors:** [mesh.py](../openrf/mesh.py), [meshcore_radio.py](../openrf/meshcore_radio.py), [reticulum_lan.py](../openrf/reticulum_lan.py), [mesh_history.py](../openrf/mesh_history.py), [reticulum_history.py](../openrf/reticulum_history.py), [mesh_dashboard.py](../openrf/mesh_dashboard.py), [public_mesh.py](../openrf/public_mesh.py)

### F32 — Team check-ins and location sharing

Phase(s): 18 · Batch I · Partial; essential software work or validation open

- **Observed:** Local temporary consent-scoped check-in board without identity or transport.
- **Acceptance / disposition:** Authenticated event/team members, explicit consent expiry/revoke, queue/resync and stale labels; no continuous tracking by default.
- **Source anchors:** [team-checkins.js](../openrf/static/team-checkins.js), [trip_planning.py](../openrf/trip_planning.py)

### F33 — Local voice/video and rooms

Phase(s): 18 · Batch I · Partial; essential software work or validation open

- **Observed:** WebRTC with manual signaling and private small room exchanges.
- **Acceptance / disposition:** Authenticated local invitations and signaling, disconnect/leave cleanup, actual media across two devices, secure context and permission denial; no cloud signaling requirement.
- **Source anchors:** [local-voice.js](../openrf/static/local-voice.js)

### F34 — Offline speech, voice commands, translation

Phase(s): 18 · Batch L · Partial; essential software work or validation open

- **Observed:** Optional local CLIs and bounded manual flows, no proven native inference.
- **Acceptance / disposition:** Validated local pack/model install, disconnected inference, microphone/speaker permissions, reviewed commands and native audio arbitration; no cloud fallback.
- **Source anchors:** [offline_speech.py](../openrf/offline_speech.py), [offline_translation.py](../openrf/offline_translation.py), [offline-speech.js](../openrf/static/offline-speech.js), [offline-translation.js](../openrf/static/offline-translation.js)

### F35 — Survival Library, education and AI

Phase(s): 0, 7 · Batch L · Partial; essential software work or validation open

- **Observed:** Local library/optional readers, model and education integrations.
- **Acceptance / disposition:** Resolve native isolation or disable unsafe path; explicit model/pack install and disconnected reading/inference, no cloud fallback or resource starvation.
- **Source anchors:** [survival_kiwix.py](../openrf/survival_kiwix.py), [kiwix_isolation.py](../openrf/kiwix_isolation.py), [survival_library.py](../openrf/survival_library.py), [survival_models.py](../openrf/survival_models.py), [survival_ai.py](../openrf/survival_ai.py), [survival_education.py](../openrf/survival_education.py), [survival_documents.py](../openrf/survival_documents.py)

### F36 — Surveillance and recording

Phase(s): 0 · Batch N · Hardware/provider-dependent; software gates also open

- **Observed:** Private compatible camera preview, motion clips and scheduling paths.
- **Acceptance / disposition:** Authorized devices, restart and storage limits, stop/release and event timestamps; real camera/codec and motion validation later.
- **Source anchors:** [surveillance.py](../openrf/surveillance.py), [surveillance_recording.py](../openrf/surveillance_recording.py), [surveillance_motion.py](../openrf/surveillance_motion.py), [surveillance_live_motion.py](../openrf/surveillance_live_motion.py), [surveillance_schedules.py](../openrf/surveillance_schedules.py)

### F37 — Camp album, movie polls and games

Phase(s): 19 · Batch F · Partial; essential software work or validation open

- **Observed:** Temporary host-reviewed album, manual movie ballot exchange, board-game rules and manual message exchange. F1 v0.3.178 adds persistent host-reviewed Community post photo attachments with optional JPEG/PNG decode, metadata-stripped JPEG copies, authenticated upload/read/delete, bounded quotas and retention cascade. F2 v0.3.179 adds persistent shared albums with author-controlled contributions, approved-photo references, creator/host removal and manual browser slideshows. F3 v0.3.180 adds host-published persistent polls, one changeable ballot per paired identity and movie candidate publication from Media. F4 v0.3.181 adds bounded authenticated player invitations, consent and manual ORF1 handoff; no automated move transport.
- **Acceptance / disposition:** F1 loopback tests cover photo permission checks, pending visibility, sanitization, persistence, browser multipart upload and deletion/retention; F2 initial album and slideshow implementation requires real mobile usability acceptance; timed playback, video, media backup/export, physical per-identity ballot and host playback acceptance, scoped guest remote controls, invitation usability, authenticated move transport, state/resync, emergency priority and real phone/Pi acceptance remain open; preserve offline standalone tools.
- **Source anchors:** [camp-album.js](../openrf/static/camp-album.js), [field-media.js](../openrf/static/field-media.js), [camp-games.js](../openrf/static/camp-games.js), [community_media.py](../openrf/community_media.py), [guest_pairing.py](../openrf/guest_pairing.py), [community_albums.py](../openrf/community_albums.py), [community_games.py](../openrf/community_games.py)

### F38 — Community feed and private messages

Phase(s): 19, Community · Batch E · Partial; essential software work or validation open

- **Observed:** E1 v0.3.174 adds persistent text posts, explicit per-participant grants and per-session enable, author-only deletion, host moderation, bounded paging and safe browser/API rendering on the isolated HTTPS participant service. E2 v0.3.175 adds bounded comments, per-participant reactions, author post editing, and host comment removal. E3 v0.3.176 adds participant-scoped direct messages, bilateral send blocking and explicit recipient reports for host moderation. E4 v0.3.177 adds a dedicated owner page, shared-only JSON export and paused-only previewed transactional retention.
- **Acceptance / disposition:** E1 live loopback tests cover access, authorship, persistence, paging, limits, deletion and escaping. E2 loopback tests cover additive migration, edits, comment authorization, reactions, restart persistence, cascade and safe forms. E3 loopback tests cover recipient isolation, permission checks, persistence, blocks, reports, quotas and escaped forms. E4 loopback tests cover shared-only export, preview scope and expiry, recent threads and pending report preservation; restorable backup, owner participation, actual device/browser acceptance remain open; no E2EE claim.
- **Source anchors:** [survival_guest_board.py](../openrf/survival_guest_board.py), [survival_guest_portal.py](../openrf/survival_guest_portal.py), [browser_users.py](../openrf/browser_users.py), [camp-games.js](../openrf/static/camp-games.js), [community.py](../openrf/community.py), [guest_pairing.py](../openrf/guest_pairing.py), [survival-library.js](../openrf/static/survival-library.js), [COMMUNITY.md](../docs/COMMUNITY.md), [test_community_v174.py](../tests/test_community_v174.py), [test_community_v175.py](../tests/test_community_v175.py), [community_management.py](../openrf/community_management.py), [community-management.js](../openrf/static/community-management.js), [page-community.html](../tools/frontend_html/page-community.html), [test_community_v177.py](../tests/test_community_v177.py)

### F39 — Group events and shared hikes

Phase(s): Community · Batch G · Partial; essential software work or validation open

- **Observed:** G1 v0.3.183 adds bounded persistent host-published gatherings and hikes with UTC meeting time, meeting text, aggregate RSVPs, participant self RSVP and cancellation on the isolated HTTPS guest service. Private trip/calendar tools remain separate. G2 v0.3.184 adds host-selected imported GPX snapshots, owner Map preview and authorized guest download/JSON; no automatic tracking. G3 v0.3.185 adds host-controlled attendance windows, voluntary arrival/completion/withdrawal and a host-only named roster; no location collection.
- **Acceptance / disposition:** G1 tests cover RSVPs, persistence, cancellation, forgetting and permissions. G2 tests cover route isolation, GPX round-trip, replacement, cancellation and owner HTTP consent; simulated overlay checks. G3 real HTTPS lifecycle, permission and cleanup tests plus owner HTTP and simulated UI checks. Actual map/phone acceptance, route creation from other sources, organizer participation, calendar/reminders and queued sync remain open.
- **Source anchors:** [trip_planning.py](../openrf/trip_planning.py), [field_schedule.py](../openrf/field_schedule.py), [team-checkins.js](../openrf/static/team-checkins.js), [navigation.js](../openrf/static/navigation.js), [community_events.py](../openrf/community_events.py), [test_community_events_v183.py](../tests/test_community_events_v183.py), [test_community_routes_v184.py](../tests/test_community_routes_v184.py), [test_shared_trail_map_v184.js](../tests/test_shared_trail_map_v184.js), [test_community_checkins_v185.py](../tests/test_community_checkins_v185.py), [test_community_checkins_v185.js](../tests/test_community_checkins_v185.js)

### F40 — Guest browser and native Companion (PWA evaluated)

Phase(s): Community · Batch H · Partial; essential software work or validation open

- **Observed:** H1 v0.3.190 reorganizes the isolated paired guest service into a script-free mobile shell with a consistent feed, messages, albums, polls, game invitations, events and sign-out navigation. Guest v1 authenticated capability discovery reports effective Community access and optional photo upload availability. H2 v0.3.191 adds a public-only base profile exported under existing owner authentication and a reference client checking the independently verified leaf, TLS name/validity, exact pin and same-address reconnect before guest credentials. H3 v0.3.192 adds opt-in exact-address, equal-length rate-limited UDP port hints scoped to participant pairing, a certificate-verified same-IP reconnection probe and native architecture boundaries. H4 v0.3.193 adds a Linux reference single-slot event schedule cache with explicit consent, private plaintext storage, exact base/participant scope, pre/post access checks, atomic replacement, expiry and offline stale labels. H5 v0.3.194 extends the scoped cache with separately consented geometry for one hike, strict validation and revision checks across authorized listing/route reads; defines future action synchronization and idempotency protocol without enabling writes. H6 v0.3.195 implements an isolated guest-only RSVP prepare/submit/receipt flow, credential-bound expiring proofs and session epoch, atomic receipt/content/revision changes, bounded ledger and a one-slot private reference intent with explicit send and reconciliation. H7 v0.3.196 publishes 37 operation OpenAPI and 62 generated-model schemas, shared fixtures, separate Flutter source project and CI, unpaired shell and transport/storage boundaries; PWA evaluated, not selected. H8 preview 0.1.1 with base 0.3.196: owner reported Samsung installation, launch, Wi-Fi, successful verification, rejection of an edited pin, pairing and guest API reads. No iPhone result. H8B v0.3.199 saves the guest port after startup and reports endpoint changes. Companion v0.1.2 separates connection, trust, invitation, key storage, authorization and API errors. H8C v0.3.200 and Companion v0.1.3 implement private QR onboarding, permissions, saved communities, manual switching and foreground reconnect. Timers can run up to 24 hours or until stopped.
- **Acceptance / disposition:** Real loopback HTTPS tests cover current grants, suspension, revocation, restart, browser navigation markup, cookie separation and owner-route isolation. Browser layout runner added; physical mobile TLS trust, native Android/iOS clients, discovery, per-base secure credential storage, offline data lifecycle/queues and real-device acceptance remain open. No native app or WAN promise. H2 tests cover strict profile parsing, real TLS pairing/read access, wrong leaf prior to credentials, redirect refusal, restart, recovery, and public-only export. Platform-specific trust and native secure storage remain open. H3 tests exercise real UDP/TLS lifecycle, invalid packets, rate limit, wrong base, expiry, port conflict, owner confirmation and independent guest authorization. Broader discovery, native platform implementation and physical LAN/phone acceptance remain open. H4 verifies real TLS refresh and offline-only reads, denial and revocation, scope, bounds, expiry and private file handling. Native encrypted storage, route geometry lifecycle, retention cleanup scheduling, mutation idempotency and native device acceptance remain open. H5 exercises real pinned HTTPS route refresh, offline-only explicit read, segment/point bounds, revisions and replacement/cancellation/removal, access loss, expiry, tampering, and explicit selection/consent. Server receipt persistence, conflict handling, queue transport, native secure storage, map integration and real phone acceptance remain open. H6 exercises real TLS duplicate and conflicting intent, legacy revisions, concurrent requests, transaction rollback, receipt capacity, lost response reconciliation, denied/recovered credentials, stopped-app restore and epoch restart fencing, and CLI controls. Old epoch receipt lookup deliberately fails closed after restart; general durable queue, receipt continuity across restarts, native platform secure storage and real device acceptance remain open. H7 tests real HTTPS JSON response/schema compatibility and generated model source; native build, actual pinned mobile transport and credential storage remain open. H8 requires Android and iPhone physical acceptance before social development. H8A v0.3.198 moves pairing to Community → Manage, including the Feed setup shortcut and feature search. H8B loopback checks cover busy and changed ports, stored-key restart with a synthetic store, wrong peer, disconnected network and uncertain results. H8C has local integration evidence. H8D physical acceptance is next. Verify stored-key restart, revocation, real peer mismatch, no-WAN and final onboarding on both phones per REMAINING_ROADMAP.md. Remains partial.
- **Source anchors:** [survival_guest_portal.py](../openrf/survival_guest_portal.py), [survival_sharing.py](../openrf/survival_sharing.py), [feature-search.js](../openrf/static/feature-search.js), [guest_mobile.py](../openrf/guest_mobile.py), [guest_pairing.py](../openrf/guest_pairing.py), [GUEST_MOBILE.md](../docs/GUEST_MOBILE.md), [test_guest_mobile_v190.py](../tests/test_guest_mobile_v190.py), [check_guest_mobile_layout.py](../tools/check_guest_mobile_layout.py), [companion_trust.py](../openrf/companion_trust.py), [companion_probe.py](../tools/companion_probe.py), [test_companion_trust_v191.py](../tests/test_companion_trust_v191.py), [test_companion_profile_frontend_v191.js](../tests/test_companion_profile_frontend_v191.js), [COMPANION_TRUST.md](../docs/COMPANION_TRUST.md), [companion_discovery.py](../openrf/companion_discovery.py), [test_companion_discovery_v192.py](../tests/test_companion_discovery_v192.py), [test_companion_discovery_frontend_v192.js](../tests/test_companion_discovery_frontend_v192.js), [COMPANION_DISCOVERY.md](../docs/COMPANION_DISCOVERY.md), [companion_cache.py](../openrf/companion_cache.py), [companion_cache.py](../tools/companion_cache.py), [test_companion_cache_v193.py](../tests/test_companion_cache_v193.py), [COMPANION_CACHE.md](../docs/COMPANION_CACHE.md), [companion_routes.py](../openrf/companion_routes.py), [shared_route_revision.py](../openrf/shared_route_revision.py), [test_companion_routes_v194.py](../tests/test_companion_routes_v194.py), [COMPANION_ROUTE_CACHE.md](../docs/COMPANION_ROUTE_CACHE.md), [COMPANION_ACTION_SYNC.md](../docs/COMPANION_ACTION_SYNC.md), [rsvp_sync.py](../openrf/rsvp_sync.py), [companion_rsvp.py](../openrf/companion_rsvp.py), [companion_rsvp.py](../tools/companion_rsvp.py), [test_companion_rsvp_v195.py](../tests/test_companion_rsvp_v195.py), [COMPANION_RSVP.md](../docs/COMPANION_RSVP.md), [COMPANION_NATIVE_PLAN.md](../docs/COMPANION_NATIVE_PLAN.md), [guest-v1.openapi.json](../docs/api/guest-v1.openapi.json), [guest-v1-fixtures.json](../docs/api/guest-v1-fixtures.json), [generate_guest_dart.py](../tools/generate_guest_dart.py), [test_guest_contract_v196.py](../tests/test_guest_contract_v196.py), [REMAINING_ROADMAP.md](../docs/REMAINING_ROADMAP.md), [community-pairing.js](../openrf/static/community-pairing.js), [community-management.js](../openrf/static/community-management.js), [test_community_pairing_v198.py](../tests/test_community_pairing_v198.py), [test_community_pairing_v198.js](../tests/test_community_pairing_v198.js), [check_community_pairing.py](../tools/check_community_pairing.py), [RELEASE_0.3.198_TESTS.md](../docs/RELEASE_0.3.198_TESTS.md), [PAIRING_CONNECTION.md](../docs/PAIRING_CONNECTION.md), [test_pairing_endpoint_v199.py](../tests/test_pairing_endpoint_v199.py), [test_community_pairing_v199.js](../tests/test_community_pairing_v199.js), [RELEASE_0.3.199_TESTS.md](../docs/RELEASE_0.3.199_TESTS.md), [test_companion_invite_v200.py](../tests/test_companion_invite_v200.py), [RELEASE_0.3.200_TESTS.md](../docs/RELEASE_0.3.200_TESTS.md)

### F41 — Explicitly postponed optional expansion

Phase(s): 0, 16, 19 · Batch S · Explicitly deferred optional work

- **Observed:** Owner deferred species recognition, general hotspot party games, global operating mode and other listed optional expansion.
- **Acceptance / disposition:** Retain explicit deferrals and owner review; do not silently convert them into prerequisites or remove existing standalone games.
- **Source anchors:** [FIELD_EXPANSION_ROADMAP.md](../docs/FIELD_EXPANSION_ROADMAP.md), [EXPANSION_ROADMAP.md](../docs/EXPANSION_ROADMAP.md)

## Evidence and gate policy

For each completion patch, update the corresponding group with the narrower implemented behavior and actual release-test evidence, record unresolved gates individually, and retain the baseline audit history. Do not infer operational acceptance from this register, a file name, or a passing unit test. Check privacy, storage migration, offline startup, failure/recovery and resource limits for every changed workflow. Real native hardware, providers, Windows installer and independent review are separate acceptance gates.

Reference registers: [foundation acceptance](PHASE_0P_ACCEPTANCE.md), [prior maturity assessment](RECENT_FEATURE_MATURITY.md), [expansion roadmap](../ROADMAP.md), [device security](DEVICE_SECURITY_PLAN.md), [API inventory](API_ROUTES.md), [vehicle hardware](VEHICLE_HARDWARE_ACCEPTANCE.md), [animal tracking acceptance](ANIMAL_TRACKING_ACCEPTANCE.md), [ham hardware](HAM_HARDWARE_VALIDATION.md), [survival library validation](SURVIVAL_LIBRARY_VALIDATION.md), [completion plan](FEATURE_COMPLETION_PLAN.md).

Canonical planning data: [FEATURE_COMPLETION_REGISTER.json](FEATURE_COMPLETION_REGISTER.json). Run `python3 tools/check_feature_completion.py` to detect missing source anchors or drift in the page/route/phase coverage; use `--write` after reviewed register edits. The checker does not execute the features or validate their behavioral claims.
