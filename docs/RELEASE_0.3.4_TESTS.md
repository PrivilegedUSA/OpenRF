# OpenRF v0.3.4 — Journal layout and list controls

User-requested UI refinement of Phase 2A, before Phase 2B. New entry/editor is full width above saved entries. Search and category combine with exact tag and validated, deterministic server-side sorting before pagination. Default remains newest inserted first. No database migration, write API, location collection or dependency changes. See [journal guide](FIELD_JOURNAL.md).

- Four targeted journal Python tests passed, including 25 entries across pages, all five sort modes, combined filters, case-insensitive exact tag match and rejection of invalid/duplicate sort values. Existing auth, write conflicts and CRUD covered.
- Updated JavaScript journal harness passed, including filter reset, focus on saved selection and safe plain-text rendering. 405 Python sources compile.
- All 235 JavaScript regression suites and 15 release Python tests passed. HTTP-only authentication and offline map preflight, generated HTML/runtime, API inventory, version synchronization and 829 documentation links passed.
- Isolated Chromium with real local frontend assets and stubbed API: full-width stacked panels at 1280 and 800 px, no horizontal overflow at 800 px, sort/reset status, editor focus, literal HTML display, and creation/deletion passed. Real authenticated browser checks added to CI for layout, sort and tag filtering. The isolated fixture is not end-to-end authenticated browser validation.
- Full Python regression, rendered authenticated browser, fresh coverage and pinned lint/type checks not repeated locally. No actual WSL, Firefox or touchscreen validation. Phase 2B location integration remains next.
