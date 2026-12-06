# v0.2.280 — Phase 0E workspace and event extraction

Base: complete v0.2.279 ZIP. Scope: JavaScript modularization only; no new features, state redesign, or API endpoint changes.

## Checks performed

- Python 3.13: `python -m unittest discover -s tests -q` — 912 tests passed in 134.919 seconds.
- Node 22.16: all 207 JavaScript suites passed on the second complete run. A map feature source-location assertion needed to use the existing source reconstruction helper after event relocation.
- `node --check` for all 92 first-party `.js` and `.mjs` files — passed.
- `python -m compileall -q openrf` and `python tools/build_frontend_html.py --check` — passed.
- Native module graph — 214 exported bindings from 20 imported modules, inert evaluation, classic lexical interoperation, nine event groups and 92 mock listener registrations in the preserved order, plus receiver-selection callback.
- All ten converted workspace bodies compared exactly with v0.2.279; reconstructing the relocated event bodies and original markers reproduces v0.2.279 `app.js` exactly.
- HTTP asset tests — new module paths served with JavaScript MIME type; hostile Host rejected.
- Browser smoke test attempted; Chromium returned `net::ERR_BLOCKED_BY_ADMINISTRATOR` on loopback navigation. Real-browser startup and visual layout are NOT validated. Physical radio/hardware, Pi and Kiwix operation remain unverified. SQLite connection resource warnings remain for 0H.

## Changed areas

`openrf/static/app.js`, `navigation-workspaces.mjs`, `event-bindings.mjs`, ten converted workspace modules, generated `index.html`, HTML shell source, server static asset allowlist, frontend regression fixtures/source references, version markers and migration documentation. The ten superseded managed `.js` workspace assets are intentionally removed from the bundle and replaced with `.mjs` equivalents; the updater's managed-path tracking handles their removal. No personal data, offline map resource, or native Kiwix code is changed.

## Remaining 0E work

Navigation-specific event wiring still intertwined with application startup; real-browser smoke checks. Shared state/event architecture redesign belongs to 0F, not this release. Do not mark 0E complete yet.
