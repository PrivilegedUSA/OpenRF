# v0.2.275 — Shared frontend core and first workspace extraction

Base: complete v0.2.274. Linux, Python 3.13.5, Node 22.16.0.

- Python: full baseline suite 905/906 passed (133.408 s); the one failure checked the old hand-maintained CI syntax file list. Updated that regression to check the shared glob contract; all three local-preflight tests passed on retest. New HTTP asset test passed separately. 907 distinct tests covered successfully, not a fresh full run after updating the preflight assertion.
- JavaScript: all 204 prior suites plus new shared-core suite passed. All 72 first-party JS source files passed syntax checks. Python compilation and local preflight shell syntax passed.
- Hardware function bodies match v0.2.274 verbatim. HTML markup excluding script declarations and release strings is unchanged. Bundled map and Kiwix implementation unchanged. No managed files intentionally removed.
- New files: static/frontend-core.js, static/hardware-workspace.js, tests/test_frontend_core.js, tests/test_frontend_assets.py, docs/FRONTEND_MIGRATION.md, this release record. Changed: app.js, eight emergency scripts, field-breadcrumbs.js, offline-trails.js, surveillance.js, index.html, server static allowlist, seven JS fixture/source-location tests, local preflight regression and scripts/CI, README/CHANGELOG/architecture/roadmap, bundle and version markers (including Electron and weather header). No new runtime dependencies.
- Existing SQLite ResourceWarnings remain for 0H. No visual browser, installed-user, hardware, GitHub CI, or native Kiwix validation. ES modules, remaining API adapters, HTML extraction, authentication and state lifecycle remain pending. No public API exposure.
