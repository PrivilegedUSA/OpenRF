# OpenRF v0.3.42 — Phase 7F

Baseline v0.3.41. Passive relay compatibility and configured-role inspection, using distinct Linux PHY identifiers. No new mandatory dependencies, API routes or database migrations. Actual forwarding, automatic relay control, and native peer/client validation remain deferred. See [Phase 7 guide](OFF_GRID_NETWORKING.md).

Changed: `openrf/field_network.py`, `openrf/routes/hardware.py`, `openrf/static/field_network.js`, `tools/frontend_html/page-hardware.html`, generated HTML/version markers, `tests/test_field_relay_v342.py`, existing field network tests and roadmap/changelog/release records.

Validation: 59 focused Python tests passed (4 relay, 5 field network, 11 hotspot, 18 router, 6 HaLow, 6 HaLow diagnostics, 5 network diagnostics, 4 network inventory). All 253 JavaScript suites passed. Source validation (458 Python files), generated HTML, release version, API inventory and release history passed. Installed wheel smoke passed (311 package files, authenticated startup and default/reduced profile checks). Full Python regression not run. Rendered browser, native relay forwarding, real hardware, Windows installation and GitHub Actions remain unverified. Reproduce with `python -m unittest discover -s tests -p test_field_relay_v342.py -v` and `node tests/test_field_network_v101.js`.
