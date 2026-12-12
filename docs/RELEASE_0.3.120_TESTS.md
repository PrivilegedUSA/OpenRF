# OpenRF v0.3.120 — Phase 15G

Base v0.3.119. See [platform plan](PLATFORM_IMPROVEMENTS.md).

## Changes

Read-only categorized storage inventory and reviewed removal of source-fingerprinted disposable FCC overview cache entries. No database migration or new runtime dependencies. Source maps, datasets and user records are not cleanup targets. Logical bytes are not reclaimed disk space; scans may be partial. No filename or path disclosure in the response.

## Local validation

Python 3.13.5 and Node 22.16.0. All eight Python regression groups completed: 1,744 tests (1,741 passed, three skipped, no failures or errors). All 313 JavaScript regression suites passed. Seven new Python tests cover category sizes, hard-link deduplication, link and traversal limits, unavailable roots, exact reviewed cleanup, changed and stale candidate refusal, protected files, concurrent requests, authenticated HTTP access and same-origin controls. The new UI suite checks explicit confirmation, private output, error handling and stale-result cancellation. The synthetic upgrade rehearsal from v0.3.119 verified 14 snapshot sections and six SQLite databases across two restarts. Isolated Chromium layout checks at 1280×800, 1920×1080 and 390×700 passed in all four themes, including initially disabled cleanup confirmation. These are not full authenticated browser tests.

Source compilation and Python 3.11 grammar checks, generated HTML and theme CSS, release identifiers, API inventory and documentation links passed. No GitHub CI, Windows installation, real removable-drive behavior, actual hardware or physical touchscreen validation was performed.

## Decisions and limits

The scan has a 3,000-entry per-category cap, depth limit of 12 and a shared four-second traversal budget (individual filesystem calls may block longer). Symlinked roots and nested mounted filesystems are not followed. Only configured direct roots are inspected, not arbitrary drives or routing containers. Inaccessible paths and missing roots are distinguished from measured zero; logical size is not reclaimed space and categories may overlap. Removable-media identity is not verified. Cleanup reviews at most 128 candidates and reads at most approximately 16 MiB of candidate JSON. It checks source fingerprints and derived filenames rather than validating source databases or proving the full cache payload correct. Only known FCC cache directories are eligible; stale, oversized or unrecognized entries may remain. A changed reviewed set is rejected, and files are individually rechecked before removal; concurrent changes or errors can cause skipped entries. Closing the page does not necessarily cancel a server-side removal already underway. Cache regeneration may temporarily slow the map; the in-memory cache is unaffected. No automatic cleanup, general-purpose file deletion or secure erase is provided. No new database migrations.

## Manual acceptance

Open App Settings → Storage. Refresh the original capacity meter and explicitly check storage usage. Confirm separate filesystems are shown when the configured library is on another mount; links and inaccessible storage must not be treated as zero. Preview the cache before confirmation. With disposable test data, confirm that only reviewed derived entries are removed and source data remains unchanged. Recheck storage. Switch tabs during a check to confirm late results are ignored. Never test cleanup on irreplaceable data.
