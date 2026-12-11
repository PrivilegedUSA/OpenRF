# OpenRF v0.3.101 — Phase 14B

Base: v0.3.100. Private animal management and explicit scoped collar assignments only. See [integration plan](ROAMRF_INTEGRATION.md). No new dependencies or Android code. No separate map. 14C receiver binding and position ingestion, 14D shared map overlay.

## Local validation (Python 3.13.5, Node 22.16.0)

- Full Python inventory across eight processes: 1,679 tests, initially 1,675 passed, 3 skipped, one failure (legacy route count expected 397 instead of 399). Updated the exact route count, added 8 KiB body ceiling and assertion for the new profile endpoint, then reran the router and animal profile suites: 22 tests passed, zero failures. Across the full inventory plus corrected rerun: 1,676 passed, 3 skipped, no unresolved failures; not a second complete run.
- Full JavaScript inventory: 295 suites, initially one legacy source fingerprint mismatch due solely to intentional Animal Tracking title registration. Reviewed source diff, updated that one fingerprint, and reran the suite successfully. No unresolved JS failures. New mocked-DOM test exercises page entry, safe text rendering, confirmation, saving and search.
- 558 Python source compilation and best-effort Python 3.11 grammar checks, generated HTML/runtime, synchronized version identifiers, route inventory, shell and JS syntax checks and 1,329 documentation links passed.
- Synthetic upgrade from v0.3.100: 14 snapshot sections, six SQLite databases at each stage, two restarts, existing state preserved. New profiles separately tested across repository reopen, revision conflicts, scoped collar collisions, rollback, retirement and deletion, limits, malformed input and HTTP authorization.
- Standard deterministic complete ZIP builder; archive integrity and prior source path preservation checked before delivery.

## Decisions and limits

Main private SQLite DB (not independently encrypted), maximum 128 animal profiles and 4,096 assignment records. Scope is an operator label, not yet a receiver binding; collar identities are unverified. Reassignment creates a distinct ID; deleting a profile deletes its assignment records. No radio access, GPS, alerts, position retention or map layer yet. No GitHub Actions, Windows updater, rendered browser, coverage floors, installed wheel, physical hardware or phone interoperability validation in this run.
