# OpenRF v0.3.122 — Phase 15I

Base v0.3.121. See [backup guide](BACKUP_AND_TROUBLESHOOTING.md) and [platform plan](PLATFORM_IMPROVEMENTS.md).

Independent verification and isolated recovery only; no new HTTP API, dependency, schema migration or encryption. Existing Emergency and Vault recovery unchanged.

## Validation

- Full Python regression: 1,767 tests, 1,764 passed, 3 skipped, zero failures/errors (321.652 seconds). This run loaded the initial 12 recovery tests alongside the 1,755 existing tests; final refinements and seven further recovery tests were verified separately below. No double-counting.
- Final focused suite: all 30 tests passed (11 creation and 19 recovery). Includes tampering, unsafe paths and links, duplicate ZIP/JSON entries, case collisions, capacity, private modes, failed-copy cleanup, changed review, malformed SQLite, bounded central directory and ZIP64 end records.
- Actual prior-source synthetic CLI rehearsal: v0.3.121 created an eight-category archive containing 12 members; v0.3.122 verified and recovered it, checked seven SQLite databases and matched all 12 member contents byte-for-byte. No real personal data used.
- Final JavaScript regression: 313 suites passed; shell and application JavaScript syntax checks passed.
- Synthetic upgrade from v0.3.121: 14 snapshot sections, six SQLite databases at each stage and two verified restarts; Windows updater not executed.
- Isolated Chromium Storage layout: 1280x800, 1920x1080 and 390x700 across Classic, Daylight, High Contrast and Night Vision (12 combinations passed); no authenticated end-to-end browser validation.
- 587 Python compilation/grammar checks, generated HTML and appearance CSS, API inventory, release version and 1,503 documentation links passed.
- Deterministic release builder; 1,723 entries, all 1,720 baseline entries preserved. Standard compressed release ZIP with ZIP64 disabled; private backup ZIP64 is distinct.

## Limits

Checksums are not an authenticity signature; verification alone does not check database health. Isolated recovery checks SQLite on copied data. In-place multi-store replacement, automatic rollback and external-path relocation remain deferred; use the documented manual migration safeguards. No GitHub CI, Windows updater, physical hardware or actual external-drive validation is claimed. Next: 15J encryption and private data protection.
