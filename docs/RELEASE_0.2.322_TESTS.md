# OpenRF v0.2.322 validation

Baseline: v0.2.321 cumulative release ZIP. Phase 0J only. No runtime feature, hardware, database schema or private-data changes.

- Debian verifier: all eight targeted tests passed, including two real `dpkg-deb` containers with synthetic executable headers (amd64 and arm64), metadata and version rejection, missing notices, invalid paths, duplicates, links, and source mismatches. Independent amd64 synthetic container populated with actual current source/notice files verified all 278 expected files. These are not runnable Electron installers. Source-only ELF checks establish the header architecture and executable mode, not runtime compatibility. Actual package layout/ASAR, maintainer scripts and native dependency compatibility remain unverified.
- Python wheel: 271 application files matched byte-for-byte, metadata/licenses, CLI entry points, authenticated HTTP startup and shutdown passed in a disposable installation on Python 3.13.5. No publishing or global installation.
- Ruff/mypy not installed. The pinned launcher fails clearly rather than silently skipping; pip download could not retrieve the requested packages. Public GitHub Actions page showed successful v0.2.320, but no v0.2.321 result at review. No new CI execution claimed. Strict typing scope remains unchanged pending actual diagnostics.
- npm offline dependency installation failed (ENOTCACHED); live Electron package builds not possible here. Manual GitHub workflow dispatch now optionally builds both architectures without adding those jobs to ordinary pushes. No installers published or uploaded. Actual Debian install/upgrade, GUI, Pi ARM64, optional SDK combinations and third-party redistribution review remain open. Native Kiwix and previously deferred 0G/0H validation are unaffected.

## Full regression and bundle results

- Shared Linux preflight passed on Python 3.13.5 / Node 22.16.0: 377 Python sources compiled (best-effort 3.11 grammar check), all 1,140 Python tests passed, 103 JavaScript syntax checks and 228 JavaScript regression suites passed; shell syntax, generated HTML and version synchronization passed. Two pre-existing SQLite ResourceWarnings recurred (0H follow-up). Actual 3.11/3.14 execution not performed locally.
- Staged complete ZIP build twice and independent verification passed. All 1,114 previous managed files retained, two new files added. Bundled map, glyphs and MapLibre assets unchanged. The Windows updater was not executed here.

## Changed-file groups

- Installer/CI: `tools/verify_openrf_deb.py`, `tools/build-openrf-deb.sh`, `tools/openrf-electron/package.json`, `.github/workflows/openrf-linux.yml`.
- Tests: `tests/test_deb_build_v177.py`, `tests/test_deb_payload_v322.py`.
- Release identifiers: `openrf/__init__.py`, generated HTML and shell fragment, workspace import and weather markers, Electron backend and npm lock root, `BUNDLE_FORMAT.md`, ZIP manifest.
- Documentation: README, changelog, third-party/map notices, Phase 0J and roadmap, this validation record.
