# OpenRF v0.2.298 — CI compatibility hotfix

Baseline: reconciled v0.2.297 (manifest and ZIP integrity verified). User reported initial manual operation successful. GitHub Python 3.11 job reported 988 test entries, 1 import error, 19 optional-dependency skips. The error was the nested single-quoted literal in an f-string in tests/test_survival_downloads_v267.py:141. The same 64-zero digest is now assigned to a variable before interpolation. Runtime code unchanged apart from version/cache markers; CI compiles openrf, tests and tools.

## Local checks
- Python 3.13.5: source compilation passed; all 24 affected download tests passed.
- Node 22: all 227 JS suites passed.
- Full Python regression attempt interrupted by execution timeout; not a full pass.
- Python 3.11 runtime unavailable here; GitHub matrix must confirm.
- Native Kiwix, hardware, comprehensive browser and Electron testing remain outstanding. Phase 0G remains in progress; no new security behavior in this release.

## Install
Use existing Update-OpenRF.ps1 with the exact v0.2.298 ZIP. Launch python3 -m openrf and use per-launch credentials as before.
