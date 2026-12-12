# OpenRF v0.3.121 — Phase 15H

Base v0.3.120. See [backup guide](BACKUP_AND_TROUBLESHOOTING.md) and [approved roadmap](FIELD_EXPANSION_ROADMAP.md).

Initial stopped-app CLI creation and preview, no HTTP backup or recovery, no new dependency or schema migration. Validation results recorded below.

## Validation completed

- Python full regression: 1,751 tests, 1,748 passed, 3 skipped, zero failures/errors (322.852 seconds). This run loaded the initial seven new backup tests; after the final backup refinements, the complete 11-test focused backup suite passed separately. Existing regression count is 1,744; the four additional focused tests are not double-counted in the full-run total.
- Final focused tests: 11 passed, including category totals, hidden map catalog inclusion, changed configured library identity, unsafe lock entry and reviewed inventory changes; existing archive/lock/sidecar/permission/space/failure checks passed.
- All 313 JavaScript regression suites passed. Shell and JavaScript syntax checks passed.
- Synthetic upgrade from v0.3.120 to v0.3.121: 14 snapshot sections, six SQLite databases at each stage, two verified restarts. No Windows updater executed.
- Isolated Storage panel Chromium layout: 1280×800, 1920×1080 and 390×700 across Classic, Daylight, High Contrast and Night Vision; all 12 combinations passed. Not a full authenticated browser test.
- Interactive CLI synthetic test: preview, explicit confirmation, archive creation, CRC and source byte comparison passed.
- 585 Python compilation/grammar checks, generated HTML and appearance CSS, API inventory, release versions and documentation links passed.
- Release packaging uses existing deterministic builder, standard ZIP compression and ZIP64 disabled. Prior archive had 1,716 entries; candidate contains 1,720, with all 1,716 previous entries retained.

## Limits and follow-up

Creation is deliberately stopped-app and local-only, with an unencrypted ZIP and individually hashed members. It is not a complete system image, a database integrity certificate, a verified restore, or a new encryption mechanism. Known stores are explicitly selected; excluded or missing data requires separate review. The selected files may contain personal data and credentials. The destination must support private Linux file permissions and hard links; native Windows, real removable/external disks and Raspberry Pi have not been tested. No GitHub CI, Windows installation, actual external writer coordination, physical touchscreen or hardware validation is claimed. Existing encrypted Emergency and Vault backup workflows are unchanged. Next: 15I verification and recovery.
