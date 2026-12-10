# OpenRF v0.3.86 — Phase 12L

Base v0.3.85. Experimental authenticated external indicator bridge. No actual downstream ESP32/LoRa/wired firmware or native device drivers supplied.

## Changed files

- `openrf/external_controller.py`: strict challenge, independent nonces, HMAC verification, signed bounded indicator operations, transient key.
- `openrf/wireless_remote.py`, `openrf/routes/hardware.py`, `openrf/router.py`, `openrf/drivers/expansion.py`: reuse profile/serial guard, private routes, request limit and registry descriptor.
- `tools/frontend_html/page-hardware.html`, `openrf/static/remote-profiles.js`, generated HTML: isolated control panel with per-operation key input and consent.
- `tests/test_external_controller_v386.py`, `tests/test_external_controller_v386.js`, `tests/test_router.py`: authentication, tampering, scope, stale profile, HTTP and UI regressions.
- Version markers, API inventory, roadmap, README, changelog and release index.

## Manual testing

Hardware → Remotes: create an external controller profile, refresh setup, select a configured compatible bridge, enter non-secret IDs and a dedicated bridge key, choose transport and status/on/off, then confirm. Without compatible firmware expect failure, never a simulated success. See [protocol and required firmware safeguards](HARDWARE_EXPANSION.md). Only a preconfigured low-voltage indicator, no generic output or access control. Use loopback only. Clear hides a result and cannot cancel a command. Key not intentionally persisted; transient memory is not secure erasure. Verify physical state independently before retrying. No new dependencies or database migration.

## Validation

- 67 focused Python regression tests passed (external, smart home, wireless, garage, sub-GHz, IR, remote profiles, expansion, hardware manager, router, generated frontend HTML); dedicated JavaScript UI test passed.
- Full Python regression, rendered-browser testing, pinned lint/type checks, Windows updater, GitHub CI, firmware and actual device testing remain unverified.
- Final targeted rerun after shared validation-message change: 10 Python tests passed (overlaps initial regression, includes release-version test).
- All 290 JavaScript suites passed; 534 Python sources compile and pass best-effort Python 3.11 grammar checks. Generated HTML, version consistency, API inventory and release-history checks passed.
- Installed wheel: 351 package files verified byte-for-byte; authenticated loopback server startup and default/reduced CLI smoke checks passed.
