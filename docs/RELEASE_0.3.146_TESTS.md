# OpenRF v0.3.146 — Phase 17F

Initial local ham logbook and net control. See [guide](HAM_LOGBOOK.md). Next: 17G ham exam and Morse trainer. One additive SQLite table and two authenticated routes; no new mandatory dependencies or background services.

## Validation

- Previous v0.3.145 archive verified: 1,827 entries, CRC and manifest checked.
- Six focused Python tests passed, covering CRUD, restart persistence, stale revisions, malformed/unsupported ADI imports (atomic), round-trip, UTC validation, net/message records, authentication and backup recovery. 33 related Python tests passed (router, static resource, Winlink, release history and version suites). No full Python regression.
- All 331 JavaScript test files passed. All 16 isolated viewport/theme combinations passed with synthetic API responses (touch/mouse, creation, editing, type switch and clearing on tab departure); reproduce using `python tools/check_ham_logbook_layout.py --chromium /usr/bin/chromium`. Actual full authenticated browser acceptance not performed.
- Synthetic upgrade from v0.3.145 preserved 14 snapshot sections and six SQLite databases per stage across two restarts. Separate logbook backup/recovery fixture preserved data and source.
- 632 Python sources compiled with best-effort Python 3.11 grammar checks; 1,695 documentation links, release identifiers, route inventory and generated appearance checked. Initial release-history check required regenerating its index; subsequent checks passed.
- Release packaging: deterministic build and previous archive entry preservation checked separately.

## Limitations

Manual UTC records; no radio operation, call lookup, contact mapping, net roster summary or official printable ICS form. Limited ASCII ADI subset; unsupported record fields rejected; duplicate imports append, no full semantic ADIF validation. Local records and ADI exports are unencrypted. Full Python regression, Windows installation, GitHub CI, independent security review, physical hardware and full authenticated browser acceptance outstanding.

Changed feature files: `openrf/ham_logbook.py`, `openrf/storage.py`, `openrf/routes/radio.py`, `openrf/router.py`, `openrf/static/ham-logbook.js`, Ham Radio HTML and tab controller, CSS and script/resource inventories; tests, layout harness, API inventory, roadmap, changelog and release metadata.
