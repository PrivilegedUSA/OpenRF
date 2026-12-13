# OpenRF v0.3.144 — Phase 17D

Initial experimental aircraft-only BLE Remote ID sampling and existing-map layer. See [guide](DRONE_REMOTE_ID.md). Next: 17E Winlink radio email. No new endpoint, mandatory dependency, database migration, background service or recording. Physical reception and full Python regression not established.

## Local validation

- Previous v0.3.143 complete archive verified (1,813 entries).
- 30 focused Python tests and 19 subtests passed, including eight new synthetic decoder/driver/request-mode tests, existing BLE HTTP/receipt tests, tracker safety, generated frontend, startup HTTP dependency graph, static resources and release version consistency. 626 Python source files compiled and passed the best-effort Python 3.11 grammar check. API inventory and 1,683 local documentation links checked.
- All 329 JavaScript test files passed, including response validation, unknown values, timestamp rejection and field allowlisting. Updated the expected source-function hash for the intentional page navigation privacy-clear hook.
- All 16 isolated Chromium viewport/theme checks passed, using synthetic responses and vector/raster adapter fixtures, including opt-in, clear, empty and failed results, aircraft-only map overlay and leaving the workspace. Not a full authenticated browser run or real MapLibre rendering test.
- Synthetic upgrade from v0.3.143 preserved 14 snapshot sections and six SQLite databases across two verified restarts; Windows updater not executed.
- Release gates: deterministic build, complete archive validation including CRC and manifest, previous archive entry preservation. No official release signing key.

## Remaining acceptance

BlueZ discovery is receive-oriented, but the controller may transmit standard scan requests. The parser only handles supported legacy BLE Location properties, not verified raw over-air captures, Wi-Fi, extended messages, aircraft identity or alerts. The two-minute browser display window is measured from retrieval, not transmission. No pilot/operator coordinates, movement histories, automatic scans, persistent records, exports or forwarding. The display is not a flight safety system; no negative sample establishes absence. Full Python regression, real Remote ID broadcasts, actual receiver and map rendering, full authenticated browser acceptance, Windows installation, GitHub CI, independent security review and Raspberry Pi performance remain unverified.

Feature files: `openrf/drivers/drone_remote_id.py`, `openrf/drivers/ble_bluez.py`, `openrf/routes/hardware.py`, `openrf/static/drone-remote-id.js`, `openrf/static/app.js`, `openrf/static/application-shell-workspace.mjs`, `openrf/static/raster-map-workspace.mjs`, scanner and map HTML fragments, static-resource and script inventories, generated runtime and HTML. Added decoder, request-mode and frontend tests and isolated layout harness. Updated roadmap, release metadata and documentation. No new mandatory dependency or migration.
