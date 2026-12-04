# v0.2.277 — Phase 0D

Completion criteria: one shared first-party fetch transport, shared JSON adapters with legacy error behavior, one HTML escaping implementation, unchanged request options and user consent, and regression validation. Feature-level response schema checks and raw media downloads intentionally remain in their owning modules. Native ES modules and workspace extraction belong to 0E, authentication and browser-managed resource access to 0G.

Changed: `frontend-core.js`, 40 consuming first-party scripts, changed script cache keys in `index.html`, version metadata, architecture/roadmap docs, and affected regression fixtures. Tests load the actual shared core in isolated browser mocks; source assertions follow the updated transport name and asset versions.

Validation commands (from project/):

- `python -m unittest discover -s tests -q`
- `for f in tests/*.js; do node "$f" || exit; done`
- `python -m compileall -q openrf`
- `for f in openrf/static/*.js; do node --check "$f" || exit; done`
- Build ZIP with `tools/build_release_zip.py` and verify CRC, manifest and retained managed files.

Limitations: no visual browser, Pi, radio, native Kiwix or hardware testing. The native Kiwix implementation and offline map database are unchanged. Existing SQLite connection warnings remain for 0H. No new authentication, runtime dependencies or intentional visual changes.

Results: 911 Python tests passed in the full run; the HTTP frontend asset test was also rerun after final cache-tag changes. All 205 JavaScript suites passed across the full and targeted retests (two older route-guidance cache-tag assertions updated, app-settings adapter and Electron runtime retested). All first-party JS syntax checks and Python compilation passed. All previous managed files present; offline map and native Kiwix backend bytes match v0.2.276.
