# Phase 0I — Optional feature modules

## v0.2.314: startup registry and dependency isolation

The existing `create_server` startup sequence now uses `OptionalFeatures` for seven service records. No external plugin loading, package installation, service start from HTTP, or arbitrary import names are permitted. A factory is called only once during startup and only after its dependencies have initialized. Existing server attribute names and `server_close` ownership are retained.

| Feature ID | Dependencies | Startup disable supported |
|---|---|---|
| `mesh_history` | none | yes |
| `mesh_monitor` | `mesh_history` | indirectly |
| `survival_library` | none (index + reader constructed together) | no |
| `survival_education` | none | yes |
| `survival_migration` | `survival_library` | yes |
| `survival_catalog` | `survival_library` | yes |
| `survival_downloads` | `survival_library`, `survival_catalog` | yes |

Default startup is unchanged: no features are disabled unless the operator explicitly requests it. The allowlisted `OPENRF_DISABLED_FEATURES` environment variable accepts comma-separated IDs from the five supported names; unknown names reject startup. For example, from the project root:

```sh
OPENRF_DISABLED_FEATURES=mesh_history,survival_education python3 -m openrf
```

Stop the app and restart normally to restore the default. Disabling mesh history affects node-dashboard history and its collector, not mesh messaging or its separate message history. Disabling the catalog also prevents the downloads manager from initializing. Disabling downloads does not disable the catalog or remove existing archives. The library's existing native Kiwix security policy remains separate. Disabling education prevents OpenRF's education management operations, not a separately running Kolibri service. This is a startup configuration, not a security sandbox or a promise to reduce memory by a measured amount. No persisted setting or data migration is introduced.

`GET /api/device/features` is a read-only private API guarded by the same login and origin checks as the existing device APIs. It returns `initialized`, `disabled`, `dependency_unavailable` (with `blocked_by`), or `unavailable`. These states describe startup initialization only, not hardware readiness, working native software, current runtime health, or a live sensor reading. No internal paths or exception messages are returned. Expected environmental errors (OSError, ValueError, sqlite3.Error, ImportError) in these factories are isolated; unexpected exceptions such as TypeError/RuntimeError propagate. Core service initialization is unchanged. A failed mesh monitor initialization may leave history storage available with a dashboard history error rather than a fictitious active collector.

## Remaining work / boundaries

- This is the first 0I batch, not a comprehensive plugin framework. Existing module-level imports and service shutdown order are retained. In later 0I work, inventory additional features and distinguish mandatory local services from optional ones, evaluate safe lazy imports and optional native dependency capabilities, and consider an authenticated UI status display.
- The sharing manager remains coupled to safe library storage changes; do not disable it independently without changing those contracts. Disabled modules retain their existing pages with unavailable responses rather than removing navigation.
- The existing catalog refresh worker has no explicit close contract; include in remaining lifecycle review. No claims that all workers, third-party daemons, or active jobs can be stopped by disabling a module. No runtime toggling.
- User approved moving into 0I with 0H residual validation open. The two intermittent SQLite warnings, cooperative shutdown limitations, actual native Kiwix authentication, Electron/browser security and hardware validation remain tracked in 0G/0H and later validation phases.

## v0.2.315: independent reference services

Five additional records extend the registry to twelve services, with ten allowlisted disable IDs. All five new factories defer their direct imports until initialization; shared modules can still be imported transitively, and initialized services are not lazy on first HTTP access. No runtime switching.

| Feature ID | Dependencies | Startup disable supported |
|---|---|---|
| `public_mesh` (MeshCore public directory) | none | yes |
| `public_meshtastic` | none | yes |
| `public_reticulum` | none | yes |
| `cellular_catalog` | none | yes |
| `coverage_transfers` | `cellular_catalog` | yes |

Example: `OPENRF_DISABLED_FEATURES=public_mesh,public_meshtastic,public_reticulum,coverage_transfers python3 -m openrf`. This skips the public directories and coverage queue construction while retaining private messaging, map rendering, local cellular reference data and the coverage inventory. Disabling `cellular_catalog` also blocks `coverage_transfers`, including read access to cellular overlays and coverage inventory through the app. No cached data is deleted. Restart without the setting to restore availability. All affected registered HTTP routes return 503 for unavailable services after existing authentication/origin checks; early POST handlers reject before consuming the request payload. Existing pages remain visible; no new UI controls.

### Service inventory and remaining classification

- Core mandatory startup: repository, recovery lock, authentication, local router/static UI, core observation/scan state, map directories and locks, emergency and weather stores. Keep current mandatory behavior pending analysis of callers and shared database initialization.
- Registered optional services: the twelve records above and in the v0.2.314 table. Library index and reader remain inseparable at this stage; sharing remains coupled to safe migration.
- Remaining unregistered groups: surveillance store/recording/preview/motion/schedules; SDR/radio/Ham scan/APRS/audio/live; weather receiver/recorder/serial receipts; mesh transports and snapshot coordinator; Bluetooth files/hotspot; regional/national camera jobs; topo/trip downloads; breadcrumbs and trail store. These retain current startup behavior. Assess shared serial/receiver locks, status aggregation, and shutdown producer dependencies before optionalizing them.
- Native binary and SDK readiness is distinct from factory initialization. Keep existing capability checks; a registered state does not assert live RF, cameras or running native software.
- Cellular catalog refresh has an existing untracked background worker, analogous to the library catalog; no new worker lifetime guarantees are claimed. Preserve those as 0H follow-ups, including the intermittent SQLite warnings. Do not treat disable-at-startup as a stop mechanism.


## v0.2.316: receiver and Bluetooth service availability

Eight additional startup records, twenty total (eighteen disable IDs). No module-level import laziness claimed for this batch; server imports retain existing test and compatibility bindings. Factory construction is skipped when disabled; expected factory failures are isolated as before.

| Feature ID | Dependencies | Scope |
|---|---|---|
| `sdr_captures` | none | Spectrum sweep, saved capture listing/export/delete and survey sites |
| `weather_receiver` | none | rtl_433 receiver only |
| `radio_receiver` | none | RTL-SDR audio receiver |
| `ham_scan` | `radio_receiver` | Channel scan |
| `ham_aprs` | none | APRS receiver and import |
| `ham_audio` | none | External short audio captures |
| `ham_live` | none | External live receive audio |
| `bluetooth_file_manager` | none | Explicit Bluetooth file transfers |

All are enabled by default. Example: `OPENRF_DISABLED_FEATURES=sdr_captures,weather_receiver,bluetooth_file_manager python3 -m openrf`. Restart normally to enable them. Disabled SDR capture history is inaccessible through that service while disabled but not deleted. Weather history, manual readings, serial weather, radio profiles, APRS drafts, CAT and Bluetooth radio snapshots, BLE scans, hardware inventory and messaging are independent of the listed disable flags. This is not a hardware access sandbox. Other software may still access radios.

The owned route handlers explicitly reject absent services with HTTP 503 and `feature_unavailable` after authentication/origin validation. Existing receiver arbitration locks and busy checks remain in place; an absent manager cannot have a running managed operation, which does not mean the hardware is free from external processes. `/api/meta` retains its `scan_active` boolean for the managed sweep. No runtime toggles; no new native dependencies. App Settings has an explicit Check modules button, showing startup state and blocked dependencies from the existing authenticated endpoint. No startup fetch or hardware scan is added. Native runtime/physical testing remains open. Next 0I batch: inventory surveillance and transport dependencies, preserve core access and consider remaining job managers. Deferred 0G/0H items remain unchanged.

## v0.2.317: surveillance and map/camera download services

Eleven additional records bring the registry to 31 services and 24 allowlisted disable IDs. Six surveillance services use a common disable root (`surveillance_store`); the preview and recording services depend on it, motion services depend on recording, and schedules initialize only after both motion services and recording initialize. Factories register separately so already-created managers remain owned by normal server shutdown if a later constructor fails. The five independent download/import managers are `topo_jobs`, `trip_map_jobs`, `camera_import_manager`, `national_alpr_manager`, and `national_traffic_manager`.

Example: `OPENRF_DISABLED_FEATURES=surveillance_store,topo_jobs,trip_map_jobs python3 -m openrf`. All services remain enabled by default. Disabled surveillance does not delete camera configurations or recordings, but their management and playback routes are unavailable while disabled; passive USB device enumeration remains available. A partial surveillance failure may leave individual independent API operations available while the aggregate surveillance overview returns 503. Map viewing, imports, area plans, trip estimates and stored traffic-camera data remain available independently of the download workers. The combined nationwide update requires both download managers; individual updates remain available when their own manager is initialized. Map inventory explicitly reports download availability. Disabled early upload handlers reject before reading the payload; authentication and origin checks retain priority.

No dynamic switching, new dependencies, measured memory savings or changed database schemas. Mesh transport optionalization is deferred: emergency inbox/outbox and USB weather/serial ownership need explicit unavailable-transport handling before any transport is disabled. Native hardware/browser testing and prior 0G/0H validation remain open.

## v0.2.318: independent mesh transports

Three additional startup records: `mesh_manager` (Meshtastic), `meshcore_manager` (MeshCore), `reticulum_manager` (Reticulum). The registry now contains 34 records and 27 allowlisted disable IDs. All enabled by default. Example: `OPENRF_DISABLED_FEATURES=mesh_manager,meshcore_manager,reticulum_manager python3 -m openrf`. Restart normally to restore availability. Existing private message data and configurations remain on disk, but transport-specific history and management routes are unavailable while their manager is disabled. No native daemon or external application is stopped by this policy.

- Individual transport routes return authenticated 503 (`feature_unavailable`) when their manager is absent. Public directories, passive RNode readiness, mesh inventory and history remain independent. The aggregate dashboard reports unknown counts for unavailable transports, not a measured empty network. Connection status exposes startup availability separately from hardware capability.
- Emergency local drafts, check-ins, inbox review, queue creation and saved send attempts remain usable. Inbox import explicitly lists unavailable transports; handoff rejects an absent transport before sending. The queued send claim atomically filters by available transport, so a disabled transport leaves the item ready locally with no send attempt or automatic retry. The other available transport can still be used explicitly.
- Shared USB ownership and receiver locks remain mandatory. Missing managers have no OpenRF-managed port reservation; existing active and STOPPING reservations remain protected. This is not proof of external device availability. Existing status and port inventory do not actively probe hardware.
- Remaining shared startup services: repository, authentication, recovery lock, HTTP router, scan receipts and locks, map paths/locks, emergency and weather stores, weather serial receipts and recorder, breadcrumbs and trails, hotspot manager, library sharing, and mesh snapshot coordinator. These intentionally retain current construction semantics for their core/shared-data or cleanup contracts; the registry is not a full plugin framework. Their readiness and runtime behavior remain distinct from startup availability. No measured memory savings or lazy imports claimed for this batch. Full regression, physical hardware and browser/native validation remain outstanding; earlier 0G/0H deferred issues unchanged.


## v0.2.319: final registry audit

The 34 existing registration records and 27 configurable IDs remain unchanged. Registry registration is startup-only and is sealed after initialization. Every claim of server attributes is checked as a group before mutation, so conflicting names cannot overwrite core or previously registered services. Sealing verifies every disable ID is actually registered. These are programming-error safeguards: expected environmental constructor failures still produce unavailable states, while broken registry configuration fails startup. Existing dependency ordering, authentication and read-only status responses are unchanged.

The independent-disable matrix launches a default server and then one server for each of the 27 disable IDs with separate temporary databases, checking exact startup states and transitive dependency blockers, preservation of core stores and authentication, and successful cleanup. Existing all-disabled and HTTP route tests remain in the suite. These tests establish software initialization behavior, not physical hardware availability or live communication.

Core/shared services listed in the v0.2.318 section remain intentionally non-configurable. Further runtime plugin switching, lazy imports for the remaining modules, memory/power measurement, and per-feature browser lifecycle verification are outside this startup-only implementation. Deferred native Kiwix authentication, Electron/browser security, blocked-operation cleanup and intermittent SQLite warnings remain tracked in 0G/0H; no claim of target hardware validation.
