# OpenRF v0.3.73 — Phase 11G

Baseline v0.3.72. Explicit read-only ecosystem diagnostics, consistent local snapshot, no live connectivity claim. One private GET route, no database migration or mandatory dependencies.

Changed: `openrf/device_diagnostics.py`, `openrf/device_profile.py`, `openrf/routes/system.py`, `openrf/static/app-settings.js`, `tools/frontend_html/page-settings.html`, generated HTML, `tests/test_device_diagnostics_v373.py`, `tests/test_device_diagnostics_v373.js`, `tests/test_router.py`, release metadata and documentation.

Manual smoke: load diagnostics in App settings on an empty test installation; create a local profile and enroll another test card, refresh, exchange a disposable journal entry or weather report and refresh. Confirm counters and local import timestamps, unknown connectivity and no permissions. Remove the peer and refresh; historical counts remain in the unenrolled totals. Clear display; saved records remain. No network probe.

Validation: 51 focused Python tests passed, including four new diagnostics tests; all 279 JavaScript suites passed, including explicit loading, unknown connectivity, count consistency, forged and stale response rejection. 511 Python sources compile and pass best-effort Python 3.11 grammar checks. Generated HTML, release identifiers, 365-route API inventory and release history checks passed. Installed-wheel smoke passed (336 package files verified, authenticated loopback startup and shutdown). Full Python regression, pinned lint/type checks, rendered browser, independent security review, physical hardware, Windows installation and GitHub Actions not run. No live network or interoperability claim.
