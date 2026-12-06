# OpenRF v0.2.317 validation

Baseline: verified cumulative v0.2.316 ZIP. Scope: Phase 0I only.

- 231 targeted Python test entries passed in the final regression run, with no failures, skips or reported ResourceWarning in the captured log. The targeted suite covers optional registry, surveillance, regional camera, topo/trip map, map area/import, HTTP shutdown, worker lifecycle, authentication, router, domain extraction and server tests. Full Python discovery was not run.
- Four new optional surveillance/job tests verify skipped constructors, dependent startup states, retained prior recording bytes, 38 disabled HTTP route examples, core read access, authentication/origin priority, isolated recorder failure and no partial start of the combined nationwide update when a required service is unavailable.
- All 228 JavaScript suites and 103 first-party static/Electron syntax checks passed. Generated HTML matches the source fragments. All 367 Python files parse with Python 3.11 grammar using Python 3.13.5. Application, tools and test compileall passed. Actual Python 3.11 runtime and GitHub CI are unverified.
- Mesh transport optionalization is deferred because emergency messaging and shared serial-port ownership require explicit unavailable-transport contracts. No dynamic module switching or measured memory reduction. Native Kiwix authentication, intermittent prior SQLite warnings, actual browser/Electron and physical hardware validation remain outstanding.
