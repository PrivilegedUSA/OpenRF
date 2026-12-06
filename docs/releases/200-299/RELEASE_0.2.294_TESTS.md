# OpenRF v0.2.294 — Phase 0F shared state and page lifecycle foundation

Baseline: reconciled v0.2.293. This patch starts 0F only; 0E's browser validation gate remains open.

## Changed architecture

- `openrf/static/frontend-core.js`: shared factory for 96 initial app-state fields, with fresh arrays/Sets; centralized ordered page lifecycle event planning and dispatch through native document events.
- `openrf/static/app.js`: consumes the factory once, retains the same mutable lexical state reference and subsequent local preference initialization. No new persistence, global state exposure or automatic hardware/network actions.
- `openrf/static/application-shell-workspace.mjs`: delegates the page notification sequence to the shared dispatcher, preserving synchronous legacy names, order, repeated page selections, hidden notifications and map startup order.
- Generated HTML and release identifiers updated; no intentional layout changes. Native workspaces and existing feature-private state remain compatible.
- New JS test covers baseline default fingerprint, separate mutable collections, all 20 page event sequences, repeated page selection and actual showPage cancellation and autoLocate ordering. Older source-location and cache-version checks were updated to check the shared implementation. All 1,004 Python tests passed in the full run (153.665 seconds); existing SQLite ResourceWarnings remain tracked under 0H. All 224 JavaScript suites passed on the third full run; 97 first-party JavaScript syntax checks and Python compilation passed. Generated HTML is current.

## Remaining 0F work

Audit additional shared mutable variables, preference ownership and cross-feature event publishers/listeners. Keep feature-private state private and avoid changing established lifecycle semantics without tests. 0F remains in progress; no 0G authentication work is included. 0E real browser startup/layout remains unverified. Native Kiwix/Ollama/Kolibri and physical hardware testing remain outstanding; the unresolved Kiwix troubleshooting is unchanged.

## Reproduce locally

```bash
python3 -m unittest discover -s tests -q
for f in tests/*.js; do node "$f" || exit 1; done
python3 tools/build_frontend_html.py --check
bash tools/test-openrf-linux.sh
```
