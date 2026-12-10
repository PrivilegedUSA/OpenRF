# OpenRF v0.3.87 — Phase 12M

Base v0.3.86. Persistent local remote layout preferences and non-interactive preview.

## Changed files

- `openrf/remote_layouts.py`, `openrf/storage.py`, `openrf/remote_profiles.py`: additive SQLite table, strict template validation, independent layout revisions, profile edit/deletion cleanup.
- `openrf/routes/hardware.py`, `openrf/router.py`: private bounded layout endpoints.
- `openrf/static/remote-profiles.js`, `tools/frontend_html/page-hardware.html`, generated HTML: profile search, label/order/visibility editor, preview and reset.
- `tests/test_remote_layouts_v387.py`, `tests/test_remote_layouts_v387.js`, `tests/test_router.py`: persistence, conflicts, strict input, private HTTP, UI and route regression.
- Version markers, API inventory, README, roadmap, changelog and validation index.

## Manual testing

Hardware → Remotes: create a profile, refresh layouts, search for it, select it, change button order/label/visibility, confirm and save. Reload and refresh layouts to verify persistence. Restore defaults with separate confirmation. Edit or delete the underlying profile and verify layout reset/removal. Preview tiles never execute commands. Existing controller panels are unchanged; no operational custom layouts yet. Switching profiles or refreshing discards unsaved changes. No new dependencies.

## Validation

- 72 focused Python regression tests passed (layouts, profiles, IR, sub-GHz, garage, wireless, smart home, external controllers, expansion registry, hardware manager, router, frontend HTML, release versions).
- All 291 JavaScript regression suites passed. 536 Python sources compile and pass best-effort Python 3.11 grammar checks. API inventory and release-history validation passed.
- Installed wheel: 352 package files verified byte-for-byte; authenticated loopback startup and default/reduced CLI smoke checks passed.
- Full Python regression, rendered-browser testing, pinned lint/type checks, Windows updater, GitHub CI and physical hardware testing remain unverified. Custom layouts are non-interactive previews only, not operational remotes.
