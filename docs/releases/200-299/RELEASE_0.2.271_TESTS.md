# v0.2.271 — Route registry and first domain extraction

Base: complete v0.2.270 bundle. Linux, Python 3.13.5, Node 22.16.0. No physical hardware or Kiwix exercise.

- Six new routing tests passed, including exact method/path matching, duplicate rejection, existing JSON ceilings, security gates before manager execution, invalid bodies and legacy fallback.
- All 58 weather tests passed in a separate targeted run. Extracted weather handler statement ASTs match their original branch statements (20 handlers, 21 method/path pairs). Four health/device routes also moved.
- All 204 JavaScript suites and first-party JavaScript syntax checks passed. Python compilation passed.
- Remaining dynamic routes, weather serial endpoints, special uploads and DELETE dispatch not migrated. No new local authentication/CSP; SQLite resource warnings remain under review.
- Preserve every prior managed file, offline map and Kiwix implementation. No physical/browser visual verification, GitHub CI or user updater execution.
127.0.0.1 - - [04/Dec/2026 12:55:00] POST /api/network 200 -
----------------------------------------------------------------------
Ran 894 tests in 129.001s

OK
