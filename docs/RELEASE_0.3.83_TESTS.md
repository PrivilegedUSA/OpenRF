# OpenRF v0.3.83 — Phase 12I

Read-only garage/gate status foundation, base v0.3.82. This is a partial implementation of the planned controls milestone: motion remains deferred until a compatible manufacturer-supported controller, firmware and physical safety validation are available. No pairing, replay, motion commands or automatic polling. Controller status is an unverified snapshot, not a safety indication.

## Changes

- `openrf/garage_gate.py`: strict read-only serial adapter, nonce matching, timestamp classification, profile revision checks before and after I/O.
- `openrf/routes/hardware.py`, `openrf/router.py`, `openrf/drivers/expansion.py`: private status routes, 4 KiB request bound, explicit-read descriptor.
- `tools/frontend_html/page-hardware.html`, `openrf/static/remote-profiles.js`, generated HTML: status panel, explicit per-read consent, duplicate-read prevention and clear/selection invalidation. No stored snapshots or database migration.
- `tests/test_garage_status_v383.py`, `tests/test_garage_status_v383.js`, `tests/test_router.py`: mocked transport, authenticated HTTP, UI and route regression tests.
- Version metadata, API inventory, changelog, roadmap and release history updated. No new external dependencies.

## Manual validation

Create a garage/gate profile under Hardware → Remotes; refresh status setup; select the explicitly authorized compatible USB controller; confirm one read. Without compatible firmware expect an error, not simulated status. Check snapshot timestamps and clear on selection changes. Use manufacturer controls only; no actual motion can be requested through this adapter. Never rely on the reported state for personal safety or security.

## Validation

- 59 focused Python tests passed (garage status, sub-GHz, IR, profiles, expansion, hardware manager, router, frontend HTML and release versions).
- All 287 JavaScript regression suites passed.
- 528 Python sources compiled and passed best-effort Python 3.11 grammar checks; version synchronization and API inventory passed.
- Installed wheel: 348 files verified byte-for-byte, authenticated loopback startup and default/reduced CLI profiles passed.
- Broader run including static-resource regressions was interrupted without a final result. Full Python suite, browser rendering, pinned lint/type checks, Windows updater, GitHub CI and physical hardware are unverified.
