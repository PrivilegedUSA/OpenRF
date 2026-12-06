# v0.2.276 — Phase 0C domain extraction

Base: complete v0.2.275. Linux, Python 3.13.5, Node 22.16.0. One subphase only; no new feature or frontend architecture work.

- Full Python suite: 911/911 passed in 135.495 seconds, including the four new tests.
- Targeted routing, Survival Library HTTP, weather serial/recording, and surveillance concurrency suites: 35 tests passed. Four additional architecture and library contract tests passed.
- JavaScript: 205/205 suites passed; 72/72 first-party source syntax checks passed. Python compilation, shell syntax and Debian verifier compilation passed.
- All nine relocated library branch bodies match the original syntax tree (ignoring the local path binding); existing route module syntax trees match apart from import relocation and docstrings. The serial ownership guard body is unchanged. No old dynamic pattern overlaps a new library path. All five native Survival Library modules and the bundled map are byte-identical to v0.2.275.
- New: `openrf/routes/library.py`, `openrf/serial_access.py`, `tests/test_domain_extraction.py`, this release record. Changed: `server.py`, fifteen existing route modules, existing test mock targets and route count, version markers, README/CHANGELOG/roadmap and migration notes. No new dependencies or intended API/UI changes.
- Existing SQLite ResourceWarnings remain for 0H. Physical hardware, real Kiwix operation, visual browser layout, installed-user and GitHub CI validation remain outstanding. Private API is still loopback-only; authentication/CSP hardening is 0G work.
