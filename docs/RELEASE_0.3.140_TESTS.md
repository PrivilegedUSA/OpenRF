# OpenRF v0.3.140 — Phase 16N

Six offline natural-building tools and source-attributed reference notes. See [guide](FIELD_TOOLKIT.md). No backend changes, mandatory dependencies, database migrations or external requests. Phase 16's 13 active initial batches are complete, with 16L deferred and acceptance outstanding. Next 17A RF baseline/anomaly detection.

## Local validation

- 64 new natural-building arithmetic assertions passed: mass/loose-volume scaling, documented cob example arithmetic, block and surface batch estimates, shrinkage/expansion, input bounds and invalid inputs. No physical material testing.
- All 325 JavaScript regression files passed. Six focused Python tests passed (Field Toolkit HTTP assets, generated HTML, release version and release history); full Python regression was not rerun for this frontend-only patch.
- All 16 isolated Chromium viewport/theme combinations passed (1280×800 touch and mouse, 1920×1080 mouse and 390×700 touch, each in Classic, Daylight, High Contrast and Night Vision). Tested all six tools, unit changes, validation, touch target dimensions, no horizontal overflow and return to Construction. This is not authenticated or physical-device browser acceptance.
- 619 Python sources compiled; 1,657 local documentation links checked; generated HTML/runtime, appearance stylesheet regeneration, release identifiers and API inventory checked.
- Synthetic upgrade from v0.3.139 passed: 14 data snapshot sections, six SQLite databases at each stage and two verified restarts. Windows updater was not executed.
- Cumulative ZIP validation and source-preservation comparison are release gates. No official signing key or GitHub CI result is claimed.

Limitations: inputs are manual and session-local; no saved recipe/project library, measured soil classification, laboratory testing, automatic moisture correction, universal mix or cure schedule, chemical stabilization or structural design. Whole batch rounding may add a batch at a floating-point boundary. Reference formulations are sourced examples, not approved local recipes. No live material trials, physical touchscreen, Windows installation or GitHub CI validation.

Changed feature sources: `openrf/static/field-calculations.js`, `openrf/static/field-toolkit.js`, `openrf/static/feature-search.js`, `openrf/static/app.css`, `tools/frontend_html/page-field-toolkit.html`, generated HTML, version identifiers, roadmap, changelog and guide. New tests: `tests/test_natural_building_v3140.js`, `tools/check_natural_building_layout.py`.
