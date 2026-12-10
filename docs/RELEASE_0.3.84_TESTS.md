# OpenRF v0.3.84 — Phase 12J

Base v0.3.83. Experimental one-shot Wi-Fi/BLE consumer lamp commands via an explicitly configured USB bridge. This is a limited software implementation, not native Wi-Fi/BLE device support or validated hardware control.

## Changed files

- `openrf/wireless_remote.py`: bounded serial protocol, exact configured target and response checks, explicit operation/consent, stale revision protection and no retries.
- `openrf/routes/hardware.py`, `openrf/router.py`, `openrf/drivers/expansion.py`: private endpoints, request size limit and registry metadata.
- `tools/frontend_html/page-hardware.html`, `openrf/static/remote-profiles.js`, generated HTML: single-operation panel, consent reset, duplicate-click guard, clear and unknown outcome handling.
- `tests/test_wireless_remote_v384.py`, `tests/test_wireless_remote_v384.js`, `tests/test_router.py`: transport mocks, authorization, UI and route count regression.
- Release metadata, API inventory, roadmap, changelog and documentation. No new dependencies, database migration, secrets storage or direct network requests.

## Manual testing

Create a local wireless profile, refresh setup and select an inventoried compatible USB bridge configured outside OpenRF for an authorized consumer lamp. Enter non-secret matching bridge and lamp identifiers, choose Wi-Fi or BLE, choose status/on/off and explicitly confirm one operation. Without matching firmware, expect failure rather than simulated state. Check the actual lamp independently; never retry automatically. No hardware driver or firmware is supplied for a specific lamp. The bridge must enforce authenticated device access and the lamp-only restriction independently; host identifier checks are not cryptographic authentication. A clear action hides the result but cannot cancel in-flight I/O. Competing database writes can wait during the bounded serial transaction.

## Validation

- 62 focused Python tests passed (wireless, garage, sub-GHz, IR, remote profiles, expansion registry, hardware manager, router, frontend HTML and version checks).
- New dedicated JavaScript suite passed.
- All 288 JavaScript regression suites passed.
- 530 Python sources compiled and passed Python 3.11 grammar parsing; release identifiers, frontend HTML, route inventory and release history checks passed (index regenerated).
- Installed wheel: 349 package files verified byte-for-byte; authenticated loopback startup and default/reduced CLI checks passed.
- Full Python regression, rendered browser, pinned lint/type checks, Windows updater, GitHub CI, native Wi-Fi/BLE adapters and physical hardware remain unverified.
