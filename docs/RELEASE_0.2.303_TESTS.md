# OpenRF v0.2.303 — Phase 0G native reader security policy

Baseline: exact cumulative v0.2.302 source ZIP. No Phase 0H changes.

## Changed implementation

- `openrf/survival_kiwix.py`: both procfs listener tables, reject unexpected listeners on the selected port, optional common launch-disable policy, explicit status fields and shutdown on policy denial.
- `openrf/survival_sharing.py`: omit guest native browse links when policy disabled, refuse direct guest browse requests without opening archives, keep existing explicit download permissions.
- `openrf/static/survival-library.js`, `tools/frontend_html/page-emergency.html`: disabled reader controls and explicit warning about native listener. Generated `index.html` rebuilt. Other application changes are release/cache markers; update corresponding tests and Electron metadata.
- Extend native reader, guest ZIM, multi-archive AI retrieval and reader frontend tests. Update changelog, README, roadmap and security/library docs.

## Validation

- Python 3.13.5: all 139 Survival Library test entries passed, including new policy and socket tests; all 10 local authentication tests passed. Targeted guest and AI tests also passed. Full Python suite not rerun. Native Kiwix tests use substitute HTTP processes and actual Linux sockets; no real Kiwix executable or archive parser was tested.
- Node 22.16.0: 228/228 JavaScript suites passed; 103 first-party browser/Electron scripts passed syntax checks. Generated HTML check passed. All 352 Python files parsed using Python 3.11 grammar. Grammar check is not a Python 3.11 runtime test.
- All previous source files retained; map and Field Toolkit logic/data unchanged. Bundle builder performs CRC, manifest and ZIP32 checks.

## Manual verification

Update using the existing PowerShell updater. Start normally and test a trusted ZIM, then stop and start with `OPENRF_DISABLE_NATIVE_KIWIX=1 python3 -m openrf`. Verify the native reader is disabled, guest ZIM browsing is unavailable, explicitly shared original files can still be downloaded, and non-ZIM documents remain accessible. Restart normally to restore reading. Continue using the existing per-launch login. Native Kiwix, Electron, latest real browser policies, GitHub CI and hardware are unverified. The policy does not authenticate Kiwix or isolate independently launched services. Phase 0G remains open; authenticated native viewing needs a separately validated architecture.
