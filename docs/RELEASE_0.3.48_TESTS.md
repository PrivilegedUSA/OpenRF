# OpenRF v0.3.48 — Phase 8B

Baseline v0.3.47. Typed battery and available-storage thresholds and synthetic previews; no live triggers or automatic actions. See [Phase 8 guide](AUTOMATION.md). Additive nullable column; existing rule IDs and behavior retained. No new mandatory dependencies or routes.

Changed: `openrf/automation.py`, `openrf/static/app-settings.js`, `tools/frontend_html/page-settings.html`, generated HTML and release identifiers, `tests/test_automation_v348.py`, `tests/test_automation_v348.js`, changelog, roadmap, README and documentation index.

Validation: 63 focused Python tests passed (8 automation tests including 4 new threshold tests; router, storage, upgrade, app settings, weather alerts, request boundary and authentication groups). All 257 JavaScript suites passed including the new typed-preview and editing test. All 466 Python sources compiled; generated HTML, release identifiers, API inventory and release history passed. Installed-wheel smoke passed (314 package files byte-for-byte, authenticated startup, default and reduced CLI profiles). Full Python regression was not run. Live adapters, real readings, rendered-browser, hardware, Windows installation and GitHub CI remain unverified. Reproduce with `python -m unittest discover -s tests -p test_automation_v348.py` and `node tests/test_automation_v348.js`.
