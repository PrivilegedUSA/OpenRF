# OpenRF v0.3.200 · H8C Companion invitations and longer sessions

Use the [connection checklist](PAIRING_CONNECTION.md) and the independently installed Companion v0.1.3 source overlay. The base ZIP includes the Pi project only. See the [roadmap](REMAINING_ROADMAP.md) for the H8D acceptance matrix.

## What changed

- Owners choose the participant, community name and access in Manage. A private, short-lived Companion QR appears separately from the browser QR. Profile-only access remains the default. An optional Community grant is committed with the participant. The guest v1 API and existing participants remain compatible.
- Choose 4, 8, 12 or 24 hours or Until stopped alongside the old timer choices. The 30-minute default remains. The unlimited option applies to this running guest service and does not start it after a reboot. Stop pairing to end it. Invitation lifetime stays at most five minutes. File sharing remains capped at two hours.
- Companion shows the identity, check and permissions before joining. It remembers verified profiles and the selected community, checks again on app launch or resume, supports deliberate switching and removal, and keeps diagnostics available. Native social features wait for H8D.

## Local checks

- Python 3.12.16 and Node 24.24.0 on Linux ran 2,116 Python tests with 13 skipped, zero failures, and 358 passing JavaScript suites. Ruff and incremental mypy passed. The synthetic upgrade from v0.3.199 compared 14 snapshot sections and six databases across two restarts.
- Real loopback HTTPS covered redemption, expiry, cancellation, replacement, replay, changed ticket fields, grant isolation and key recovery. A simulated seven-day clock advance kept an indefinite session alive while rejecting the invitation. A separate RSVP test confirmed that finite RSVP proofs still work in that mode.
- Authenticated Chromium exercised creation, cancellation and stop with Until stopped at 1280×800 and 1920×1080. ZXing-C++ separately decoded the rendered QR for two permission choices at both sizes and matched the private ticket. The 24 layout and theme combinations and authenticated touch and mouse smoke tests passed.
- Flutter 3.38.5 analysis and all 16 tests passed, including the generated 62-model contract, a small-screen manual fallback, two same-name communities, interrupted responses, incorrect peer and IP, and pairing with the real Python server. The client successfully reopened saved state, reconnected after a restart, recovered an existing identity and rejected revoked access. The test harness routes the private test IP to loopback and substitutes a test credential store.

## Reproduce

Run `bash tools/test-openrf-linux.sh`, `python tools/check_dev_quality.py` with development dependencies, `python tools/check_release_bundle.py` and `python tools/check_upgrade_compatibility.py --previous-source PATH` pointing to the previous clean project. Run `python tools/check_browser.py`, `python tools/check_community_layout.py` and `python tools/check_community_pairing.py` with Playwright Chromium. The browser scripts accept a local Chromium path with `--chromium`.

In a checkout containing both sources, run `python tools/generate_guest_dart.py --check` from the root and `flutter pub get`, `flutter analyze` and `flutter test` from Companion. Linux interoperation tests use Python and OpenSSL. Verify the two QR types, in-person confirmation, app restart, expiry, cancellation, access loss, port changes and device replacement on the two real phones.

## Limits

No Windows installation, hosted CI, new APK or iOS build, physical camera, phone storage, live wireless interruption, Raspberry Pi, RF hardware or real 24-hour soak is claimed. The previous Samsung install was v0.1.2. The earlier successful manual guest login was v0.1.1. Actual mobile acceptance is still required.

## Changes from v0.3.199

| Directory | Files |
|---|---|
| ZIP root | `openrf-bundle.json` |
| Project root | `BUNDLE_FORMAT.md`, `CHANGELOG.md`, `README.md`, `ROADMAP.md` |
| docs | `COMMUNITY.md`, `COMPANION_NATIVE_PLAN.md`, `COMPANION_TRUST.md`, `FEATURE_COMPLETION_AUDIT.md`, `FEATURE_COMPLETION_PLAN.md`, `FEATURE_COMPLETION_REGISTER.json`, `FIELD_EXPANSION_ROADMAP.md`, `GUEST_PAIRING.md`, `PAIRING_CONNECTION.md`, `README.md`, `RELEASE_0.3.200_TESTS.md`, `REMAINING_ROADMAP.md` |
| docs/releases | `README.md` |
| openrf | `__init__.py`, `guest_pairing.py`, `rsvp_sync.py`, `survival_qr.py`, `survival_sharing.py` |
| openrf/routes | `library.py` |
| openrf/static | `app.css`, `community-management.js`, `community-pairing.js`, `event-bindings.mjs`, `index.html`, `navigation-workspaces.mjs`, `weather.js` |
| tests | `test_companion_invite_v200.py` |
| tools | `check_community_pairing.py`, `check_feature_completion.py` |
| tools/frontend_html | `page-community.html`, `shell-start.html` |
| tools/openrf-electron | `backend.js`, `package-lock.json`, `package.json` |
