# OpenRF v0.3.44 — Phase 7H

Baseline v0.3.43. Passive HaLow backhaul inspection, not automatic forwarding or verified transport. No mandatory dependencies, new routes or migrations. See [Phase 7 guide](OFF_GRID_NETWORKING.md).

Changed: `openrf/field_network.py`, `openrf/halow_diagnostics.py`, `openrf/static/field_network.js`, `tools/frontend_html/page-hardware.html`, generated HTML and version markers, `tests/test_halow_backhaul_v344.py`, `tests/test_field_network_v101.js`, README, roadmap, changelog and release records.

Validation: 64 focused Python tests passed (3 backhaul, 6 HaLow, 6 diagnostics, 7 Reticulum/HaLow, 5 field network, 4 relay, 4 mesh, 11 hotspot, 18 router). All 253 JavaScript suites passed. Source validation (460 Python files), generated HTML, version, API inventory and release history checks passed. Installed wheel smoke passed (311 package files, authenticated startup and default/reduced profile checks). Full Python regression not run. Rendered browser, real HaLow association, native backhaul, guest isolation/forwarding, physical hardware, Windows installation and GitHub Actions unverified. Reproduce with `python -m unittest discover -s tests -p test_halow_backhaul_v344.py -v` and `node tests/test_field_network_v101.js`.
