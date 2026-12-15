# OpenRF v0.3.187 — CI map regression correction

Owner-provided v0.3.186 CI logs show 2,058 Python tests, 107 skipped and zero failures; backend coverage 84.06%, above 80% floor. Both JavaScript jobs stopped at an undefined sharedFocus variable in the extracted draw function fixture. Production offline-trails.js already declares this state. Correct fixture; retain original performance assertions and extend actual shared-preview tests to cover delayed style and cancellation. No runtime changes or new dependencies. H1 remains next.

## Additional regression and validation

- `tests/test_frontend_performance_v335.js`: supply `sharedFocus:false` to the isolated production draw fixture; retain coverage polling, map lifecycle, and contact ordering assertions.
- `tests/test_shared_trail_map_v184.js`: exercise delayed map style readiness, one-time focus, and cancellation before idle.
- `tests/test_shell_capture_modules.js`: update only the normalized `showPage` source hash after comparing v0.3.176 and v0.3.177. The sole function change was adding the Community title entry; preserve all 50 source-group and behavior checks.
- All 354 JavaScript regression scripts passed locally on Node 22.16.0: 353 in the initial complete sweep, and the remaining source hash test passed on rerun after correction. The two map tests also passed individually.
- Release version Python test passed; 694 Python source files, generated HTML, API inventory, feature completion register, and historical release index checks passed.
- No database or dependency changes. Full Python and coverage suite results above are from the supplied v0.3.186 CI logs, not a new v0.3.187 run. GitHub CI and actual device installation remain unverified.
