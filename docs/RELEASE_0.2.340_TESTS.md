# OpenRF v0.2.340 — installation and recovery validation

Baseline: cumulative v0.2.339 source. Phase 0N batch 2 of 3. Runtime code changes are limited to synchronized version markers; all previous managed paths remain. No schema or runtime dependency changes.

## New checks

- Extend `tools/check_python_package.py` with `tools/check_installed_cli.py`; the existing CI wheel gate exercises the new checks. Build and install with `--no-index --no-deps` and existing setuptools. Verify all 271 packaged OpenRF files byte-for-byte, metadata, entry point and notices.
- Real installed module CLI in disposable homes and fresh databases with Python `-S` and an audit guard for non-fixture socket/DNS/native-command activity. Use authenticated offline HTTP assets and explicit disabled-native settings. Two profiles: default and all 27 configurable services disabled. Verify registry states, encryption absence, 0600 credential and 0700 runtime directory, denial of unauthenticated access, occupied port and second database owner rejection, refusal of nonprivate runtime directory and successful retry. Four successful CLI launches (including two restarts); four rejected launches. Verify old credentials fail after restart, SIGTERM stops process, token removed, listener closed and SQLite integrity/foreign keys valid for each main database after exit. Local source is not imported into the installed child.
- Three `test_install_recovery_v340.py` tests: reject WAL, SHM and rollback journal sidecars without deleting or modifying them; injected atomic replacement failure preserves original bytes and the consistent private safety copy and removes temporary file; actual encrypted snapshot includes committed WAL data and stopped-app restore keeps newer data in safety copy. Two deterministic cases also pass without optional encryption, with the real encryption case skipped.

## Local validation

- Linux x86-64 Python 3.13.5; 389 Python source compilation/3.11 grammar checks; 231 JavaScript suites; shell and JavaScript syntax; 12 release tests; eight Debian package metadata/payload tests (synthetic executables, not real native installers); twelve HTTP-only security and map asset checks; API route inventory; installed wheel checks as above; current-source restart compatibility (14 snapshot sections, six fixture databases per stage, two restarts).
- Recovery tests: three passed with cryptography installed; two passed and one skipped without cryptography. The initial WAL fixture needed correction to keep a committed WAL open through snapshot creation; the corrected fixture passes.

- Full Python regression: 1,188 tests passed in 185.407 seconds with ResourceWarnings enabled; no ResourceWarnings reported. Actual v0.2.339 source to v0.2.340 synthetic populated-data upgrade also passed all 14 snapshot sections over two restarts, with six SQLite databases per stage checked. All 18 relative documentation links in the revised roadmap/validation documents resolved.

## Limits

The CLI guards are Python test controls, not native sandboxing. No real network downloads, native Kiwix/Valhalla, physical device access, GUI launch or radio operations are part of this validation. The optional integration matrix, real Windows updater install/rollback, Debian/Electron native installation, ARM64, Raspberry Pi and field tests remain outstanding. The encrypted backup covers the primary SQLite database only. No claim of external dataset recovery or redistribution clearance. Fresh GitHub CI including rendered Chromium, Ruff/mypy and coverage gates remains required; local Ruff unavailable. See [Phase 0N checklist](PHASE_0N_RELEASE_VALIDATION.md) and [backup instructions](BACKUP_AND_TROUBLESHOOTING.md).
