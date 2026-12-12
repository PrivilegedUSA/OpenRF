# OpenRF v0.3.114 — Phase 15A

Base v0.3.113. Source-level platform audit and ordered [Phase 15 implementation plan](PLATFORM_IMPROVEMENTS.md). Roadmap, expansion roadmap, documentation index, README, changelog and managed release identifiers updated. No new runtime behavior, routes, dependencies, schemas or user-data changes. Existing Phase 14 acceptance limitations retained.

## Validation

Python 3.13.5 and Node 22.16.0. All eight Python regression groups passed: 1,734 tests, 1,731 passed, three skipped, zero failures/errors. All 307 JavaScript regression suites passed; shell and JavaScript syntax checks passed. 578 Python sources compiled and passed best-effort Python 3.11 grammar checks. Generated HTML, version synchronization, API inventory and release-history/documentation link checks passed (1,446 local links). Synthetic upgrade from v0.3.113 passed 14 snapshot sections and six SQLite databases across two restarts. Release integrity and deterministic packaging are checked against the original managed-file inventory before delivery. No GitHub CI, Windows installer, installed wheel, browser, coverage floor or hardware claims.

## Decision and limitations

Separate metadata search, backup creation/recovery and offline software verification into independently reviewable batches. Search starts with a feature directory, not private content indexing. Existing backup/vault and optional service foundations are retained. Planned features are not implemented by this documentation-only batch. Next: 15B global feature and command search.
