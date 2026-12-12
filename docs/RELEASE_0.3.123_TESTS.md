# OpenRF v0.3.123 — Phase 15J

Base v0.3.122. See the [backup guide](BACKUP_AND_TROUBLESHOOTING.md) and [platform plan](PLATFORM_IMPROVEMENTS.md). Experimental optional streaming encrypted backup, existing ZIP compatibility and isolated recovery. No new HTTP API, schema migration or live data encryption.

## Validation

- Final focused suites: all 42 tests passed (11 local creation, 19 local recovery, 12 encryption/prompt tests); includes wrong/missing secrets, failed dependency, no echo fallback, fresh salt, frame boundaries, truncation, frame reordering, tampering, downgrade refusal, changed review, failed creation cleanup, ZIP64 and no destination on failed authentication.
- Interactive pseudo-terminal synthetic creation and recovery passed; passphrase not echoed and recovered SQLite bytes matched.
- Prior-source compatibility: actual v0.3.122 plaintext backup verified and recovered with v0.3.123; also created, verified and recovered a new encrypted eight-category backup, matching all 12 member contents and checking seven SQLite files. Disposable synthetic data only.
- Separate 64 MiB synthetic map fixture roundtrip matched SHA-256, with approximately 4.5/5.5/5.5 MiB peak Python-traced allocations during creation/verification/recovery. This excludes native allocations and is not a physical-device benchmark.
- All 313 JavaScript suites passed; application JavaScript and shell syntax checks passed.
- Synthetic upgrade rehearsal from v0.3.122: 14 snapshot sections, six SQLite databases per stage, two verified restarts; no Windows updater execution.
- Isolated Chromium Storage panel layout: all 12 combinations of 1280x800, 1920x1080 and 390x700 across four themes passed. No authenticated full application browser test.
- 589 Python compilation/grammar checks, generated HTML and appearance CSS, release identifiers, route inventory and 1,509 documentation links passed.
- Full Python regression: 1,784 tests run, 1,781 passed, 3 skipped, zero failures or errors (324.184 s). The run included the initial encryption tests; the final focused 42-test suite separately passed on the final code.
- Release archive: deterministic standard ZIP, manifest version 0.3.123, CRC and source-preservation checks; 1,726 entries, retaining all 1,723 baseline entries.

## Limits

Independent cryptographic review, native Windows installation, GitHub CI, external drives and physical hardware remain unverified. Recovery outputs plaintext; no live volume encryption or automatic replacement. The next batch is 15K verified offline software updates.
