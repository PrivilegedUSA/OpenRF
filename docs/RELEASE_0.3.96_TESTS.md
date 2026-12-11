# OpenRF v0.3.96 — Phase 13G initial recording and report archive

Base v0.3.95. Add `openrf/vehicle_diagnostics/history.py`, additive SQLite table, two authenticated history routes, opt-in recording on the existing USB scan route, and vehicle history panel. No dependencies or Android source reuse. See [integration plan](OPENAUTODIAG_INTEGRATION.md).

Manual acceptance: with authorized compatible adapter while parked, perform one scan without recording, one with recording, refresh history, review original timestamp and outcomes, restart and review again, export JSON and delete a record. Verify failed save is reported without repeating the scan. Never treat historical data as live or assume verified identity.

Completed local checks (Python 3.13.5, Node 22.16.0): 37 vehicle-specific Python tests and 49 additional router, request-boundary, frontend, CI-contract and release tests (86 total); all 293 JavaScript suites including opt-in, save failure, historical plot, export and delete UI tests; 549 Python source compilation/grammar checks; generated HTML, synchronized versions, API inventory and release history (365 records, 1292 local links). Full Python regression, coverage floors, pinned lint/type checks, installed wheel, rendered-browser acceptance, physical adapter/vehicle, Windows installation and GitHub CI remain unverified.
