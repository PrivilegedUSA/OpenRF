# v0.2.279 — Phase 0E native navigation workspace modules

Scope: only 0E. Nine native ES module workspaces contain 114 unchanged original function declarations, imported by a tenth entry-point module. Main app drops from 4,263 to 2,220 lines. The original function bodies and classic startup/event registration sequence are preserved, with a transitional global compatibility boundary. No new runtime dependency, service, or feature. Remaining classic workspace conversion and event wiring remain in 0E; shared state redesign is 0F. Do not mark 0E complete.

## Changed areas

- `openrf/static/app.js`, nine `*-workspace.mjs` files and `navigation-workspaces.mjs`.
- `tools/frontend_html/shell-start.html`, generated `openrf/static/index.html` and version metadata.
- `openrf/server.py` explicit static asset paths; local preflight and GitHub CI syntax discovery for `.mjs`.
- `tests/workspace_source.cjs`, source-oriented JS tests following relocated functions, cache tag checks, frontend HTTP asset test and new native module integration test.
- README, changelog, frontend migration and Phase 0 roadmap.

## Verified

- `python -m unittest discover -s tests -q`: 912/912 passed in 135.157 seconds (Python 3.13.5). Existing SQLite connection ResourceWarnings remain scheduled for 0H.
- All 207 JS test files passed on a complete second run (Node v22.16.0). First run exposed obsolete direct-source location assertions and cache tag assertions; updated those assertions to read actual relocated sources, without weakening their logic. New VM test links/evaluates all ten native modules, checks 114 exports, inert evaluation, classic lexical bindings and representative local calculations.
- All 91 first-party JS/MJS syntax checks and Python compilation passed; generated HTML verification passed.
- HTTP test verifies all new module assets served byte-identical with JavaScript MIME type and hostile Host rejected. Original reconstructed app source matches prior reconstructed source exactly. No name collisions with earlier first-party top-level declarations or HTML named elements detected in static inspection.
- All prior managed source files retained; bundled offline map and Survival Library/Kiwix files byte-identical.

## Reproduce

`bash tools/test-openrf-linux.sh` (requires Node and Python; local test fixtures, no Git push).

`node tests/test_native_workspaces.js` (uses Node's experimental VM modules solely in the test environment).

`python tools/build_frontend_html.py --check`

`python -m unittest discover -s tests -p test_frontend_assets.py -v`

## Limits

Real browser startup/layout remains unverified; previous Chromium loopback navigation was blocked by managed browser policy, and this environment has not verified actual browser script ordering. VM/module and HTTP tests are not a browser integration test. Native Kiwix troubleshooting, physical Raspberry Pi, touchscreen and radio tests remain open. No CI push or user installation performed. Shared compatibility globals remain intentionally transitional. No 0F changes.
