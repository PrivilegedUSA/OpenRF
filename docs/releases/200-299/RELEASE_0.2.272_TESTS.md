# v0.2.272 — Multi-domain exact route extraction

Base: complete v0.2.271 ZIP. Linux Python 3.13.5 / Node 22.16.0. No hardware, visual browser, user installation, or GitHub CI testing.

- Full pre-existing Python suite: 894/894 passed in 126.917 seconds. Expanded router suite: 10/10 passed separately, including four new tests (898 distinct tests covered across both runs). The full suite was started before adding the four new tests; no production code changed between runs.
- All 204 JS regression suites passed after updating the hotspot assertion to reference the relocated network route. The first JS run had only that stale source-location assertion failure. Top-level first-party JS syntax, Python compilation and Valhalla setup shell syntax passed.
- AST comparison confirmed all 136 newly migrated method/path handler bodies match prior branches, with relative-import level adjustments only. 161 registered pairs total; 85 GET, 76 POST. New POST routes explicitly retain original JSON-object validation. All registered paths reject cross-site HTTP requests; representative read/write and malformed JSON tests passed.
- `server.py` reduced from 2555 to 1857 lines. Remaining legacy dispatch includes parameterized endpoints, DELETE, specialized uploads/streams, hardware dependency seams, and survival library. No auth/CSP change. Existing SQLite ResourceWarnings remain for 0H; Kiwix troubleshooting remains open.
- Release package: all prior managed file paths retained, offline map bytes preserved, existing survival/Kiwix implementation bytes unchanged (index.html cache/version marker updated). No generated caches or user databases included. ZIP manifest and CRC validation performed at packaging.
