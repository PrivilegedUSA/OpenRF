# OpenRF v0.3.145 — Phase 17E

Initial private local mailbox and manual Pat handoff. See [guide](WINLINK_MAIL.md). Next: 17F ham logbook and net control. New additive SQLite table and two authenticated endpoints; no new dependency, external process execution, network service or transmission.

## Validation

- Base v0.3.144 complete archive verified (1,820 entries).
- 60 related Python tests and 658 subtests passed, including new mailbox tests, radio plans, satellite queue, backups, router, static resources and frontend/release contracts. The first authentication fixture assumed JSON for a plain-text rejection; corrected the fixture and reran. Final focused suite (including added backup/recovery round trip): 6 tests and 12 subtests passed. No full Python regression.
- All 330 JavaScript test files passed. All 16 isolated Chromium viewport/theme checks passed using a synthetic API, including touch/mouse, editing, template selection, queue transitions, manual inbox, literal rendering and clearing private content on tab departure. Reproduce with `python tools/check_winlink_layout.py --chromium /usr/bin/chromium`. Not full authenticated browser testing.
- Synthetic upgrade from v0.3.144 preserved 14 snapshot sections and six SQLite databases per stage across two verified restarts. Separate mailbox backup/recovery fixture passed; source unchanged.
- 629 Python sources compiled and passed best-effort Python 3.11 grammar checks. Release identifiers, generated runtime, API inventory and 1,689 local documentation links checked.
- Release gates: deterministic archive build, complete manifest and CRC verification, previous archive entry preservation. No official signing key.

## Limits

Pat detection checks PATH only. Actual Pat launch, mailbox sync, gateway connectivity, native send/receive, transport receipts, radio hardware, full Python regression, Windows installation, GitHub CI, independent security review and Raspberry Pi validation remain outstanding. Local mailbox is unencrypted. Operator-reported handoff is not delivery. No automatic process or transmission.

Changed feature files: `openrf/winlink_mail.py`, `openrf/storage.py`, `openrf/routes/radio.py`, `openrf/static/winlink-mail.js`, Ham Radio HTML and tab controller, shared CSS/generated appearance, script and resource inventories; tests, layout harness, route inventory, roadmap, changelog and release metadata.
