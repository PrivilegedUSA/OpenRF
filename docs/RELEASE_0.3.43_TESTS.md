# OpenRF v0.3.43 — Phase 7G

Baseline v0.3.42. Passive 802.11s mesh readiness and aggregate local peer inspection, not automatic mesh formation or self-healing. No mandatory dependencies, new routes or migrations. See [Phase 7 guide](OFF_GRID_NETWORKING.md).

Changed: `openrf/field_network.py`, `openrf/static/field_network.js`, `tools/frontend_html/page-hardware.html`, generated HTML/version markers, `tests/test_wifi_mesh_v343.py`, `tests/test_field_network_v101.js`, README, roadmap, changelog and release records.

Validation: 63 focused Python tests passed (4 mesh, 4 relay, 5 field-network, 11 hotspot, 18 router, 6 HaLow, 6 HaLow diagnostics, 5 network diagnostics, 4 inventory). All 253 JavaScript suites passed. Source validation (459 Python files), generated HTML, version, API inventory and release history checks passed. Installed wheel smoke passed (311 package files, authenticated startup and default/reduced profile checks). Full Python regression not run. Rendered browser, native mesh peering, failover, physical hardware, Windows installation and GitHub Actions unverified. Reproduce with `python -m unittest discover -s tests -p test_wifi_mesh_v343.py -v` and `node tests/test_field_network_v101.js`.
