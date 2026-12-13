# OpenRF v0.3.139 — Phase 16M

Initial construction geometry and material estimators. See [guide](FIELD_TOOLKIT.md). No backend changes, new mandatory dependencies, database migrations or external requests. 16L remains deferred; next 16N natural-building materials and mix planning.

## Local validation

- New construction arithmetic: 63 focused JavaScript assertions passed. All 13 models exercised; invalid inputs, purchase rounding, openings, metric and customary conversions.
- All 324 JavaScript regression files passed. Six focused Python tests passed (Field Toolkit HTTP, generated HTML, release identifiers and history). Full Python regression not rerun.
- All 16 isolated Chromium viewport/theme checks passed, including every new tool, metric/US unit switching, validation and return to radio tools. No full authenticated browser or physical touch acceptance.
- Previous calculator layout regression: all 16 viewport/theme combinations passed.
- 618 Python source files compiled; 1,649 local documentation links checked; generated HTML/runtime, appearance CSS, release version and API inventory checks passed.
- Synthetic upgrade from v0.3.138 passed: 14 snapshot sections, six SQLite databases per stage and two restarts.
- Windows installation, GitHub CI, actual construction material accuracy and physical device testing remain unverified. Decimal input only; no project storage, structural calculations or cut-list optimization. Binary floating-point rounding may add an extra unit at a purchase boundary.

Changed feature sources: `openrf/static/field-calculations.js`, `openrf/static/field-toolkit.js`, `openrf/static/feature-search.js`, `openrf/static/app.css`, generated appearance CSS if changed, `tools/frontend_html/page-field-toolkit.html`, generated HTML, version identifiers, roadmap, changelog and feature documentation. New tests: `tests/test_construction_v3139.js`, `tools/check_construction_layout.py`.
