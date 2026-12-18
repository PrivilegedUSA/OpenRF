# OpenRF documentation index

**December 18 checkpoint.** [H8B](PAIRING_CONNECTION.md) adds a saved HTTPS port in **Community → Manage → Participants & Pairing** and connection diagnostics in Companion v0.1.2. The [remaining roadmap](REMAINING_ROADMAP.md) places QR enrollment and returning guests next, then real-phone acceptance.

Start with the [project README](../README.md), [roadmap](../ROADMAP.md), [feature inventory](FEATURE_INVENTORY.md), and [changelog](../CHANGELOG.md). The [release validation index](releases/README.md) locates all version-specific `RELEASE_*_TESTS.md` records; their limitations apply to their release. Use current source and the latest record rather than treating old instructions as current.

| Topic | Guides |
|---|---|
| Developer and contributor | [Contributor guide](../CONTRIBUTING.md), [development](DEVELOPMENT.md), [private API](API.md), [route inventory](API_ROUTES.md), [drivers](DRIVER_DEVELOPMENT.md) |
| Data and dependencies | [Backup and troubleshooting](BACKUP_AND_TROUBLESHOOTING.md), [dependency and redistribution inventory](DEPENDENCIES.md) |
| Architecture | [Current overview](ARCHITECTURE.md), [historical decisions](ARCHITECTURE_HISTORY.md), [route migration](ROUTE_MIGRATION.md), [frontend migration](FRONTEND_MIGRATION.md), [state ownership](PHASE_0F_STATE_OWNERSHIP.md) |
| Security and lifecycle | [Security](PHASE_0G_SECURITY.md), [resource audit](PHASE_0H_RESOURCE_AUDIT.md), [optional services](PHASE_0I_OPTIONAL_FEATURES.md) |
| Packaging/testing | [Bundle format](../BUNDLE_FORMAT.md), [packaging](PHASE_0J_PACKAGING.md), [browser and coverage](PHASE_0K_BROWSER_COVERAGE.md), [performance benchmarks](PHASE_0M_PERFORMANCE.md), [release validation](PHASE_0N_RELEASE_VALIDATION.md), [Phase 0 completion assessment](PHASE_0_COMPLETION.md), [desktop and Pi](NATIVE_BROWSER_PI.md) |
| Maps and navigation | [Offline maps](OFFLINE_MAPS.md), [tile imports](TILE_ZIP_IMPORT.md), [Valhalla](LOCAL_VALHALLA_WSL.md), [routing regions](VALHALLA_ROUTING_REGIONS.md) |
| Cellular data | [Reference](CELLULAR_REFERENCE.md), [FCC nationwide](FCC_NATIONWIDE.md), [compiler](FCC_COVERAGE_COMPILER.md), [downloads](COVERAGE_DOWNLOADS.md), [distribution](COVERAGE_DISTRIBUTION.md) |
| Messaging and network | [Meshtastic](MESHTASTIC_SETUP.md), [MeshCore](MESHCORE_INTEGRATION_PLAN.md), [Reticulum](RETICULUM_LAN_AND_REPOSITORIES.md), [Wi-Fi driver](NATIVE_WIFI_DRIVER.md), [Bluetooth sharing](BLUETOOTH_FILE_SHARING.md) |
| Radio and hardware | [Sensor connections](SENSOR_CONNECTIONS.md), [USB protocol](USB_SERIAL_PROTOCOL.md), [Ham radio](AMATEUR_RADIO_ROADMAP.md), [Logbook](HAM_LOGBOOK.md), [Exam and Morse](HAM_STUDY.md), [CAT](HAM_CAT.md), [APRS](HAM_APRS.md), [operating](HAM_OPERATING.md), [hardware validation](HAM_HARDWARE_VALIDATION.md), [radar roadmap](RADAR_RECEIVER_ROADMAP.md) |
| Emergency and field tools | [Survival Library](SURVIVAL_LIBRARY.md), [library validation](SURVIVAL_LIBRARY_VALIDATION.md), [emergency roadmap](EMERGENCY_AND_BROADCAST_ROADMAP.md), [Field Toolkit](FIELD_TOOLKIT.md) |
| Plans and legal | [Phase 0](PHASE_0_ROADMAP.md), [expansion](EXPANSION_ROADMAP.md), [third-party notices](THIRD_PARTY.md), [map attribution](OPENRF_MAP_STYLE_NOTICES.md), [legacy Android](../legacy/README.md) |

The historical [README snapshot](../README_HISTORY.md) includes detailed release-era feature descriptions. Preserve it and release records; they are not a substitute for the current feature inventory.

- [Phase 0P external review remediation](PHASE_0P_EXTERNAL_REVIEW.md): historical eight-batch extension and finding disposition.
- [v0.3.0 foundation milestone](RELEASE_0.3.0_TESTS.md): scoped acceptance, current release checks and next development phase.

- [Field Journal](FIELD_JOURNAL.md): local notes, categories, tags, private API and Phase 2 plan.

- [Network Toolkit](NETWORK_TOOLKIT.md): passive local interfaces, IP addresses, routes and resolver inventory; Phase 3 plan.

- [Radio Propagation](RADIO_PROPAGATION.md): local radio-path terrain sampling, sampled clearance, link budget, discrete coverage visualization and Phase 6 roadmap.
- [Offline Area Manager](OFFLINE_AREA_MANAGER.md): regional pack planning, offline US state/county presets, metadata comparison and Phase 5 roadmap.
- [Map Intelligence](MAP_INTELLIGENCE.md): offline reference layers, amateur repeaters and Phase 4 plan.

- [Off-Grid Information & Networking](OFF_GRID_NETWORKING.md): hotspot operation, private guest service boundaries, native acceptance and Phase 7 plan.

- [Automation and notifications](AUTOMATION.md): local rule definitions, typed percentage conditions, simulated event previews, private notification inbox, recurring storage checks, opt-in storage warnings with suppression, bounded check history and outstanding live-adapter validation.

- [Personal Vault](PERSONAL_VAULT.md): Phase 9 threat model, internal authenticated envelope and remaining storage/locking/security gates.

- [OpenAutoDiag integration](OPENAUTODIAG_INTEGRATION.md): Phase 13 source review, read-only protocol foundation, licensing gate and planned batches.

- [Native Animal Tracking & RoamRF Interoperability (Phase 14)](ROAMRF_INTEGRATION.md)

- [Animal Tracking integration and physical acceptance](ANIMAL_TRACKING_ACCEPTANCE.md): Phase 14 software closure, hardware test register and outstanding interoperability gates.

- [Offline Release Updates](OFFLINE_RELEASE_UPDATES.md): detached signature verification, trust and manual staging.
- [Experimental expansion SDK (15L)](PLUGIN_SDK.md): versioned inert manifests and synthetic fixture.
- [Unified offline readiness (15M)](PLATFORM_IMPROVEMENTS.md#15m--unified-offline-readiness-v03126): explicit local inventory and historical checklist summary.
- [Platform Improvements (Phase 15)](PLATFORM_IMPROVEMENTS.md): current-platform audit and ordered implementation batches.

- [Offline translation](OFFLINE_TRANSLATION.md): built-in phrases and optional local translation.
- [Recent feature maturity](RECENT_FEATURE_MATURITY.md): documentation-based assessment of Phases 16–18.
- [Reviewed voice commands and spoken responses](VOICE_COMMANDS.md): restricted workspace shortcuts, clock/battery status and explicitly requested local speech.
- [Offline speech recognition](OFFLINE_SPEECH.md): optional local engine, bounded authorized microphone samples and review-only transcription.
- [Local voice and video calls](LOCAL_VOICE.md): experimental manual pairing over trusted local IP, optional explicitly authorized video and bounded private group rooms.
- [Team check-ins](TEAM_CHECKINS.md): temporary consent-scoped local map reports and agreed meeting points.
- [Device Security & User Management plan](DEVICE_SECURITY_PLAN.md): approved after Phase 19, before Phase 20.
- [Approved remaining roadmap (Phases 16–21)](FIELD_EXPANSION_ROADMAP.md): planned everyday tools, RF, communication, camp features, review, hardware and deferred expansion.

- [Offline tide tables](OFFLINE_TIDE_TABLES.md) — NOAA predictions and local station-year packs.

- [Bluetooth unwanted-tracker safety review](TRACKER_SAFETY.md): experimental on-demand aggregate marker checks.
- [Authorized beacon bearing exercises](RF_BEARING.md): manual observations and conditional overlap on the existing map.
- [RF baseline comparisons](RF_BASELINE.md): strict recorded sweep comparisons and limits.

- [Winlink radio email](WINLINK_MAIL.md): private local mailbox and manual Pat handoff.
- [Drone Remote ID](DRONE_REMOTE_ID.md): experimental aircraft-only legacy BLE samples and temporary map overlay.

- [Camp movie night (19B)](CAMP_MOVIE_NIGHT.md): local video candidates, guest-board ballot posts and host-controlled shared-screen playback.
- [Camp album & slideshow (19A)](CAMP_ALBUM.md): temporary host-reviewed photos, local clip preview and explicit album export/import; no guest uploads yet.
- [Feature Completion & Integration](FEATURE_COMPLETION_PLAN.md): approved work before Phase 20.
- [Module maturity audit](FEATURE_COMPLETION_AUDIT.md): source-grounded requirement groups, acceptance gates and proposed completion sequence.

- [Camp games](CAMP_GAMES.md): initial chess and tic-tac-toe, manual direct-message exchange and explicit saves.

- [Community](COMMUNITY.md), [guest pairing](GUEST_PAIRING.md) and [mobile guest/Companion foundation](GUEST_MOBILE.md): isolated local HTTPS participant access and client contract.

- [Native Companion plan and shared guest API](COMPANION_NATIVE_PLAN.md): H7 Flutter foundation, separate source release, physical trust and Android-first gates.

- [Companion trust and reference client](COMPANION_TRUST.md): H2 public connection profile, explicit pin verification and same-identity reconnect.

- [Companion selected hike cache](COMPANION_ROUTE_CACHE.md): separately consented unverified offline route geometry and current-revision checks.
- [Companion explicit RSVP receipts](COMPANION_RSVP.md): session-fenced, atomic RSVP synchronization and conservative unknown-outcome reconciliation.
- [Companion action synchronization design](COMPANION_ACTION_SYNC.md): planned idempotency, authorization, uncertainty and conflict boundaries.
- [Companion offline event cache](COMPANION_CACHE.md): bounded, optional, private reference snapshots and explicit refresh/read/clear.
- [Companion discovery and architecture](COMPANION_DISCOVERY.md): per-session remembered-base port hints and certificate-verified reconnection.
