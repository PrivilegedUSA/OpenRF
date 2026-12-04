# v0.2.278 — Phase 0E workspace extraction

Scope: JS/HTML modularization only. Nine new workspace files move 1,547 original lines, replaced by nine source markers; central `app.js` shrinks from 5,801 to 4,263 lines. Moved code reconstructs the v0.2.277 app source exactly. HTML page sources and shell fragments reproduce the static index byte-for-byte; compared to v0.2.277, the index changes only in release version tags and the nine script tags. The static server allowlist includes these exact asset names, not a broader path pattern.

Test instructions:

- `python3 tools/build_frontend_html.py --check`
- `node tests/test_workspace_architecture.js`
- `python3 -m unittest discover -s tests -p test_frontend_assets.py -v`
- `python3 -m unittest discover -s tests -p test_v041_spatial_http.py -v`
- `bash tools/test-openrf-linux.sh`

Limitations: this is an intermediate 0E release. Shared classic scripts still use compatibility globals, and navigation/event wiring and native ES-module conversion are not finished. Do not advance to 0F. Browser smoke attempt at 1280×800 could not load the loopback server (Chromium `ERR_BLOCKED_BY_ADMINISTRATOR`); no browser layout or physical device success is claimed. Native Kiwix code and bundled offline map unchanged. SQLite resource warnings remain tracked for 0H.

Results: 912 Python cases in full run, 910 passed; two asset test cases had nine failed subtests and one error due to missing allowlist entries. After adding all nine exact names, both affected cases passed on targeted retest, and the expanded frontend asset regression passed (all new scripts served byte-identical and hostile Host rejected). Full suite not rerun after this correction. All 206 JavaScript suites passed on the second complete run, all 81 JS source syntax checks and Python compilation passed, and HTML generation check passed. Prior managed files and native Kiwix backend preserved; offline map byte-identical. Browser smoke blocked as described above.
