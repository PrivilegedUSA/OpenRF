# OpenRF v0.3.103 — Phase 14D

Base v0.3.102. [Integration details](ROAMRF_INTEGRATION.md).

## Scope

Existing-map vector/raster overlay, opt-in visibility, filter, periodic refresh and battery reports. Additive latest telemetry table; independent GPS/telemetry times. No separate map, history, alerts, safe zones, encrypted storage or verified physical identity. GPS freshness 180 s, battery 900 s; display ages at snapshot. No physical receiver, installed Windows, GitHub CI, actual rendered browser, installed wheel or coverage certification.

## Validation

Focused animal Python and mocked JavaScript tests passed.

- Python 3.13.5 and Node 22.16.0. Full Python inventory in eight parallel groups: 1,686 tests, 1,683 passed, 3 skipped, zero failures/errors. Eleven focused animal tests separately passed. All 296 JavaScript regression suites passed, including mock marker lifecycle/renderer replacement, filter, disabled-state requests, obsolete response and failure cleanup.
- 562 Python sources compiled and passed best-effort Python 3.11 grammar checks; generated frontend HTML/runtime, release identifiers, route inventory, changed JavaScript syntax and 1,341 documentation links checked successfully.
- Synthetic upgrade from v0.3.102: 14 snapshot sections and six databases at each of three stages; two verified restarts. Targeted tests separately verify telemetry persistence, conflict and assignment retirement. Windows updater not executed.
- Complete deterministic builder, archive verification and prior managed path preservation (1,575 actual prior paths; no missing paths). No new third-party dependency or automatic network sharing.

Changed functional files: `openrf/animal_tracking/telemetry.py`, `profiles.py`, `openrf/mesh.py`, `openrf/server.py`, `openrf/static/animal-map.js`, `animal-tracking.js`, `app.js`, `app.css`, `raster-map-workspace.mjs`, generated navigation runtime and HTML, static manifest and frontend HTML/script registrations. New Python and JavaScript regression files `test_animal_telemetry_v3103.py` and `test_animal_map_v3103.js`. Roadmap, changelog, README and synchronized version markers updated.

The map uses existing authenticated profiles snapshot API and a new `map_available` indicator; `tracking_available` remains false for continuous history. Polling pauses when the map/page is hidden. Position/telemetry age labels reflect the last refresh, not proof of direct live contact. Device metrics with no timestamp are not accepted. Standalone RoamRF unchanged. Initial editing indentation error was corrected before the successful regression run.
