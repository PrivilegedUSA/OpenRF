# OpenRF v0.3.199 · Predictable pairing connections

H8B covers the base and the independently versioned Companion v0.1.2 source overlay. Use the regular OpenRF updater for the base. Extract Companion separately at the repository root. See the [connection checklist](PAIRING_CONNECTION.md) and [remaining roadmap](REMAINING_ROADMAP.md).

## Behavior

- In **Community → Manage → Participants & Pairing**, enter a preferred HTTPS port or leave it blank for Automatic. The owner start request accepts an integer from 1024 to 65535 or 0 for automatic selection. Omission reuses the saved preference. A failed fixed-port start keeps the old preference. An uncertain start triggers one status read without replaying the request.
- A single additive table, guest_endpoint_v1, holds the last successful address, public fingerprint, preferred port and bound port in the private participant database. The owner view shows the actual port while active and flags changed identities, missing addresses and expired invitations or sessions. No automatic startup, firewall changes, shared files or new grants.
- The isolated guest API v1 contract, route count and existing credential scope stay unchanged. A port-only change preserves the certificate. A new certificate or address requires a fresh review. Companion checks HTTPS before sharing any credentials, confirms local storage and offers recovery guidance when a reply is lost. There is no automatic invitation retry. Its separate source archive includes the client change list and build instructions.

## Local validation

| Check | Result |
|---|---|
| Linux preflight on Python 3.12.16 and Node 24.24.0 | 2,111 Python tests run with 13 skipped and zero failures. All 358 JavaScript suites passed. |
| Development checks | Pinned Ruff and strict incremental mypy passed. |
| Upgrade from v0.3.198 | Synthetic upgrade compared 14 snapshot sections and six SQLite databases over two restarts. |
| Browser | Authenticated Chromium passed the shell smoke tests with touch and mouse, 24 Community size and theme combinations, and the pairing lifecycle at 1280×800 and 1920×1080. |
| HTTPS endpoint | Busy port, invalid inputs, failed persistence, stopped service, stale profile, session and invitation expiry, address and certificate changes, automatic selection, same-key reconnection after a port change and permission checks passed. |
| Companion v0.1.2 | Flutter 3.38.5 analysis and 11 tests passed on Linux. Generated models match the OpenAPI contract. Linux tests include all 62 shared model fixtures. |
| Cross-client check | A Dart client paired through the Python guest handler using a real TLS socket on loopback, read the guest capabilities, reconnected after a fixed-port restart and was denied after revocation. Another fixture rejected a different live certificate and a mismatched IP before guest HTTP requests. Simulated network loss, a dropped reply and secure store errors exercised recovery without a second pairing request. |

## Reproduction

1. Run `bash tools/test-openrf-linux.sh`, `python tools/check_dev_quality.py` with the development requirements installed, `python tools/check_feature_completion.py` and `python tools/check_release_bundle.py`.
2. With Playwright Chromium, run `python tools/check_browser.py`, `python tools/check_community_layout.py` and `python tools/check_community_pairing.py`. The optional `--chromium` argument accepts a local Chromium path. For the upgrade test, pass a separate clean v0.3.198 project folder to `python tools/check_upgrade_compatibility.py --previous-source PATH`.
3. Install both sources in a test checkout, run `python tools/generate_guest_dart.py --check` from the repository root, then `flutter pub get`, `flutter analyze` and `flutter test` inside Companion. The Linux-only interoperation tests require OpenSSL and the Python base source.
4. On a development base with disposable data, leave Automatic blank, start and note the actual port. Stop, set a free fixed port, start and refresh. Restart the base, confirm the service stayed off, then confirm the saved preference and start explicitly. Check that the port and certificate remain the same and the stored key works. Repeat with a busy port. The panel should stay editable and no replacement listener should start. Follow the manual connection checklist for the two phones.

## Limits

These results are local. The Linux transport tests substitute loopback routing and a synthetic credential store. Windows installation, firewall changes, GitHub Actions, APK and iOS builds, hardware storage, actual Wi-Fi changes, Samsung and iPhone acceptance, Raspberry Pi and RF hardware were not exercised for this patch. The Samsung preview evidence in the roadmap remains tied to v0.3.196 with Companion v0.1.1. H8C is next. H8 remains open until H8D.

## Changes from v0.3.198

Includes generated assets, validation records and synchronized version markers.

| Directory | Files |
|---|---|
| ZIP root | `openrf-bundle.json` |
| Project root | `BUNDLE_FORMAT.md`, `CHANGELOG.md`, `README.md`, `ROADMAP.md` |
| docs | `COMMUNITY.md`, `COMPANION_NATIVE_PLAN.md`, `COMPANION_TRUST.md`, `FEATURE_COMPLETION_AUDIT.md`, `FEATURE_COMPLETION_PLAN.md`, `FEATURE_COMPLETION_REGISTER.json`, `FIELD_EXPANSION_ROADMAP.md`, `GUEST_PAIRING.md`, `PAIRING_CONNECTION.md`, `README.md`, `RELEASE_0.3.199_TESTS.md`, `REMAINING_ROADMAP.md`, `community-pairing.png` |
| docs/releases | `README.md` |
| openrf | `__init__.py`, `guest_pairing.py`, `survival_sharing.py` |
| openrf/routes | `library.py` |
| openrf/static | `app.css`, `community-management.js`, `community-pairing.js`, `event-bindings.mjs`, `index.html`, `navigation-workspaces.mjs`, `weather.js` |
| tests | `test_community_pairing_v198.js`, `test_community_pairing_v199.js`, `test_pairing_endpoint_v199.py` |
| tools | `check_community_pairing.py`, `check_feature_completion.py` |
| tools/frontend_html | `page-community.html`, `shell-start.html` |
| tools/openrf-electron | `backend.js`, `package-lock.json`, `package.json` |
