# OpenRF v0.2.302 — Phase 0G native browser frame boundaries

Baseline: exact cumulative v0.2.301 archive. Only 0G changes.

## Changed implementation

- `tools/openrf-electron/security.js`: exact local shell URL and main-frame IPC sender checks, scoped microphone permission helpers, additional local-name filtering.
- `tools/openrf-electron/main.js`: use those checks for native browser actions, microphone arm/disarm, permission requests/checks and shell navigation; reset microphone grant on cross-document navigation; guard native browser redirects; deny browser device grants and display capture in both sessions.
- `openrf/static/browser-workspace.js`: align blocked hostname suffixes with native browser. Existing sandbox and viewer markup preserved.
- `tests/test_electron_frame_boundary.js`: new mocked Electron main-process integration suite. `tests/test_browser_workspace_v150.js`: extra URL validation cases. `tests/test_reticulum_voice_v160.js`: retain source checks at new helper boundary. Release markers and corresponding tests updated, HTML regenerated; docs updated. Existing Python backend except version identifier unchanged.

## Validation

- Node 22.16.0: full 228 JavaScript suite entries passed on rerun. Four old cache-version regular expressions and one relocated source assertion initially failed, corrected before rerun. 103 first-party browser and Electron JS/MJS syntax checks passed.
- Python 3.13.5: 23 targeted tests passed: 10 local auth, 1 browser HTTP, 4 frontend asset/HTML, 8 Kiwix tests. Full Python suite not rerun. All 352 Python files parsed with Python 3.11 grammar; compilation and generated HTML checks passed. Not a Python 3.11 runtime test.
- New native tests execute actual main-process JavaScript with mocked Electron APIs, not a live Chromium instance. Native Kiwix tests use a substitute process and Linux sockets.
- All 1,063 previous project files retained (plus ZIP-root manifest). Existing map, library, guest server and Field Toolkit logic/data unchanged.

## Manual validation and limitations

Use the existing Windows updater, WSL start command and per-launch credential. Test normal browser pages, HTTPS preview/back/forward and a valid Kiwix archive. In an actual Electron installation test native tab navigation, redirects, retained tabs, and opt-in voice recording. Direct browser device grants and screen capture are intentionally denied; existing backend hardware routes are unchanged. Exact shell path restrictions can reject non-shell navigation intentionally. The standard browser preview remains opaque; native web tabs remain sandboxed. Hostname filtering is not a network firewall and cannot establish where a hostname resolves. Native Kiwix's loopback HTTP endpoint still has no admin authentication. Native Electron, native Kiwix, real browser checks, physical hardware and GitHub CI remain unverified. Phase 0G remains open. Do not expose the admin or native reader ports to the LAN.
