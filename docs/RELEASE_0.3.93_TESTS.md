# OpenRF v0.3.93 — Phase 13D

Base v0.3.92. Adds `vehicle_diagnostics/garage.py`, additive SQLite garage table, two authenticated hardware routes, dedicated HTML fragment and JS, static/script registration and navigation title, garage tests and generated release metadata. No dependencies or Android source copied. No vehicle identity verification or scan association. See [integration plan](OPENAUTODIAG_INTEGRATION.md).

46 focused Python tests passed (25 protocol, USB, garage and frontend contracts; 21 router and local preflight), plus dedicated JS garage/probe and release version tests. 545 Python sources compiled and passed best-effort 3.11 grammar checks. API inventory, generated HTML and runtime, release identifiers and history checks passed. Full regression, coverage, browser, native hardware, Windows and GitHub CI not yet verified.
