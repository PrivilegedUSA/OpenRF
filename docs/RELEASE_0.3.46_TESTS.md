# OpenRF v0.3.46 — Phase 7J

Baseline v0.3.45. Offline relay power planning in Field Toolkit, with Hardware cross-reference and native deployment checklist. No new API routes, mandatory dependencies, migrations, telemetry, power control or automatic network changes. See [Phase 7 guide](OFF_GRID_NETWORKING.md).

Changed: `openrf/static/field-calculations.js`, `openrf/static/field-toolkit.js`, `tools/frontend_html/page-hardware.html`, generated HTML and version markers, `tests/test_relay_power_v346.js`, `tests/test_field_context_v301.js`, README, changelog, roadmap, Phase 7 guide and release index.

Validation: 49 focused Python tests and all 255 JavaScript suites passed, including new duty-cycle, zero-sun, reserve and invalid-input checks and actual frontend handler tests. Python source validation covered 462 files; generated HTML, release identifiers, API inventory and release history passed. Installed wheel smoke passed. Full Python regression not run. Native hardware, physical power measurements, rendered browser, Windows install and CI not verified. Reproduce with `node tests/test_relay_power_v346.js` and `node tests/test_field_context_v301.js`.
