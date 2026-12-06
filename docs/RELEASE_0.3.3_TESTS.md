# OpenRF v0.3.3 — Phase 2A validation

Additive SQLite journal table with private authenticated routes and separate local frontend workspace. No new dependencies or automatic location, attachment, external network or background collection. See [journal guide](FIELD_JOURNAL.md) for limits, privacy, backup and subsequent Phase 2 batches.

- Three targeted Python journal tests passed: restart/migration and existing data preservation; Unicode literal search, pagination and validation; authenticated HTTP CRUD, origin rejection, no-store, revision conflict, large Unicode input and body-size rejection. The initial oversized-request assertion expected 413; the existing shared JSON boundary deliberately returns 400, so the test now verifies that contract.
- New JavaScript journal harness passed: lazy load, explicit writes, safe text, failed-write draft retention, revision and deletion. Existing lifecycle test expanded for new workspace.
- Full regression and release validation status recorded below.

## Completed preflight

- 235 JavaScript suites passed (including the updated page lifecycle test and the intentional new title entry in the historical showPage function hash). 405 Python sources compile and pass best-effort 3.11 grammar checks. 18 router and 15 release regression tests passed.
- HTTP authentication and offline vector asset preflight, API inventory (347 declarations), version sync, generated frontend checks, 826 local Markdown links and historical record inventory passed.
- Installed wheel verified 289 application files; default and reduced-feature CLI startup, credential rotation and shutdown passed. Synthetic upgrade from 0.3.2 preserved 14 snapshot sections and six databases per stage with two verified restarts. Separately, a disposable encrypted main-database backup was decrypted in memory and the journal row and database integrity verified.
- Isolated Chromium with actual local assets and stubbed journal responses: sidebar navigation, creation/deletion, literal HTML-like text and no horizontal overflow at 800 px passed. This is not authenticated end-to-end browser validation. Added real journal create/reload/delete coverage to the CI browser test; only the two explicitly expected fixture mutations are allowed.
- Prior managed source files, original expansion roadmap and archived Android source preserved. No mandatory dependencies. Actual WSL/Firefox/Pi behavior, fresh GitHub CI, rendered authenticated browser, pinned Ruff/mypy and coverage measurement remain pending.

- Full Python regression: 1,246 tests executed, 1,245 passed, zero failures/errors and one Landlock-dependent skip (208.878 seconds); no ResourceWarnings in the recorded output. No runtime changes after the run began.
