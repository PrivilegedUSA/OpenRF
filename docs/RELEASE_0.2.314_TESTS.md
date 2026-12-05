# OpenRF v0.2.314 validation

Baseline: cumulative v0.2.313; Phase 0I only. First optional module startup registry batch.

- New registry/real HTTP tests: 9 passed, including default and disabled configuration, dependency failures, private endpoint authentication, preserved files and recovery lock release after invalid configuration. Initial test helper incorrectly assumed an HTTP 401 body was JSON; fixed helper and reran successfully.
- Existing targeted Python suites: 139 Survival Library, 38 mesh, 4 stabilization, 10 local authentication, 18 router, 4 domain extraction, 6 shutdown, 1 browser HTTP and 1 generated HTML test entry, all passed. Total 230 test entries including the new tests. Full Python discovery not rerun. No ResourceWarning in targeted warning-enabled runs; previous two intermittent warnings remain unresolved.
- All 228 JavaScript regression scripts passed; 103 first-party static/Electron JavaScript syntax checks passed. Generated HTML current.
- Python 3.11 grammar check under Python 3.13.5 and compileall passed. Actual Python 3.11 runtime and GitHub CI not tested here.
- No real browser, native Kiwix/Kolibri/Electron or hardware tests. Optional service states report initialization, not native readiness. No runtime feature toggling, dynamic plugins, UI settings editor or complete lazy-import architecture. Prior shutdown and security limitations retained.
- See PHASE_0I_OPTIONAL_FEATURES.md for feature IDs, dependencies, and remaining scope.
