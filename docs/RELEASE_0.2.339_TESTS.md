# OpenRF v0.2.339 — Phase 0N batch 1

Baseline: v0.2.338. No runtime logic, API paths, database schemas, runtime dependency or policy changes. Only release identifier updates in application sources. Add `tools/check_upgrade_compatibility.py`, `tests/test_upgrade_compatibility_v339.py`, a separate 3.11 CI step for the populated-data restart check, and [0N validation methodology](PHASE_0N_RELEASE_VALIDATION.md). Update changelog and roadmap/navigation documentation.

## Populated-data compatibility

Local runs with Python 3.13.5:

| Data created by | Read by | Compared sections | Verified current-source restarts | SQLite files checked at each of 3 stages | Result |
|---|---|---:|---:|---:|---|
| v0.2.320 actual extracted source | v0.2.339 | 14 | 2 | 6 | Pass |
| v0.2.338 actual extracted source | v0.2.339 | 14 | 2 | 6 | Pass |
| v0.2.339 current source | v0.2.339 | 14 | 2 | 6 | Pass |

Ten stable authenticated API response sections plus library resources/root, mesh history preferences, persisted weather readings and two file hashes matched the seeded baseline, allowing only the documented ACTIVE-to-INTERRUPTED investigation status transition. All fixture SQLite files passed `integrity_check` and `foreign_key_check` after each orderly shutdown. No credentials printed, no real database selected, no external downloads or native launches. This verifies a source-level handover, not Windows installer copy or rollback behavior; it does not exercise browser local storage across an installed upgrade.

Two new deterministic Python tests passed: historical-shape schema migration across repeated startup (record IDs/values, foreign links, safe null/unknown defaults, new writes, index and integrity checks), and strict snapshot comparison (reject extra/missing sections, data drift or failure to interrupt an active session). The former is a synthetic old-schema fixture, not a complete historical installation.

## Other local evidence

- Fresh complete ordinary Python regression run: all 1,185 tests passed in 186.265 seconds (Python 3.13.5, ResourceWarning enabled); zero ResourceWarning messages.
- All 12 targeted release regressions and 73 relative documentation links passed.
- Deterministic archive staging passed; all 1,165 prior managed files preserved, four new files added.

- 387 Python source compilation / best-effort 3.11 grammar checks; generated HTML, version synchronization, route inventory and workflow YAML validation passed.
- All 231 JavaScript regression suites and application JS/shell syntax checks passed.
- HTTP-only browser preflight: twelve authentication, security and offline-map asset checks passed. No rendered browser pass claimed.
- Built and inspected Python wheel: 271 application files matched source byte-for-byte; metadata/notices and authenticated startup/shutdown in isolated installation passed.

## Limits

Fresh CI, actual Windows updater copy/rollback and installed browser state, native Kiwix isolation, actual Electron/Debian installers, ARM64/Pi and physical hardware are not verified by these checks. The synthetic harness does not establish every table/feature or dependency combination. Ruff and mypy unavailable locally; rendered Chromium and coverage remain CI gates. The remaining two planned 0N batches are installation/recovery and final security/release review.
