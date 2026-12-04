# OpenRF v0.2.296 — Phase 0F shared state ownership

Baseline: reconciled v0.2.295. No 0G work started. All eight identified shared lexical bindings and 14 extra initial state fields are in the central factory (118 total). Runtime preference reads and event order are retained. Feature-private state remains private.

## Validation

- Python: full 1,004-test run passed (155.059 s). Run began before final removal of redundant frontend initial assignments. Four frontend HTTP/HTML tests passed separately against final application source. Full Python suite was not rerun afterward.
- JavaScript: 226/226 suites passed on final full run, including new native-module ownership test. Initial six failures were historical source fingerprints or stale cache markers; updated tests retain original assertions after reversing the intended state qualification. All 97 first-party script syntax checks passed.
- New native-module test covers 118 defaults, independent cache and Set instances, absence of legacy free bindings, cross-module manual observation dialog close and stale GPS callback rejection, topo timer creation/reuse/cancellation, and address provider/cache ownership.
- Seven affected workspace/event bodies are byte-identical to v0.2.295 after reversing the intended `state.` qualifications. Generated HTML verification and Python compilation passed. All baseline regular files are retained; native Kiwix, Survival Library, Kolibri, Field Toolkit and offline map implementation/data files unchanged.
- No new persistent data or network/hardware actions. Shared state remains in memory; only existing explicit preferences persist.

## Remaining validation

Phase 0F software implementation and applicable automated regression gates complete. Real browser startup/layout/lifecycle verification remains open (0E/0K); no native browser, hardware or Kiwix success is claimed. SQLite connection ResourceWarnings remain tracked for 0H. Next implementation subphase: 0G, local authentication and security hardening. Do not expose the private API to a LAN/hotspot.

## Changed implementation files

`openrf/static/frontend-core.js`, `app.js`, `application-shell-workspace.mjs`, `event-bindings.mjs`, `offline-area-workspace.mjs`, `destination-map-workspace.mjs`, `destination-preview-workspace.mjs`, `destination-search-workspace.mjs`, `road-planning-workspace.mjs`; script/launcher version markers, generated HTML, regression fixtures and roadmap/release documentation.

## Local checks

```bash
python3 -m unittest discover -s tests -q
for f in tests/*.js; do node "$f" || exit 1; done
python3 tools/build_frontend_html.py --check
bash tools/test-openrf-linux.sh
```
