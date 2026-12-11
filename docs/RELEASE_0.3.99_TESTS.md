# OpenRF v0.3.99 — Phase 13J integration and hardware readiness

Base v0.3.98. USB terminal exclusivity cleanup is independent of terminal settings restoration. New synthetic end-to-end authenticated HTTP/PTY/history tests and physical acceptance register. No dependencies or database migrations; no Android code copied. See [hardware acceptance](VEHICLE_HARDWARE_ACCEPTANCE.md).

Validation results are recorded below. Physical hardware, actual Android backup, Windows updater and GitHub Actions for this release are not verified here.

Completed local checks (Python 3.13.5, Node 22.16.0): 49 vehicle-specific Python tests (including two new integration tests) and 48 related Python regression tests; all 294 JavaScript suites; shell/application JavaScript syntax; 554 Python compilation and grammar checks; generated HTML, API inventory, synchronized versions and 1,312 local documentation links. Trusted prior-source v0.3.98 → v0.3.99 synthetic upgrade rehearsal passed 14 snapshot sections, six SQLite databases per stage and two restarts. No physical devices used. Coverage floors, pinned lint/type checks, installed-wheel checks, rendered browser and optional SGP4 backend not verified in this run.

Full Python regression completed: 1,675 tests in 322.530 seconds, zero failures or errors, three skipped (1,672 passed). Deterministic complete archive builder also passed. Full coverage-floor, pinned lint/type, installed-wheel and browser checks remain unverified; GitHub Actions has not yet run on this version.
