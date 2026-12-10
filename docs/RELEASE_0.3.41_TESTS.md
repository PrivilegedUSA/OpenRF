# OpenRF v0.3.41 — Phase 7E

Baseline v0.3.40. Shared guest posting permissions, live notice updates and removal/clearing of ephemeral messages. One new private authenticated moderation route; no mandatory dependencies or database migrations. See [Phase 7 guide](OFF_GRID_NETWORKING.md).

Validation results recorded below. Full Python regression, native guest browsers, physical hotspot and GitHub CI remain unverified.

58 distinct focused Python tests passed (29 guest-related, 8 sharing, 2 TLS, 18 router, 1 library HTTP). The legacy TLS test initially failed because the earlier portal wording omitted “TLS”; restored the label alongside HTTPS without changing transport behavior. Final TLS, router, library HTTP, portal and moderation retests passed (27 tests). All 253 JavaScript suites passed. Source validation (457 Python files), generated HTML, version, API inventory (337 routes) and release history checks passed. Final installed wheel smoke passed (311 package files, authenticated startup, default/reduced profile checks). No full Python suite or rendered-browser/physical client testing.

Changed implementation: `openrf/survival_guest_board.py`, `openrf/survival_guest_portal.py`, `openrf/survival_sharing.py`, `openrf/routes/library.py`, `openrf/static/survival-library.js`, `tools/frontend_html/page-emergency.html`, generated HTML and version markers. New Python and JavaScript moderation tests, updated existing board and router assertions, API inventory and roadmap/changelog/release records. Reproduce with `python -m unittest discover -s tests -p 'test_survival_guest_moderation_v341.py' -v` and `node tests/test_survival_guest_moderation_frontend_v341.js`.
