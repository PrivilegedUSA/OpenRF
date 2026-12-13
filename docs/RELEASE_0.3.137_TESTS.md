# OpenRF v0.3.137 — Phase 16J

Initial local storm and fire-weather estimates. See [guide](STORM_FIRE_WEATHER.md). No new routes, schema changes, mandatory dependencies or background services. Validation results below.

- Related Python run: 70 tests passed (weather and related interfaces). Full Python regression not rerun.
- All 322 JavaScript test files passed in a final rerun; all 16 isolated Chromium viewport/theme checks passed in the saved layout run. Synthetic inputs, not physical sensor or authenticated browser acceptance.
- 614 Python sources compiled and passed best-effort 3.11 grammar checks. Release history: 406 validation records and 1,634 local links. Release identifiers and API inventory checks passed.
- Synthetic upgrade from v0.3.136 passed: 14 snapshot sections, six SQLite databases per stage, two verified restarts. Windows updater not executed.
- Changes include storm/fire-weather calculations and workspace, weather tab integration, generated appearance/HTML and static resource registration, focused JavaScript tests, isolated layout checker, and documentation/version identifiers. No new schema or routes. Existing threshold checks require explicit action; no background monitoring, verified physical sensor compatibility, official warning or fire detection. Full authenticated browser, actual hardware, Windows installation, GitHub CI and independent review remain outstanding.
