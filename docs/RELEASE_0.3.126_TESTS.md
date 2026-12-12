# OpenRF v0.3.126 — Phase 15M

Base v0.3.125. Unified local field readiness snapshot, see [platform plan](PLATFORM_IMPROVEMENTS.md). Existing maps, Emergency checklist, storage and library functions preserved. No schema migration, new mandatory dependency or external provider request.

## Validation

- Baseline archive complete verifier passed (1,734 entries).
- Focused readiness suite: 3/3 passed, including private HTTP route, query refusal, independent failures, sanitized results and unchanged checklist. Updated Settings JavaScript regression passed, including malformed readiness rejection and stale response cancellation.
- Existing selected-area, storage and field-network regressions: 12/12 passed (including the existing strict loopback no-proxy/no-redirect check).
- All 313 JavaScript regression suites passed; shell and application JavaScript syntax checks passed.
- Synthetic upgrade from v0.3.125 preserved 14 snapshot sections and six SQLite databases per stage across two verified restarts. No Windows updater execution.
- Isolated Chromium with actual Settings and field-readiness controllers and a synthetic backend response: 12/12 combinations of 1280×800, 1920×1080 and 390×700 across all four themes passed; explicit request only, 14 rows, panel/row bounds, button height, clear and tab-exit behavior. No full authenticated browser or native device testing.
- 595 Python source compilation and best-effort Python 3.11 grammar checks; generated frontend, appearance CSS, canonical release IDs, API route inventory and 1,539 local documentation links checked. Pinned Ruff/mypy checks unavailable (Ruff not installed).
- Offline wheel build and byte-matched package files (389), installed authenticated loopback startup and default/reduced CLI checks passed.

- Full Python regression: 1,822 tests in 319.966s; 1,818 passed, 3 skipped, 1 failed because the hardcoded route count still expected 410 rather than 411. Updated the route-count assertion for the new authenticated GET endpoint; all 18 router tests and all 3 focused readiness tests passed afterward. The entire suite was not rerun after the correction. Malformed-metadata handling was also hardened after the full run started and covered by the focused rerun.
- Disposable loopback HTTP fixture verified direct status requests without proxy use or redirects.
- Final complete bundle verifier and previous entry preservation check passed (1,737 entries; all 1,734 prior entries retained).

## Limits

Inventory is not proof of coverage, field safety, GPS, hardware or actual offline operation. The strict loopback router status probe is not a route request. Library storage access and executable presence do not establish readable content. Historical manual checklist confirmations are not current acceptance. Counts reflect recognized files and existing inventory bounds, not full content integrity. Client timeout cannot cancel all backend work. Windows installation, GitHub CI, full authenticated browser testing and hardware validation remain outstanding. Next: 15N touchscreen polish and integration validation.
