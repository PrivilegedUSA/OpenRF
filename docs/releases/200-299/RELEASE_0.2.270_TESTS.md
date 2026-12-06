# v0.2.270 — Phase 0A regression baseline and diagnostic race

Environment: Linux container, Python 3.13.5, Node.js 22.16.0. Full v0.2.269 source including the 26,345,472-byte offline map resource. No camera, radio, network relay or Pi hardware exercised.

Commands from project root:

```bash
python3 -m compileall -q openrf
python3 -m unittest discover -s tests -q
PYTHONPATH=tests:. python3 -m unittest test_surveillance_v180 test_surveillance_probe_concurrency
for f in tests/*.js; do node "$f"; done
find openrf/static -maxdepth 1 -name '*.js' -print0 | xargs -0 -n1 node --check
```

- Baseline v0.2.269: 886 Python tests passed; 204 JavaScript suites passed, with map database present.
- New lock-at-response test failed deterministically on the old server for both 200 and 404 responses; all six observations showed a held lock. This proves the ordering defect, not the exact historical intermittent 429.
- Corrected server: seven targeted camera tests passed, covering response-time lock release, sequential success/not-found, overlapping probe rejection and recovery. Probe subprocess is mocked; no physical camera contact.
- Python compilation and first-party static JavaScript syntax checks passed.
- Initial version-bump JavaScript run: 203 suites passed, one failed due to stale BUNDLE_FORMAT.md example. Corrected and reran that suite successfully. Python version, weather and Field Toolkit HTTP checks (13 tests) passed after correcting the weather source marker and bundle documentation.
- Existing SQLite ResourceWarnings observed; investigate resource lifetime in Phase 0H.

Manual checks (when hardware available): start OpenRF normally, open Surveillance, run consecutive explicit diagnostics for a configured camera, check expected status and no spurious 429; verify existing map, Field Toolkit, and saved settings. Native Kiwix remains unresolved. No browser visual tests, physical hardware, GitHub CI or installed updater execution verified here.
- Updated Python full run: 887 of 888 passed; the only failure was the stale weather source version marker in `test_release_versions_v175`. After the marker and bundle documentation corrections, the targeted 13-test set passed. The full Python suite was not rerun after these version-only corrections.
