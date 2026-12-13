# OpenRF v0.3.143 — Phase 17C

Initial experimental on-demand Bluetooth tracker marker review. See [guide](TRACKER_SAFETY.md). Next: 17D Drone Remote ID. No new API, mandatory dependency, database migration or scan scheduler.

## Local validation

- Prior v0.3.142 release verified using the existing complete release validator (1,807 entries).
- 23 focused Python tests and 35 subtests passed: synthetic BlueZ marker and discovery tests, existing BLE HTTP/receipt tests, frontend HTML, static-resource checks, version synchronization and release history. 623 Python source files compiled with the best-effort Python 3.11 grammar check. API inventory and 1,676 local documentation links checked.
- All 328 JavaScript test files passed, including review opt-in, invalid/failed responses, repeated marker results, single-use in-flight tokens, count cap, expiry and privacy clearing. The initial run stopped at a source-function hash assertion for the intentionally changed page navigation function; updated the two affected function expectations (showPage and scanBleOnce) and reran all JavaScript test files successfully.
- 16 isolated Chromium layout checks passed (1280×800 touch and mouse, 1920×1080 mouse, 390×700 touch; each with all four themes). Exercised the actual scan callback with synthetic API responses, repeated marker reminder, negative and failed responses, clear and stop. No live Bluetooth scanning or full authenticated browser acceptance.
- Synthetic upgrade from v0.3.142 preserved 14 snapshot sections and six SQLite databases across two restarts. Windows updater not executed.
- Release gates: deterministic build, complete ZIP verification including CRC and manifest, previous archive entry preservation. No official signing key or physical receiver validation.

## Scope and outstanding acceptance

The marker is a BlueZ-reported property key, not verified fresh over-the-air payload data. The draft protocol is not final. Repeated results cannot establish same accessory, owner absence, movement, or malicious intent. Other trackers and output formats may be missed; no comprehensive detection guarantee. The private review uses only aggregate results, at most 12 per review and a 30-minute browser-clock window, and clears on navigation away, explicit stop or reload. Existing ordinary BLE survey data and its opt-in save actions remain unchanged. No sound triggering, pairing, address correlation, location collection, export, persistent alerts or background scan loop. Full Python regression, actual Bluetooth hardware and real accessory interoperability, Windows installation, GitHub CI, independent review and Raspberry Pi performance remain unverified.

Feature files: `openrf/drivers/ble_bluez.py`, `openrf/static/tracker-safety.js`, `openrf/static/scan-capture-workspace.mjs`, `openrf/static/application-shell-workspace.mjs`, `tools/frontend_html/page-scanner.html`, static-resource/script registries and generated frontend. Added `tests/test_tracker_safety_v3143.py`, `tests/test_tracker_safety_v3143.js`, `tools/check_tracker_safety_layout.py`. Updated release identifiers, documentation, roadmap and source-function regression expectations.
