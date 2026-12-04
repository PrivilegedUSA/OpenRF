# OpenRF v0.2.293 — Phase 0E frontend dependency and startup contract

Baseline: reconciled v0.2.292. No later subphase started.

## Validation

- Full Python suite: 1,004 tests, 1,002 passed initially and two failed because the weather source comment still contained the old release version. Updated that comment only; the weather and release consistency suites then passed on targeted retest. The full suite was not rerun after the comment correction.

- Full JavaScript regression rerun: 223/223 suites passed. Four older cache-version assertions were updated after the first run; no behavior assertions were removed.
- Native module VM tests: all nine converted helper scripts expose identical public APIs/function bodies in classic and module contexts. Tests exercise representative calculation and navigation methods, all 304 compatibility bindings, collision rejection and unexpected-export rejection without partial publication.
- Two new Python bootstrap-contract tests passed: exact parser entry order, local graph completeness, all 98 startup HTTP asset URLs/MIME/body matches and Host rejection. The frontend consists of 76 ordered HTML script entries (including vendored MapLibre) and 22 imported workspace dependencies.
- Python compilation, 97 first-party JS/module syntax checks and generated HTML check passed.
- All 1,041 prior source files accounted for; nine converted helpers, the existing 579-line app.js, native workspace bodies, Field Toolkit and Survival Library implementations, and offline map are unchanged. The script tags retain their original relative order. Only the bridge, version markers, script loading modes, tests and documentation changed.
- Actual Chromium startup at 1280x800 was attempted again, but navigation to the loopback server was blocked by the environment (ERR_BLOCKED_BY_ADMINISTRATOR). No real browser layout/startup, native Kiwix/Ollama/Kolibri, Windows updater, GitHub CI or physical hardware validation is claimed. Existing SQLite resource warnings remain tracked under 0H.

## Reproduce locally

```bash
python3 -m unittest discover -s tests -q
for f in tests/*.js; do node "$f" || exit 1; done
python3 tools/build_frontend_html.py --check
bash tools/test-openrf-linux.sh
```

Browser exit gate for 0E: launch OpenRF normally on loopback; use a current Chromium/Firefox browser and developer console, preferably at 1280x800. Verify no uncaught startup errors, Overview opens, all sidebar pages and workspace tabs render, basemap switching and offline map load work, and explicit consent gates remain in place. Do not trigger transmissions, scanning or recording solely to verify layout. Check refresh and fresh navigation separately. Record failures with console message and page. Native library/hardware checks are separate.

The code extraction and dependency inventory are in place; remaining classic IIFE scripts retain their scoped APIs deliberately. Phase 0E stays open pending browser validation; no shared state redesign (0F) started.
