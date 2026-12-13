# OpenRF v0.3.132 — Phase 16E

Base v0.3.131 verified with complete archive verifier (1,750 entries). See [Field Toolkit guide](FIELD_TOOLKIT.md). Additive inventory table and migration of the notification source constraint preserve existing rows and high-water ID. No new mandatory dependencies.

## Validation

- 53 focused Python tests passed, including six new inventory tests: persistence, CRUD, stale revisions, input limits, notification migration, deduplication and full inbox, private HTTP access. Related router, automation, animal alert, frontend/static delivery and release history tests passed.
- All 318 JavaScript regression suites passed, including new calculator transfer and date guards.
- All 16 isolated Chromium viewport/theme combinations passed (1280×800 touch/mouse, 1920×1080 mouse, 390×700 touch; four themes). Used actual markup and controllers with a synthetic API, network blocked. Covered create/edit/delete, search/filter, explicit reminder confirmation, quantity transfer, clearing private list on exit and horizontal bounds. Reproduce with `python tools/check_inventory_layout.py --chromium /usr/bin/chromium`. Not full authenticated browser acceptance.
- Synthetic upgrade from 0.3.131 preserved 14 snapshot sections and six SQLite databases across two verified restarts. A separate stopped-app backup/isolated recovery rehearsal preserved actual fixture inventory rows, notification rows and deduplication markers; SQLite integrity check passed.
- Installed offline wheel build, verified package files and loopback startup passed. 601 Python source compilation/grammar checks, 1,592 local documentation links, generated HTML, route inventory and release identifiers passed. Deterministic packaging and ZIP integrity passed; all 1,750 prior archive entries retained, six added.
- All 16 previous calculator layout combinations also passed.
- Full Python regression was started but stopped before a final suite result due to execution time; not counted as passed. All 53 focused tests completed successfully.
- Main changed implementation files: `openrf/supply_inventory.py`, `openrf/storage.py`, `openrf/automation_notifications.py`, `openrf/routes/automation.py`, `openrf/static/field-inventory.js`, `openrf/static/field-toolkit.js`, `openrf/static/app-settings.js`, `openrf/static/app.css`, `openrf/static/feature-search.js`, generated HTML and source fragments. New tests and isolated browser check included.

## Limits

Manual date checks only; no scheduled notifications, stock quality assessment, automatic stock aggregation or deductions. Existing main DB backup includes records; no Vault encryption of live data. Windows installation, GitHub CI, native hardware and full authenticated browser acceptance remain outstanding. Next: [16F trip planning and overdue alerts](FIELD_EXPANSION_ROADMAP.md).
