# OpenRF v0.3.85 — Phase 12K

Base v0.3.84. Experimental smart-home consumer-lamp bridge interface; no native Zigbee/Z-Wave/Matter/Home Assistant integration.

## Changed files

- `openrf/smart_home.py`, `openrf/wireless_remote.py`: shared bounded serial request logic, isolated protocol and profile selection.
- `openrf/routes/hardware.py`, `openrf/router.py`, `openrf/drivers/expansion.py`: authenticated endpoint, size limit, metadata.
- `tools/frontend_html/page-hardware.html`, `openrf/static/remote-profiles.js`, generated HTML: dedicated smart-home panel using shared isolated UI logic.
- `tests/test_smart_home_v385.py`, `tests/test_smart_home_v385.js`, `tests/test_router.py`: mocked transport, request boundary, UI and route-count tests.
- Version, API inventory, README, changelog, roadmap and release records.

## Manual testing

Hardware → Remotes: create a smart-home profile, refresh setup, select a compatible configured bridge and enter non-secret IDs, choose the configured transport, select status/on/off, confirm one operation. Without compatible firmware expect failure, not simulated success. Check actual lamp independently; no automatic retries. The controller must enforce authentication and authorized consumer-lamp restrictions. No firmware or native adapters supplied. No new dependencies or DB migration. Competing writes may wait during bounded serial I/O.

## Validation

- 64 focused Python regression tests passed (smart home, Wi-Fi/BLE, garage, sub-GHz, IR, profiles, expansion inventory, hardware manager, router and frontend HTML). One additional release-version test passed.
- All 289 JavaScript suites passed, including the new smart-home test and previous wireless UI test.
- 532 Python sources compiled and passed best-effort Python 3.11 grammar parsing. Version identifiers, generated frontend HTML, API inventory and release history passed.
- Installed wheel: 350 package files verified byte-for-byte, authenticated server startup and default/reduced CLI checks passed.
- Full Python regression, rendered-browser testing, pinned lint/type checks, Windows updater, GitHub CI, bridge firmware and actual device/gateway operation remain unverified.
