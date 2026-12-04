# OpenRF v0.2.295 — Phase 0F browser preference boundary

Baseline: reconciled v0.2.294. Only Phase 0F is addressed.

## Validation

- Python: 1,004/1,004 tests passed (154.733 seconds). This run began before the final five storage consumer migrations and browser cache assertion update; the browser HTTP test also passed separately against the final source. The entire Python suite was not rerun after those changes.
- JavaScript: 225/225 suites passed on the final complete run, including existing browser, tab scroll, navigation, and message unread behavior tests. The strengthened consumer inventory assertion subsequently passed separately. Earlier failures were isolated fixture, cache-version and source-location assertions and were corrected to test the actual shared implementation.
- All 97 first-party script syntax checks passed. Python compilation and generated HTML verification passed.
- Compared the 11 consuming files with v0.2.294: all matched the intended exact storage/reload transformations. The remaining state factory and event dispatch implementation are unchanged.
- All prior managed files and bundled map data remain present. Survival Library, Kiwix, Kolibri and Field Toolkit implementation files remain unchanged.

## Remaining work

See PHASE_0F_STATE_OWNERSHIP.md: eight shared mutable bindings and post-factory defaults remain to be migrated or given explicit ownership; cross-feature event transitions require targeted validation. No 0G work. Browser startup/layout, physical hardware and native Kiwix remain unverified. Existing SQLite resource warnings remain scheduled for 0H.

## Local verification

```bash
python3 -m unittest discover -s tests -q
for f in tests/*.js; do node "$f" || exit 1; done
python3 tools/build_frontend_html.py --check
bash tools/test-openrf-linux.sh
```
