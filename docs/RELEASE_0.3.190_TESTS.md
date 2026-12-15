# OpenRF v0.3.190 — H1 mobile guest browser and Companion capability foundation

Cumulative release from v0.3.189. The owner confirmed v0.3.189 CI passed. Add a mobile-responsive script-free browser shell on the separate paired guest HTTPS listener, with consistent header/navigation, spaced cards, form controls and sign-out on every section. Add a guest bearer-authenticated capability document reflecting effective access and optional photo upload availability. No new owner routes, dependencies or schema migration.

See [guest mobile instructions](GUEST_MOBILE.md) and [guest pairing and trust requirements](GUEST_PAIRING.md).

## Verification

- Local Python 3.12.16, Pillow 13.0.0 present in this executor (not the project's supported pinned Pillow range). The final isolated Community suite passed all 45 tests. The guest pairing, security, recovery and H1 subset passed 18 tests (including all three H1 real TLS tests); the final H1 plus browser-cookie/escaping subset passed four tests after the final markup changes.
- All 354 JavaScript regression scripts passed; 697 managed Python sources compiled and passed the best-effort Python 3.11 grammar check.
- Release identifiers, generated frontend, private API inventory, feature-completion register, local release-history links, and complete deterministic ZIP validation passed.
- Full backend suite result: 2,061 tests ran in 364.651 seconds; 2,048 passed, 13 skipped, zero failures/errors. The suite was started before the final guest HTML referrer, font-size and pairing receipt refinements; the focused guest and Community tests were rerun on the final implementation as recorded above.
- New Chromium runner covers real disposable TLS guest navigation, populated content, posting, logout and 320/390/768/1280px viewport widths. The TLS fixture setup ran locally but Chromium could not launch (missing executable); the pinned Chromium GitHub workflow now runs this check. Actual rendered layout is not yet verified in this environment.
- Pinned Ruff and mypy tools were not installed here; the existing developer quality check stopped on missing Ruff. Quality scope and dependency pins are unchanged. GitHub CI, backend coverage, Python 3.11/3.14 matrix, physical Android/iOS trust/browser acceptance and installation remain unverified for this release.

To reproduce: `bash tools/test-openrf-linux.sh python3`, `python3 tools/check_guest_mobile_layout.py` with the project-pinned Playwright/Chromium installed, and `python3 tools/check_release_bundle.py`. For a targeted stdlib preflight, `python3 -m unittest discover -s tests -p 'test_guest_mobile_v190.py' -v`.

Changed: `openrf/guest_mobile.py`, `openrf/guest_pairing.py`, new HTTPS tests, browser layout runner and CI step, planning/release records and synchronized version markers. Guest HTML uses the same-origin-only referrer policy (matching the existing guest board) to preserve ordinary same-origin form submissions; API responses remain no-referrer. No owner layout, TLS, grant, credential storage or private route registry changes; no native app, offline PWA cache, queued sync or new guest services. Physical device trust, Android/iOS browser acceptance, WSL installation and GitHub CI remain separate gates.
