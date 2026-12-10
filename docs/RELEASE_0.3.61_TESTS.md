# OpenRF v0.3.61 — Phase 10D

Baseline v0.3.60. Added historical rtl_433 weather-output adapter, private route, existing satellite registry and UI, frontend HTML, Python/JS tests and release documentation. No database migration or mandatory dependency. Existing APRS remains unchanged. No raw RF capture, decoder execution, live sensor verification, storage or automation. Real SGP4 and rtl_433 unavailable locally; hardware, rendered browser, Windows installation and GitHub Actions unverified. Full Python regression not run.

Initial HTTP test incorrectly assumed an unauthorized response was JSON; corrected the test to parse only successful responses. All five new tests and frontend test passed after correction. Final regression below.

Final regression: 65 focused Python tests, 63 passed and two existing real-SGP4 tests skipped. All 267 JavaScript suites passed in a separate per-suite exit-code verification after the combined shell command timed out. 489 Python sources compile; generated frontend, synchronized versions, 351-route API inventory and release history verified. Installed-wheel smoke passed (325 package files, authenticated startup and shutdown). No managed source files removed in cumulative comparison.
