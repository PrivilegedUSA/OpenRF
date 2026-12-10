# OpenRF v0.3.88 — Phase 12N

Base v0.3.87. Initial software validation register, not physical acceptance.

## Changed files

- `openrf/hardware_validation.py`, `openrf/storage.py`: additive local SQLite table and revision-checked evidence records.
- `openrf/routes/hardware.py`, `openrf/router.py`: private bounded GET/POST endpoints.
- `openrf/static/hardware-validation.js`, `openrf/static/resource-manifest.json`, frontend hardware fragment and shell, generated HTML: local checklist editor.
- `tests/test_hardware_validation_v388.py`, `tests/test_hardware_validation_v388.js`, `tests/test_router.py`: persistence, concurrent saves, input checks, HTTP boundary and UI tests.
- Version identifiers, roadmap, README, changelog, route and release indexes.

## Manual testing

Hardware → Dashboard → Connection overview → Hardware safety & validation register. Refresh checklist; select a check; choose blocked and provide a non-sensitive explanation; confirm and save. Refresh after restarting and verify the record. A reported pass requires hardware, reference and notes. Reset by saving Pending with empty fields. No outcome grants control or establishes hardware validity. Only the latest record per check is kept, with a record update timestamp. No real test data should be submitted unless actually observed.

## Validation

Four new Python tests and dedicated JS test passed. Further checks below as completed. No physical hardware, full-system safety certification, rendered-browser validation, Windows installation or GitHub CI asserted.

- 33 Python tests in the v0.3.80–v0.3.88 focused suite passed (includes four new tests); 18 router tests and one release-version test passed. Wider sensor regression interrupted; not counted.
- 15 focused JavaScript suites passed (including new validation UI, earlier remote/sensor panels, hardware tabs and asset versions). Full JS suite not run.
- 538 Python sources compile and pass best-effort Python 3.11 grammar checks; generated HTML, release identifiers, route inventory and release-history checks passed.
- Installed wheel: 354 package files verified byte-for-byte, authenticated startup and default/reduced CLI smoke checks passed.
- Full Python regression, pinned lint/type checks, Windows updater, GitHub CI and physical testing remain unverified. No firmware or actual calibration method added.
